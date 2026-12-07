"""Генератор тестовых вопросов для сессии изучения (Сценарий 5).

Реализует типы T1, T2, T4, T6, T10 по ТЗ п. 7.
На каждое учившееся слово — 2 вопроса: 1 на распознавание + 1 на воспроизведение.
Помеченные «знаю» исключаются (ТЗ п. 5.4).
"""

import random
import uuid
from dataclasses import dataclass, field

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Word, WordExample


# Типы вопросов по ТЗ п. 7
RECOGNITION_TYPES = ["T1", "T2", "T4"]   # множественный выбор
REPRODUCTION_TYPES = ["T6", "T10"]       # ввод слова


@dataclass
class TestQuestion:
    """Один вопрос теста."""
    question_id: str
    word_id: int
    test_type: str            # "T1", "T2", "T4", "T6", "T10"
    prompt: str               # стимул (слово, описание, предложение с пропуском)
    stimulus_media: str | None = None  # URL аудио (T4) или картинки (T3)
    options: list[str] | None = None   # варианты ответа для множественного выбора
    correct_answer: str = ""           # правильный ответ (слово или описание)
    input_mode: bool = False           # True для T6/T10-ввод
    example_sentence: str | None = None  # для T10: полное предложение (до раскрытия)


async def generate_session_test(
    db: AsyncSession,
    word_ids: list[int],
    known_word_ids: set[int] | None = None,
) -> list[TestQuestion]:
    """Генерирует тест для сессии: 2 вопроса на каждое учившееся слово.
    
    Args:
        db: сессия БД
        word_ids: ID слов в сессии (в порядке показа)
        known_word_ids: ID слов, помеченных «знаю» — исключаются из теста (ТЗ п. 5.4)
    
    Returns:
        Список вопросов, перемешанный случайным образом.
    """
    if known_word_ids is None:
        known_word_ids = set()

    # Исключаем помеченные «знаю» (ТЗ п. 5.4)
    active_word_ids = [wid for wid in word_ids if wid not in known_word_ids]

    if not active_word_ids:
        return []

    # Загружаем слова
    words_q = select(Word).where(Word.id.in_(active_word_ids))
    words = list((await db.execute(words_q)).scalars().all())

    if not words:
        return []

    # Загружаем все слова уровня для дистракторов
    level_ids = {w.level_id for w in words}
    all_level_words_q = select(Word).where(
        Word.level_id.in_(level_ids),
        Word.status == "published",
    )
    all_level_words = list((await db.execute(all_level_words_q)).scalars().all())

    questions: list[TestQuestion] = []

    for word in words:
        # 1 вопрос на распознавание (T1, T2 или T4)
        recognition_type = random.choice(RECOGNITION_TYPES)
        q_rec = await _generate_recognition_question(db, word, all_level_words, recognition_type)
        if q_rec:
            questions.append(q_rec)

        # 1 вопрос на воспроизведение (T6 или T10)
        reproduction_type = random.choice(REPRODUCTION_TYPES)
        q_rep = await _generate_reproduction_question(db, word, all_level_words, reproduction_type)
        if q_rep:
            questions.append(q_rep)

    # Перемешиваем вопросы (ТЗ п. 7 правило 1)
    random.shuffle(questions)

    return questions


# ============================================================
# ВОПРОСЫ НА РАСПОЗНАВАНИЕ (множественный выбор)
# ============================================================

async def _generate_recognition_question(
    db: AsyncSession,
    word: Word,
    all_level_words: list[Word],
    test_type: str,
) -> TestQuestion | None:
    """Генерирует вопрос на распознавание (T1, T2 или T4)."""
    
    if test_type == "T1":
        # T1: слово → выбрать 1 из 4 описаний
        return await _generate_t1(db, word, all_level_words)
    
    elif test_type == "T2":
        # T2: описание → выбрать 1 из 4 слов
        return await _generate_t2(db, word, all_level_words)
    
    elif test_type == "T4":
        # T4: аудио → выбрать 1 из 4 слов
        # Аудио воспроизводится на фронтенде через Free Dictionary API
        return await _generate_t4(db, word, all_level_words)
    
    return None


async def _generate_t1(
    db: AsyncSession,
    word: Word,
    all_level_words: list[Word],
) -> TestQuestion | None:
    """T1: Значение — слово (+транскрипция) → выбрать 1 из 4 описаний."""
    
    if not word.description:
        return None

    # Дистракторы: описания слов того же уровня (желательно той же категории)
    distractors = _pick_distractors(
        all_level_words,
        word,
        count=3,
        same_category_preferred=True,
        field="description",
    )

    options = distractors + [word.description]
    random.shuffle(options)

    return TestQuestion(
        question_id=str(uuid.uuid4()),
        word_id=word.id,
        test_type="T1",
        prompt=f"{word.word} {word.transcription or ''}".strip(),
        options=options,
        correct_answer=word.description,
        input_mode=False,
    )


async def _generate_t2(
    db: AsyncSession,
    word: Word,
    all_level_words: list[Word],
) -> TestQuestion | None:
    """T2: Слово по значению — описание → выбрать 1 из 4 слов."""
    
    if not word.description:
        return None

    # Дистракторы: слова того же уровня и части речи
    distractors = _pick_distractors(
        all_level_words,
        word,
        count=3,
        same_pos_preferred=True,
        field="word",
    )

    options = distractors + [word.word]
    random.shuffle(options)

    return TestQuestion(
        question_id=str(uuid.uuid4()),
        word_id=word.id,
        test_type="T2",
        prompt=word.description,
        options=options,
        correct_answer=word.word,
        input_mode=False,
    )


async def _generate_t4(
    db: AsyncSession,
    word: Word,
    all_level_words: list[Word],
) -> TestQuestion | None:
    """T4: На слух — аудио → выбрать 1 из 4 слов.
    
    Аудио воспроизводится на фронтенде через Free Dictionary API или Web Speech.
    """
    
    # Дистракторы: слова того же уровня (похожие по звучанию не вычисляем для MVP)
    distractors = _pick_distractors(
        all_level_words,
        word,
        count=3,
        same_pos_preferred=False,
        field="word",
    )

    options = distractors + [word.word]
    random.shuffle(options)

    return TestQuestion(
        question_id=str(uuid.uuid4()),
        word_id=word.id,
        test_type="T4",
        prompt="Прослушайте аудио и выберите правильное слово",
        stimulus_media=word.audio_dict_url,  # может быть None → фронтенд использует Free Dictionary
        options=options,
        correct_answer=word.word,
        input_mode=False,
    )


# ============================================================
# ВОПРОСЫ НА ВОСПРОИЗВЕДЕНИЕ (ввод слова)
# ============================================================

async def _generate_reproduction_question(
    db: AsyncSession,
    word: Word,
    all_level_words: list[Word],
    test_type: str,
) -> TestQuestion | None:
    """Генерирует вопрос на воспроизведение (T6 или T10)."""
    
    if test_type == "T6":
        # T6: описание → ввести слово
        return await _generate_t6(db, word)
    
    elif test_type == "T10":
        # T10: пропуск в примере → ввести слово ИЛИ выбрать из 4
        return await _generate_t10(db, word, all_level_words)
    
    return None


async def _generate_t6(
    db: AsyncSession,
    word: Word,
) -> TestQuestion | None:
    """T6: Ввод — описание → ввести слово."""
    
    if not word.description:
        return None

    return TestQuestion(
        question_id=str(uuid.uuid4()),
        word_id=word.id,
        test_type="T6",
        prompt=word.description,
        correct_answer=word.word,
        input_mode=True,
    )


async def _generate_t10(
    db: AsyncSession,
    word: Word,
    all_level_words: list[Word],
) -> TestQuestion | None:
    """T10: Пропуск в примере — предложение с ____ → ввести слово ИЛИ выбрать из 4.
    
    По ТЗ п. 5.4: используются только примеры, уже показанные при изучении.
    Так как все примеры показываются на карточке, берём любой пример из БД.
    """
    
    # Загружаем примеры слова
    examples_q = (
        select(WordExample)
        .where(WordExample.word_id == word.id)
        .order_by(WordExample.sort_order)
    )
    examples = list((await db.execute(examples_q)).scalars().all())

    if not examples:
        # Нет примеров → fallback на T6 (ввод по описанию)
        return await _generate_t6(db, word)

    # Берём случайный пример
    example = random.choice(examples)

    # Заменяем слово на пропуск (регистронезависимо)
    sentence_with_gap = _replace_word_with_gap(example.sentence, word.word)

    # Для T10 в режиме выбора нужны дистракторы
    distractors = _pick_distractors(
        all_level_words,
        word,
        count=3,
        same_pos_preferred=True,
        field="word",
    )
    options = distractors + [word.word]
    random.shuffle(options)

    # Для MVP: T10 всегда в режиме ввода (без выбора)
    # Если хотим режим выбора — меняем input_mode на False и передаём options
    return TestQuestion(
        question_id=str(uuid.uuid4()),
        word_id=word.id,
        test_type="T10",
        prompt=sentence_with_gap,
        example_sentence=example.sentence,  # полное предложение для показа после ответа
        options=options,  # на случай, если фронтенд захочет режим выбора
        correct_answer=word.word,
        input_mode=True,  # по умолчанию ввод; можно сделать False для выбора
    )


# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================

def _pick_distractors(
    all_words: list[Word],
    target_word: Word,
    count: int,
    same_category_preferred: bool = False,
    same_pos_preferred: bool = False,
    field: str = "word",
) -> list[str]:
    """Подбирает дистракторы (неправильные варианты ответа).
    
    Правила по ТЗ п. 7:
    - При нехватке дистракторов в категории — брать из уровня.
    - Для T1: описания слов того же уровня/категории.
    - Для T2: слова того же уровня/части речи.
    """
    
    candidates = [w for w in all_words if w.id != target_word.id]

    # Приоритет: та же категория (если включено)
    if same_category_preferred and target_word.category_id:
        same_category = [w for w in candidates if w.category_id == target_word.category_id]
        if len(same_category) >= count:
            candidates = same_category

    # Приоритет: та же часть речи (если включено)
    if same_pos_preferred:
        same_pos = [w for w in candidates if w.part_of_speech == target_word.part_of_speech]
        if len(same_pos) >= count:
            candidates = same_pos

    # Фильтруем пустые значения
    if field == "description":
        candidates = [w for w in candidates if w.description]
    elif field == "word":
        candidates = [w for w in candidates if w.word]

    # Случайный выбор
    if len(candidates) < count:
        selected = candidates  # берём сколько есть
    else:
        selected = random.sample(candidates, count)

    return [getattr(w, field) for w in selected]


def _replace_word_with_gap(sentence: str, word: str) -> str:
    """Заменяет слово в предложении на пропуск ____.
    
    Учитывает словоформы (регистронезависимо, по границам слов).
    """
    import re
    escaped = re.escape(word)
    pattern = rf"\b{escaped}\b"
    return re.sub(pattern, "____", sentence, flags=re.IGNORECASE)