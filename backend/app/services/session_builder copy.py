# backend/app/services/session_builder.py
from dataclasses import dataclass
from sqlalchemy import select, func
from app.models.models import Word, UserWordProgress, Level

SESSION_EXPANSION_BANNER_KEY = "expansion_banner_shown"  # флаг в settings пользователя


@dataclass
class SessionPlan:
    word_ids: list[int]
    expansion_used: bool          # показать баннер «слова уровня закончились…»
    expansion_level_code: str | None
    category_relaxed: bool        # добирали из других категорий


async def remaining_new_words(db, user_id: int, level_id: int, category_id: int | None) -> int:
    """Быстрый подсчёт остатка: опубликованные слова уровня, которых нет в прогрессе пользователя."""
    q = (
        select(func.count(Word.id))
        .outerjoin(UserWordProgress,
                   (UserWordProgress.word_id == Word.id) & (UserWordProgress.user_id == user_id))
        .where(Word.level_id == level_id, Word.status == "published", UserWordProgress.word_id.is_(None))
    )
    if category_id:
        q = q.where(Word.category_id == category_id)
    return (await db.execute(q)).scalar_one()


async def build_learning_session(
    db, user, level_id: int, category_id: int | None, size: int,
) -> SessionPlan:
    order = _expansion_order(db, level_id, user.expansion_policy)  # [L, L+1] / [L, L-1] / [L, L+1, L-1] / [L]

    picked: list[int] = []
    expansion_used = False
    expansion_level_code = None
    category_relaxed = False

    for lvl_id in order:
        if len(picked) >= size:
            break
        need = size - len(picked)
        ids = await _fetch_new_words(db, user.id, lvl_id, category_id, limit=need)

        # правило пула: если в выбранной категории слов нет — добирать из других категорий уровня
        if lvl_id != level_id and category_id and not ids:
            ids = await _fetch_new_words(db, user.id, lvl_id, None, limit=need)
            if ids:
                category_relaxed = True

        if lvl_id != level_id and ids:
            expansion_used = True
            expansion_level_code = (await db.get(Level, lvl_id)).code
        picked.extend(ids)

    return SessionPlan(
        word_ids=picked[:size],
        expansion_used=expansion_used,
        expansion_level_code=expansion_level_code,
        category_relaxed=category_relaxed,
    )

MAX_LEVEL_ID = 4  # B2

def _expansion_order(db, level_id: int, policy: str) -> list[int]:
    next_id = level_id + 1 if level_id < MAX_LEVEL_ID else None
    prev_id = level_id - 1 if level_id > 1 else None

    if policy == "next":
        return [level_id] + ([next_id] if next_id else [])
    if policy == "prev":
        return [level_id] + ([prev_id] if prev_id else [])
    if policy == "mixed":
        return [level_id] + ([next_id] if next_id else []) + ([prev_id] if prev_id else [])
    return [level_id]  # stop


async def _fetch_new_words(db, user_id, level_id, category_id, limit) -> list[int]:
    q = (
        select(Word.id)
        .outerjoin(UserWordProgress,
                   (UserWordProgress.word_id == Word.id) & (UserWordProgress.user_id == user_id))
        .where(Word.level_id == level_id, Word.status == "published", UserWordProgress.word_id.is_(None))
        .order_by(Word.id)
        .limit(limit)
    )
    if category_id:
        q = q.where(Word.category_id == category_id)
    return list((await db.execute(q)).scalars())