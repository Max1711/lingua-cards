from datetime import datetime

from app.services import spaced_repetition as sr
from app.services import session_builder as sb
from app.services.words_service import get_word_card


from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.core.time import utcnow
from app.models.models import User, Level, Category, Word, UserWordProgress, Session
from app.schemas.sessions import (
    SessionOptionsOut,
    LevelOptionOut,
    CategoryGroupOut,
    SessionOut,
    ExpansionInfo,
    CreateSessionRequest,
)
from app.services.session_builder import build_session, SessionComposition

# Отображаемые названия уровней (согласованы с онбордингом на фронтенде)
LEVEL_NAMES = {
    "A1": "Начинающий",
    "A2": "Элементарный",
    "B1": "Средний",
    "B2": "Выше среднего",
}

class NoNewWordsError(Exception):
    pass


async def _resolve_level_category(db, req: CreateSessionRequest):
    level = await db.scalar(select(Level).where(Level.code == req.level_code))
    if level is None:
        raise ValueError(f"Unknown level code: {req.level_code}")
    category = None
    if req.category_slug:
        category = await db.scalar(select(Category).where(Category.slug == req.category_slug))
        if category is None:
            raise ValueError(f"Unknown category slug: {req.category_slug}")
    return level, category


async def create_learning_session(
    db: AsyncSession,
    user: User,
    level_id: int,
    category_ids: list[int] | None,
    size: int = 5,
) -> SessionOut:
    """Создаёт сессию изучения новых слов (Сценарий 3)."""
    # Дневной лимит новых слов (ТЗ п. 6.4): админские дефолты + личные настройки
    from app.services.algorithm_config import get_algorithm_settings
    algo = await get_algorithm_settings(db)
    daily_new_limit = int((user.settings or {}).get(
        "daily_new_limit", algo["daily_limits"].get("new_words", 10)
    ))
    if daily_new_limit > 0:
        day_start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        started_today = (await db.execute(
            select(func.count(Session.id)).where(
                Session.user_id == user.id,
                Session.type == "learn",
                Session.started_at >= day_start,
            )
        )).scalar_one()
        allowed = max(daily_new_limit - started_today, 0)
        if allowed <= 0:
            raise HTTPException(400, "Дневной лимит новых слов достигнут. Завтра станет доступно больше.")
        size = min(size, allowed)

    comp = await build_session(
        db,
        user_id=user.id,
        level_id=level_id,
        category_ids=category_ids,
        expansion_policy=user.expansion_policy or "next",
        size=size,
    )

    if not comp.word_ids:
        from fastapi import HTTPException
        raise HTTPException(400, "Новых слов пока нет. База пополняется.")

    # Создаём сессию
    from app.models.models import Session, SessionItem
    from app.core.time import utcnow

    session = Session(
        user_id=user.id,
        type="learn",
        word_ids=comp.word_ids,
        requested_size=size,          # ТЗ п.11: размер запрошенный (5/10)
        selected_level_id=level_id,   # ТЗ п.11
        selected_category_id=(category_ids[0] if category_ids else None),
    )
    db.add(session)
    await db.flush()

    # Элементы сессии — отдельной таблицей (ТЗ п. 11.1)
    main_set = set(comp.word_ids[:comp.main_pool_count])
    for pos, wid in enumerate(comp.word_ids):
        db.add(SessionItem(
            session_id=session.id,
            word_id=wid,
            position=pos,
            item_status="pending",
            from_expansion=wid not in main_set,  # добрано из др. уровня (ТЗ п.5.2)
        ))
    await db.flush()

    # Инициализируем прогресс для новых слов
    now = utcnow()
    for wid in comp.word_ids:
        existing = await db.get(UserWordProgress, (user.id, wid))
        if existing is None:
            db.add(UserWordProgress(
                user_id=user.id,
                word_id=wid,
                stage=1,
                next_review_at=now,
                updated_at=now,
            ))

    await db.commit()
    await db.refresh(session)

    # Формируем ответ с информацией о расширении
    from app.schemas.sessions import SessionOut, ExpansionInfo
    expansion_info = None
    if comp.expansion_used:
        expansion_info = ExpansionInfo(
            main_level_remaining=comp.main_pool_count,
            expansion_level_id=comp.expansion_level_id,
            expansion_count=len(comp.word_ids) - comp.main_pool_count,
        )

    return SessionOut(
        id=session.id,
        type=session.type,
        word_ids=session.word_ids,
        total_words=len(session.word_ids),
        expansion_info=expansion_info,
    )

async def build_session_out(
    db: AsyncSession, session: Session, comp=None, requested_level_code: str | None = None
) -> SessionOut:
    """Собирает SessionOut с карточками и признаком пула расширения."""
    words_out: list[SessionOut] = []
    for wid in session.word_ids:
        card = await get_word_card(db, wid)
        if card is None:
            continue
        is_expansion = bool(requested_level_code and card.level_code != requested_level_code)
        words_out.append(SessionOut(**card.model_dump(), is_from_expansion=is_expansion))

    expansion_banner = None
    if comp and comp.expansion_used and comp.expansion_level_codes:
        codes = ", ".join(comp.expansion_level_codes)
        expansion_banner = (
            f"Новые слова уровня {requested_level_code} закончились — добавляем слова уровня {codes}"
        )

    return SessionOut(
        id=session.id,
        type=session.type,
        level_code=session.level_code,
        words=words_out,
        expansion_banner=expansion_banner,
        category_relaxed=bool(comp and comp.category_relaxed),
        is_empty=len(session.word_ids) == 0,
    )


async def mark_word_known(db: AsyncSession, user: User, session: Session, word_id: int) -> None:
    """«Я знаю это слово»: этап 9, known_source=marked_known (ТЗ п. 4, блок 8)."""
    if word_id not in session.word_ids:
        raise ValueError("Word is not part of this session")
    outcome = sr.mark_known(utcnow())
    progress = await db.get(UserWordProgress, (user.id, word_id))
    if progress is None:
        progress = UserWordProgress(
            user_id=user.id, 
            word_id=word_id, 
            updated_at=utcnow()  # <-- ДОБАВЛЕНО
        )
        db.add(progress)
    progress.stage = outcome.new_stage
    progress.next_review_at = outcome.next_review_at
    progress.known_source = "marked_known"
    progress.marked_known_at = utcnow()
    await db.commit()

async def get_session_options(db: AsyncSession, user: User) -> SessionOptionsOut:
    """Возвращает опции для экрана выбора сессии: уровни с остатками, категории."""
    
    # 1. Уровни с подсчётом оставшихся новых слов
    levels_result = await db.execute(select(Level).order_by(Level.order))
    levels = levels_result.scalars().all()

    level_options = []
    for level in levels:
        total_words = await db.scalar(
            select(func.count(Word.id)).where(
                Word.level_id == level.id,
                Word.status == "published",
            )
        ) or 0

        learned_count = await db.scalar(
            select(func.count(UserWordProgress.word_id))
            .join(Word, Word.id == UserWordProgress.word_id)
            .where(
                UserWordProgress.user_id == user.id,
                Word.level_id == level.id,
                UserWordProgress.stage == 9,
            )
        ) or 0

        remaining = max(total_words - learned_count, 0)
        level_options.append(LevelOptionOut(
            id=level.id,
            code=level.code,
            name=LEVEL_NAMES.get(level.code, level.code),
            remaining_new_words=remaining,
        ))

    # 2. Категории: группируем по верхнему уровню (часть имени до "/")
    cat_counts_q = (
        select(Word.category_id, func.count(Word.id))
        .where(Word.status == "published")
        .group_by(Word.category_id)
    )
    cat_counts = dict((await db.execute(cat_counts_q)).all())

    categories_result = await db.execute(select(Category))
    categories = categories_result.scalars().all()

    groups: dict[str, dict] = {}
    for cat in categories:
        count = cat_counts.get(cat.id, 0)
        if count == 0:
            continue
        top_name = cat.name.split("/")[0].strip()
        key = top_name.lower().replace(" ", "-")
        if key not in groups:
            groups[key] = {"name": top_name, "words_count": 0, "category_ids": []}
        groups[key]["words_count"] += count
        groups[key]["category_ids"].append(cat.id)

    category_groups = [
        CategoryGroupOut(
            key=key,
            name=g["name"],
            words_count=g["words_count"],
            category_ids=g["category_ids"],
        )
        for key, g in sorted(groups.items(), key=lambda kv: kv[1]["name"].lower())
    ]

    # 3. Настройки пользователя
    default_level_id = user.main_level_id
    expansion_policy = user.expansion_policy or "next"
    settings = user.settings or {}
    default_session_size = settings.get("session_size", 5)

    return SessionOptionsOut(
        levels=level_options,
        categories=category_groups,
        default_level_id=default_level_id,
        expansion_policy=expansion_policy,
        default_session_size=default_session_size,
    )