from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Word, WordExample, WordCategory
from app.schemas.admin import WordCreate, WordUpdate, ExampleCreate, ExampleUpdate


async def create_word(db: AsyncSession, data: WordCreate) -> Word:
    word = Word(**data.model_dump())
    db.add(word)
    await db.commit()
    await db.refresh(word)
    return word


async def get_word(db: AsyncSession, word_id: int) -> Word | None:
    return await db.get(Word, word_id)


async def list_words(
    db: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 50,
    search: str | None = None,
    level_id: int | None = None,
    category_id: int | None = None,
    status: str | None = None,
) -> tuple[list[Word], int]:
    q = select(Word)
    if search:
        q = q.where(Word.word.ilike(f"%{search.strip()}%"))
    if level_id is not None:
        q = q.where(Word.level_id == level_id)
    if category_id is not None:
        # ТЗ п.3.3: фильтр по связи many-to-many word_categories
        q = q.join(WordCategory, WordCategory.word_id == Word.id).where(
            WordCategory.category_id == category_id
        )
    if status:
        q = q.where(Word.status == status)

    total = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    rows = await db.execute(
        q.order_by(Word.id).offset((page - 1) * page_size).limit(page_size)
    )
    return list(rows.scalars().all()), total


async def update_word(db: AsyncSession, word: Word, data: WordUpdate) -> Word:
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(word, key, value)
    await db.commit()
    await db.refresh(word)
    return word


async def delete_word(db: AsyncSession, word: Word) -> None:
    await db.delete(word)
    await db.commit()


async def archive_word(db: AsyncSession, word: Word) -> Word:
    """Архивирование вместо физического удаления (ТЗ п.10).

    Архивное слово исключается из новых сессий (выборка требует status='published'),
    но остаётся в истории и статистике пользователей; прогресс не трогается.
    """
    word.status = "archived"
    await db.commit()
    await db.refresh(word)
    return word


async def create_example(db: AsyncSession, word_id: int, data: ExampleCreate) -> WordExample:
    example = WordExample(word_id=word_id, **data.model_dump())
    db.add(example)
    await db.commit()
    await db.refresh(example)
    return example


async def get_example(db: AsyncSession, example_id: int) -> WordExample | None:
    return await db.get(WordExample, example_id)


async def update_example(db: AsyncSession, example: WordExample, data: ExampleUpdate) -> WordExample:
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(example, key, value)
    await db.commit()
    await db.refresh(example)
    return example


async def delete_example(db: AsyncSession, example: WordExample) -> None:
    await db.delete(example)
    await db.commit()