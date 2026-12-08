"""Построение композиции слов для сессии обучения.

Реализует логику ТЗ п. 5.2:
- Берём новые слова основного уровня (без прогресса ИЛИ stage < 9).
- При нехватке добираем из пула расширения по политике (next/prev/mixed/stop).
- Фильтр по категории сохраняется и для слов расширения.
"""
from dataclasses import dataclass

from sqlalchemy import or_, select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Word, WordCategory, UserWordProgress, Level


@dataclass
class SessionComposition:
    """Результат подбора слов для сессии."""
    word_ids: list[int]
    main_pool_count: int        # сколько слов из основного уровня
    expansion_used: bool        # был ли использован пул расширения
    expansion_level_id: int | None  # ID уровня расширения (если использован)


async def build_session(
    db: AsyncSession,
    *,
    user_id: int,
    level_id: int,
    category_ids: list[int] | None,
    expansion_policy: str,
    size: int,
) -> SessionComposition:
    """Строит композицию слов для сессии обучения."""
    # 1. Собираем новые слова основного уровня
    main_words = await _get_new_words(
        db, user_id, level_id, category_ids, limit=size
    )
    main_count = len(main_words)

    if main_count >= size:
        return SessionComposition(
            word_ids=main_words[:size],
            main_pool_count=main_count,
            expansion_used=False,
            expansion_level_id=None,
        )

    # 2. Не хватает — добираем из расширения
    result_words = list(main_words)
    remaining = size - main_count
    expansion_level_id: int | None = None

    if expansion_policy == "next":
        next_level = await _get_next_level(db, level_id)
        if next_level:
            words = await _get_new_words(
                db, user_id, next_level.id, category_ids, limit=remaining
            )
            result_words.extend(words)
            if words:
                expansion_level_id = next_level.id
                remaining -= len(words)

    elif expansion_policy == "prev":
        prev_level = await _get_prev_level(db, level_id)
        if prev_level:
            words = await _get_new_words(
                db, user_id, prev_level.id, category_ids, limit=remaining
            )
            result_words.extend(words)
            if words:
                expansion_level_id = prev_level.id
                remaining -= len(words)

    elif expansion_policy == "mixed":
        # Сначала следующий, затем предыдущий
        next_level = await _get_next_level(db, level_id)
        if next_level and remaining > 0:
            words = await _get_new_words(
                db, user_id, next_level.id, category_ids, limit=remaining
            )
            result_words.extend(words)
            if words:
                expansion_level_id = next_level.id
                remaining -= len(words)

        prev_level = await _get_prev_level(db, level_id)
        if prev_level and remaining > 0:
            words = await _get_new_words(
                db, user_id, prev_level.id, category_ids, limit=remaining
            )
            result_words.extend(words)
            if words and expansion_level_id is None:
                expansion_level_id = prev_level.id

    # "stop" — не добираем, оставляем сколько есть

    return SessionComposition(
        word_ids=result_words,
        main_pool_count=main_count,
        expansion_used=expansion_level_id is not None,
        expansion_level_id=expansion_level_id,
    )


async def _get_new_words(
    db: AsyncSession,
    user_id: int,
    level_id: int,
    category_ids: list[int] | None,
    limit: int | None = None,   # <-- ИЗМЕНЕНО: опциональный параметр
) -> list[int]:
    """ID новых слов уровня: опубликованы, НЕ stage=9 у пользователя."""
    q = (
        select(Word.id)
        .where(
            Word.level_id == level_id,
            Word.status == "published",
        )
    )

    if category_ids:
        # many-to-many: слово подходит, если есть хотя бы одна общая категория
        # (основная Word.category_id или связь через word_categories)
        m2m_subq = (
            select(WordCategory.word_id)
            .where(WordCategory.category_id.in_(category_ids))
        )
        q = q.where(
            or_(
                Word.category_id.in_(category_ids),
                Word.id.in_(m2m_subq),
            )
        )

    # Исключаем слова, где stage = 9 (выучено ИЛИ помечено «знаю»)
    learned_subq = (
        select(UserWordProgress.word_id)
        .where(
            UserWordProgress.user_id == user_id,
            UserWordProgress.stage == 9,
        )
    )
    q = q.where(Word.id.notin_(learned_subq))

    q = q.order_by(Word.id)
    if limit is not None:   # <-- ДОБАВЛЕНО: применяем limit только если задан
        q = q.limit(limit)
    
    result = await db.execute(q)
    return list(result.scalars().all())


async def _get_next_level(db: AsyncSession, current_level_id: int) -> Level | None:
    """Следующий уровень по order (A1 → A2 → B1 → B2)."""
    current = await db.get(Level, current_level_id)
    if not current:
        return None
    return await db.scalar(
        select(Level)
        .where(Level.order > current.order)
        .order_by(Level.order)
        .limit(1)
    )


async def _get_prev_level(db: AsyncSession, current_level_id: int) -> Level | None:
    """Предыдущий уровень по order."""
    current = await db.get(Level, current_level_id)
    if not current:
        return None
    return await db.scalar(
        select(Level)
        .where(Level.order < current.order)
        .order_by(Level.order.desc())
        .limit(1)
    )