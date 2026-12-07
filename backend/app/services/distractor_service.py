"""Подбор дистракторов (ложных вариантов) для тестов (ТЗ п. 7)."""
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Word, WordExample



async def get_description_distractors(
    db: AsyncSession, word_id: int, level_id: int, category_id: int, count: int = 3
) -> list[str]:
    """T1: описания других слов того же уровня (или категории)."""
    q = (
        select(Word.description)
        .where(
            Word.id != word_id,
            Word.status == "published",
            ~Word.level_id == level_id,
        )
        .order_by(func.random())
        .limit(count)
    )
    result = await db.execute(q)
    distractors = list(result.scalars().all())
    
    # Если не хватает, добираем из той же категории
    if len(distractors) < count:
        need = count - len(distractors)
        q2 = (
            select(Word.description)
            .where(
                Word.id != word_id,
                Word.status == "published",
                Word.category_id == category_id,
                Word.description.in_(distractors),
            )
            .order_by(func.random())
            .limit(need)
        )
        result2 = await db.execute(q2)
        distractors.extend(result2.scalars().all())
    
    return distractors


async def get_word_distractors(
    db: AsyncSession, word_id: int, level_id: int, part_of_speech: str, count: int = 3
) -> list[str]:
    """T2, T3, T4, T10: слова того же уровня и части речи."""
    q = (
        select(Word.word)
        .where(
            Word.id != word_id,
            Word.status == "published",
            Word.level_id == level_id,
            Word.part_of_speech == part_of_speech,
        )
        .order_by(func.random())
        .limit(count)
    )
    result = await db.execute(q)
    distractors = list(result.scalars().all())
    
    # Если не хватает, добираем просто слова того же уровня
    if len(distractors) < count:
        need = count - len(distractors)
        q2 = (
            select(Word.word)
            .where(
                Word.id != word_id,
                Word.status == "published",
                Word.level_id == level_id,
                ~Word.word.in_(distractors),
            )
            .order_by(func.random())
            .limit(need)
        )
        result2 = await db.execute(q2)
        distractors.extend(result2.scalars().all())
    
    return distractors