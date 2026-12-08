"""Очередь интервальных повторений (ТЗ п. 6.1).

Ключевое правило (примечание к п. 6.1): просрочка НЕ сбрасывает stage на 1.
Мы просто показываем слова с next_review_at <= now, stage сохраняется.

Грейс-период (grace): если у пользователя накопилось больше N слов,
не показываем все сразу — отдаём лимитированный пул (по умолчанию 20).
"""
from datetime import datetime, timedelta
from dataclasses import dataclass

from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import UserWordProgress, Word

from app.core.time import utcnow


GRACE_PERIOD_MINUTES = 30  # считаем просрочкой только через 30 минут после срока
DEFAULT_REVIEW_LIMIT = 20


@dataclass
class ReviewQueue:
    word_ids: list[int]
    total_due: int  # всего просроченных слов (для счётчика на дашборде)
    overdue_count: int
    has_more: bool  # есть ещё слова сверх лимита


async def get_due_words(
    db: AsyncSession,
    user_id: int,
    limit: int = DEFAULT_REVIEW_LIMIT,
    include_monthly_review: bool = True,
) -> ReviewQueue:
    """Возвращает слова, готовые к повторению.
    
    Условия (ТЗ п. 6.1):
    1. next_review_at <= now + grace (обычные повторения)
    2. stage = 9 И прошло >= 30 дней с last_review (monthly review) — опционально
    
    Слова со stage=9 и known_source="marked_known" НЕ попадают в monthly review
    (пользователь сам сказал «знаю», не надо трогать).
    """
    now = utcnow()
    due_cutoff = now + timedelta(minutes=GRACE_PERIOD_MINUTES)

    # Базовый запрос: слова, готовые к повторению (исключая "learned"/"known" на этапе 9)
    base_q = (
        select(UserWordProgress.word_id)
        .where(
            UserWordProgress.user_id == user_id,
            UserWordProgress.next_review_at <= due_cutoff,
            UserWordProgress.is_hidden == False,
        )
    )

    # Исключаем выученные слова на этапе 9 (кроме monthly review)
    # По ТЗ: stage=9 + next_review_at в прошлом = monthly review
    # Но мы не хотим показывать их постоянно, поэтому фильтруем:
    # включаем stage 1-8 всегда, а stage 9 — только если include_monthly_review
    if include_monthly_review:
        q = base_q
    else:
        q = base_q.where(UserWordProgress.stage < 9)

    # Считаем общее количество
    from sqlalchemy import func
    total_q = select(func.count()).select_from(q.subquery())
    total_due = (await db.execute(total_q)).scalar_one()

    # Берём первые `limit` слов, сортируя по сроку (самые просроченные — первыми)
    page_q = (
        q.order_by(UserWordProgress.next_review_at.asc())
        .limit(limit)
    )
    word_ids = list((await db.execute(page_q)).scalars().all())

    # Проверка: все слова должны существовать и быть опубликованы
    # (на случай, если админ скрыл слово после того, как пользователь его учил)
    if word_ids:
        valid_q = (
            select(Word.id)
            .where(Word.id.in_(word_ids), Word.status == "published")
        )
        valid_ids = set((await db.execute(valid_q)).scalars().all())
        word_ids = [wid for wid in word_ids if wid in valid_ids]
    overdue_base = (
        select(UserWordProgress.word_id)
        .where(
            UserWordProgress.user_id == user_id,
            UserWordProgress.next_review_at <= now,
            UserWordProgress.is_hidden == False,
        )
    )

    overdue_q = overdue_base if include_monthly_review else overdue_base.where(UserWordProgress.stage < 9)
    overdue_count = (
        await db.execute(select(func.count()).select_from(overdue_q.subquery()))
    ).scalar_one()

    return ReviewQueue(
        word_ids=word_ids,
        total_due=total_due,
        overdue_count=overdue_count,
        has_more=total_due > len(word_ids),
    )

async def get_review_queue(
    db: AsyncSession,
    user_id: int,
    limit: int | None = None,
) -> list[dict]:
    """Возвращает очередь повторений: слова с next_review_at <= сейчас.
    
    Сортировка: просроченные сверху (по степени просрочки), затем по next_review_at.
    """
    now = utcnow()

    q = (
        select(UserWordProgress, Word)
        .join(Word, Word.id == UserWordProgress.word_id)
        .where(
            UserWordProgress.user_id == user_id,
            UserWordProgress.next_review_at <= now,
            UserWordProgress.stage < 9,  # этап 9 обрабатывается отдельно (месячные)
        )
        .order_by(UserWordProgress.next_review_at.asc())
    )

    if limit:
        q = q.limit(limit)

    result = await db.execute(q)
    rows = result.all()

    queue = []
    for progress, word in rows:
        is_overdue = progress.next_review_at < now
        queue.append({
            "word_id": word.id,
            "word": word.word,
            "stage": progress.stage,
            "next_review_at": progress.next_review_at.isoformat(),
            "is_overdue": is_overdue,
        })

    return queue

async def get_monthly_review_words(
    db: AsyncSession, user_id: int, limit: int | None = None
) -> list[int]:
    """Контроль этапа 9 (ТЗ п. 6.3).

    Выборка ~10% слов этапа 9, но не менее 5 (если доступно >= 5);
    если доступно < 5 — проверяются все. В выборку входят и выученные
    обычным способом (learned), и помеченные «знаю» (marked_known).
    Дата последней контрольной проверки (control_review_at) учитывается,
    чтобы слово не попадало в очередь повторно до следующего периода.
    """
    from app.services.algorithm_config import get_algorithm_settings
    algo = await get_algorithm_settings(db)
    sampling = algo.get("monthly_sampling", {}) or {}
    percent = float(sampling.get("percent", 10))
    min_count = int(sampling.get("min", 5))
    period_days = int(sampling.get("period_days", 30))

    now = utcnow()
    cutoff = now - timedelta(days=period_days)

    q = (
        select(UserWordProgress.word_id)
        .where(
            UserWordProgress.user_id == user_id,
            UserWordProgress.stage == 9,
            # ещё не назначен контроль на будущий период (не дублируем)
            or_(
                UserWordProgress.control_review_at.is_(None),
                UserWordProgress.control_review_at <= cutoff,
            ),
            UserWordProgress.next_review_at <= now,
            UserWordProgress.is_hidden == False,
        )
        .order_by(UserWordProgress.next_review_at.asc())
    )
    candidates = list((await db.execute(q)).scalars().all())

    if not candidates:
        return []

    # 10%, но не менее 5; если доступно меньше 5 — все
    target = max(min_count, int(round(len(candidates) * percent / 100.0)))
    if len(candidates) < min_count:
        target = len(candidates)
    selected = candidates[: min(target, len(candidates))]

    # Назначаем дату следующего контроля, чтобы не дублировать в этом периоде
    if selected:
        rows = (await db.execute(
            select(UserWordProgress).where(
                UserWordProgress.user_id == user_id,
                UserWordProgress.word_id.in_(selected),
            )
        )).scalars().all()
        for p in rows:
            p.control_review_at = now + timedelta(days=period_days)
        await db.flush()

    if limit:
        selected = selected[:limit]
    return selected