from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.models import (
    Category, Level, UserWordProgress, Word, WordExample, WordMedia,
)
from app.schemas.words import DictionaryOut, WordCardOut, WordListItem

LEVEL_NAMES = {
    "A1": "Начинающий",
    "A2": "Элементарный",
    "B1": "Средний",
    "B2": "Выше среднего",
}

async def get_session_words(
    db: AsyncSession,
    word_ids: list[int],
) -> list[WordCardOut]:
    """Загружает полные карточки слов по списку ID."""
    if not word_ids:
        return []

    # Загружаем слова с примерами, уровнями и категориями
    q = (
        select(Word)
        .options(
            selectinload(Word.examples),  # <-- УБРАЛИ .order_by()
            selectinload(Word.level),
            selectinload(Word.category),
        )
        .where(Word.id.in_(word_ids))
    )
    result = await db.execute(q)
    words = result.scalars().unique().all()

    # Сортируем в порядке word_ids (не по id)
    words_map = {w.id: w for w in words}
    cards = []
    for wid in word_ids:
        w = words_map.get(wid)
        if w is None:
            continue

        # Сортируем примеры по sort_order в Python
        sorted_examples = sorted(w.examples, key=lambda ex: ex.sort_order)
        examples = [
            ExampleOut(
                id=ex.id,
                sentence=ex.sentence,
                audio_url=ex.audio_url,
                video_clip_id=ex.video_clip_id,
                sort_order=ex.sort_order,
            )
            for ex in sorted_examples
        ]

        cards.append(WordCardOut(
            id=w.id,
            word=w.word,
            part_of_speech=w.part_of_speech,
            transcription=w.transcription,
            description=w.description,
            image_url=w.image_url,
            audio_dict_url=w.audio_dict_url,
            level_id=w.level.id,
            level_code=w.level.code,
            level_name=LEVEL_NAMES.get(w.level.code, w.level.code),
            category_id=w.category_id,
            category_name=w.category.name if w.category else None,
            examples=examples,
        ))

    return cards

async def get_word_card(db: AsyncSession, word_id: int) -> WordCardOut | None:
    """Полная карточка: слово + примеры + медиа (Сценарий 4)."""
    q = (
        select(Word)
        .options(
            selectinload(Word.examples),
            selectinload(Word.category),
            selectinload(Word.level),
        )
        .where(Word.id == word_id, Word.status == "published")
    )
    word = (await db.execute(q)).unique().scalar_one_or_none()
    if word is None:
        return None

    media_q = select(WordMedia).where(WordMedia.word_id == word_id).order_by(WordMedia.id)
    media = list((await db.execute(media_q)).scalars())

    return WordCardOut(
        id=word.id,
        word=word.word,
        part_of_speech=word.part_of_speech,
        level_code=word.level.code,
        transcription=word.transcription,
        description=word.description,
        category_name=word.category.name,
        image_url=word.image_url,
        audio_dict_url=word.audio_dict_url,
        examples=[
            ExampleOut(
                id=e.id, sentence=e.sentence,
                audio_url=e.audio_url, sort_order=e.sort_order,
            )
            for e in word.examples
        ],
        media=[
            WordMediaOut(
                id=m.id, type=m.type, source=m.source, source_url=m.source_url,
                start_sec=m.start_sec, end_sec=m.end_sec, subtitle_text=m.subtitle_text,
            )
            for m in media
        ],
    )


# Маппинг прогресса → статус (по ТЗ п. 12: нет записи = new; stage 9 = learned/known)
def _derive_status(progress: UserWordProgress | None) -> str:
    if progress is None:
        return "new"
    if progress.is_hidden:
        return "hidden"
    if progress.stage == 9:
        return "known" if progress.known_source == "marked_known" else "learned"
    if progress.is_difficult:
        return "difficult"
    return "learning"


async def list_dictionary(
    db: AsyncSession,
    user_id: int,
    *,
    page: int = 1,
    page_size: int = 50,
    search: str | None = None,
    level: str | None = None,
    category_slug: str | None = None,
    status: str | None = None,
    sort: str = "word", 
) -> DictionaryOut:
    """Список слов пользователя с фильтрами (Сценарий 8)."""
    # 1) базовый селект слов
    q = (
        select(Word, UserWordProgress)
        .outerjoin(
            UserWordProgress,
            (UserWordProgress.word_id == Word.id) & (UserWordProgress.user_id == user_id),
        )
        .where(Word.status == "published")
    )
    if search:
        q = q.where(or_(
            Word.word.ilike(f"%{search}%"),
            Word.description.ilike(f"%{search}%"),
        ))
    if level:
        q = q.join(Word.level).where(Level.code == level.upper())
    if category_slug:
        q = q.join(Word.category).where(Category.slug == category_slug)
     # Сортировка
    if sort == "added":
        q = q.order_by(Word.id.desc())
    elif sort == "status":
        q = q.order_by(UserWordProgress.stage.asc().nulls_last())
    else:  # по умолчанию по алфавиту
        q = q.order_by(Word.word)

    # 2) подсчёт total (важно для пагинации)
    count_q = select(func.count()).select_from(q.subquery())
    total = (await db.execute(count_q)).scalar_one()

    # 3) пагинация + подгрузка связей
    page_q = (
        q.options(selectinload(Word.level), selectinload(Word.category))
        .order_by(Word.word)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await db.execute(page_q)).unique().all()

    # 4) преобразование в DTO
    items: list[WordListItem] = []
    for word, progress in rows:
        s = _derive_status(progress, False)
        if status and s != status:
            continue  # пост-фильтр по статусу (прогресс уже джойнен)
        items.append(WordListItem(
            id=word.id,
            word=word.word,
            part_of_speech=word.part_of_speech,
            level_code=word.level.code,
            category_name=word.category.name,
            status=s,
            stage=progress.stage if progress else None,
            is_difficult=bool(progress and progress.is_difficult),
        ))

    return DictionaryOut(items=items, total=total, page=page, page_size=page_size)


# локальный импорт для читаемости
from app.schemas.words import ExampleOut, WordMediaOut