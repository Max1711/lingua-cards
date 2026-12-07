"""Оркестрация теста сессии: генерация, проверка ответов, ре-обучение."""
import random
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.services import spaced_repetition as sr
from app.models.models import Attempt, Session, UserWordProgress, Word, WordExample
from app.schemas.tests import (
    AnswerResult, AnswerSubmission, QuestionOut, RelearnQuestionOut, TestResultsOut, TestSessionOut,
    WordProgressOut,
)
from app.services import distractor_service
from app.services import test_generator as tg

from app.core.time import utcnow


async def generate_session_test(db: AsyncSession, session: Session) -> TestSessionOut:
    """Генерирует тест для сессии: 2 вопроса на каждое учившееся слово.
    
    Помеченные "знаю" (stage=9) исключаются (ТЗ п. 5.4).
    """
    questions: list[QuestionOut] = []
    
    for word_id in session.word_ids:
        progress = await db.get(UserWordProgress, (session.user_id, word_id))
        if progress and progress.stage == 9:
            continue  # помечено "знаю", пропускаем
        
        word = await db.get(Word, word_id)
        if word is None:
            continue
        
        word_dict = {
            "id": word.id,
            "word": word.word,
            "description": word.description,
            "transcription": word.transcription,
            "image_url": word.image_url,
            "audio_dict_url": word.audio_dict_url,
        }
        
        # Дистракторы
        desc_distractors = await distractor_service.get_description_distractors(
            db, word.id, word.level_id, word.category_id, count=3
        )
        word_distractors = await distractor_service.get_word_distractors(
            db, word.id, word.level_id, word.part_of_speech, count=3
        )
        
        # Генерируем 2 вопроса разных типов
        q1 = _generate_random_question(word_dict, desc_distractors, word_distractors, db)
        if q1:
            questions.append(_question_to_out(q1))
        
        # Второй вопрос — другого типа
        q2 = _generate_different_type_question(
            word_dict, desc_distractors, word_distractors, q1.type if q1 else None, db
        )
        if q2:
            questions.append(_question_to_out(q2))
    
    # Перемешиваем вопросы
    random.shuffle(questions)
    
    return TestSessionOut(
        session_id=session.id,
        questions=questions,
        total_questions=len(questions),
    )


def _generate_random_question(
    word: dict, desc_distractors: list, word_distractors: list, db
) -> tg.Question | None:
    """Генерирует случайный вопрос (T1-T4, T6, T10)."""
    question_types = [
        lambda: tg.generate_t1(word, desc_distractors),
        lambda: tg.generate_t2(word, word_distractors),
        lambda: tg.generate_t3(word, word_distractors),
        lambda: tg.generate_t4(word, word_distractors),
        lambda: tg.generate_t6(word),
    ]
    
    # T10 требует пример, добавляем отдельно
    # ... (упрощение: пока не генерируем T10, добавим позже)
    
    random.shuffle(question_types)
    for gen_func in question_types:
        q = gen_func()
        if q is not None:
            return q
    return None


def _generate_different_type_question(
    word: dict, desc_distractors: list, word_distractors: list, exclude_type: str | None, db
) -> tg.Question | None:
    """Генерирует вопрос другого типа (не такого, как первый)."""
    # Упрощение: просто генерируем ещё один случайный вопрос
    # В продакшене нужно отслеживать типы и избегать повторов
    return _generate_random_question(word, desc_distractors, word_distractors, db)


def _question_to_out(q: tg.Question) -> QuestionOut:
    """Конвертирует внутренний Question в QuestionOut (без correct_answer для фронтенда)."""
    return QuestionOut(
        id=q.id,
        type=q.type.value,
        word_id=q.word_id,
        stimulus=q.stimulus,
        correct_answer=None,  # НЕ отдаём правильный ответ!
        options=q.options,
        example_id=q.example_id,
    )


async def check_answer(
    db: AsyncSession, session: Session, submission: AnswerSubmission
) -> AnswerResult:
    """Проверяет ответ пользователя на вопрос."""
    parts = submission.question_id.split("_")
    if len(parts) < 3:
        raise ValueError(f"Invalid question_id format: {submission.question_id}")
    
    question_type = parts[0]
    word_id = int(parts[-1])
    
    word = await db.get(Word, word_id)
    if word is None:
        raise ValueError(f"Word {word_id} not found")
    
    is_correct, is_typo = _check_user_answer(
        question_type, submission.user_answer, word.word, word.description
    )
    
    # Сохраняем попытку с is_typo
    attempt = Attempt(
        user_id=session.user_id,
        word_id=word_id,
        session_id=session.id,
        test_type=question_type,
        is_correct=is_correct,
        is_typo=is_typo,
        created_at=utcnow(),  # <-- ЗАМЕНИТЬ
    )
    db.add(attempt)
    await db.flush()
    
    # Обновляем прогресс по алгоритму SR
    await update_progress(db, session, word_id, is_correct)
    
    return AnswerResult(
        question_id=submission.question_id,
        is_correct=is_correct,
        correct_answer=word.word if question_type != "T1" else word.description,
        is_typo=is_typo,
    )

async def generate_relearn_question(
    db: AsyncSession, session: Session, word_id: int
) -> RelearnQuestionOut:
    """Генерирует повторный вопрос для слова, в котором пользователь ошибся.
    
    Согласно Сценарию 5 ТЗ: показываем карточку снова, затем даём новый вопрос
    (другого типа, чем был провален).
    """
    word = await db.get(Word, word_id)
    if word is None or word_id not in session.word_ids:
        raise ValueError(f"Word {word_id} not found in session")
    
    # Получаем последнюю попытку по этому слову
    last_attempt = await db.scalar(
        select(Attempt)
        .where(
            Attempt.session_id == session.id,
            Attempt.word_id == word_id,
            Attempt.is_correct == False,
        )
        .order_by(Attempt.created_at.desc())
    )
    
    failed_type = last_attempt.test_type if last_attempt else None
    
    word_dict = {
        "id": word.id,
        "word": word.word,
        "description": word.description,
        "transcription": word.transcription,
        "image_url": word.image_url,
        "audio_dict_url": word.audio_dict_url,
    }
    
    desc_distractors = await distractor_service.get_description_distractors(
        db, word.id, word.level_id, word.category_id, count=3
    )
    word_distractors = await distractor_service.get_word_distractors(
        db, word.id, word.level_id, word.part_of_speech, count=3
    )
    
    # Генерируем вопрос другого типа (не того, что был провален)
    question = _generate_different_type_question(
        word_dict, desc_distractors, word_distractors, failed_type, db
    )
    
    if question is None:
        # Фолбэк: берём любой доступный вопрос
        question = _generate_random_question(word_dict, desc_distractors, word_distractors, db)
    
    return RelearnQuestionOut(
        word_id=word_id,
        word_data={
            "id": word.id,
            "word": word.word,
            "description": word.description,
            "transcription": word.transcription,
            "image_url": word.image_url,
            "audio_dict_url": word.audio_dict_url,
        },
        question=_question_to_out(question),
    )

async def update_progress(
    db: AsyncSession, session: Session, word_id: int, is_correct: bool
) -> UserWordProgress:
    """Обновляет прогресс слова на основе алгоритма SR (ТЗ п. 6)."""
    now = utcnow()
    progress = await db.get(UserWordProgress, (session.user_id, word_id))
    
    if progress is None:
        progress = UserWordProgress(
            user_id=session.user_id,
            word_id=word_id,
            stage=1,
            next_review_at=now,
            updated_at=now,
        )
        db.add(progress)
        await db.flush()
    
    # Применяем алгоритм SR
    if is_correct:
        outcome = sr.on_success(progress.stage, now)
    else:
        outcome = sr.on_failure(progress.stage, now)
    
    progress.stage = outcome.new_stage
    progress.next_review_at = outcome.next_review_at
    
    if is_correct:
        progress.correct_count += 1
    else:
        progress.wrong_count += 1
    
    progress.updated_at = now
    await db.commit()
    await db.refresh(progress)
    
    return progress

def _check_user_answer(
    question_type: str, user_answer: str, correct_word: str, correct_desc: str
) -> tuple[bool, bool]:
    """Проверяет ответ пользователя. Возвращает (is_correct, is_typo)."""
    user_answer = user_answer.strip()
    
    if question_type == "T1":
        # Сравнение описаний (упрощённое: точное совпадение)
        return user_answer.lower() == correct_desc.lower(), False
    
    elif question_type in ["T2", "T3", "T4", "T10"]:
        # Сравнение слов: точное совпадение ИЛИ допуск 1 опечатки
        if user_answer.lower() == correct_word.lower():
            return True, False
        # Расстояние Левенштейна ≤ 1
        if _levenshtein_distance(user_answer.lower(), correct_word.lower()) <= 1:
            return True, True
        return False, False
    
    elif question_type == "T6":
        # Ввод слова: точное совпадение ИЛИ допуск 1 опечатки
        if user_answer.lower() == correct_word.lower():
            return True, False
        if _levenshtein_distance(user_answer.lower(), correct_word.lower()) <= 1:
            return True, True
        return False, False
    
    return False, False


def _levenshtein_distance(s1: str, s2: str) -> int:
    """Вычисляет расстояние Левенштейна между двумя строками."""
    if len(s1) < len(s2):
        return _levenshtein_distance(s2, s1)
    
    if len(s2) == 0:
        return len(s1)
    
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    
    return previous_row[-1]


async def get_test_results(db: AsyncSession, session: Session) -> TestResultsOut:
    """Возвращает итоги теста сессии с детальной статистикой по каждому слову."""
    attempts = await db.execute(
        select(Attempt).where(
            Attempt.session_id == session.id,
        ).order_by(Attempt.created_at)
    )
    attempts = list(attempts.scalars().all())
    
    total = len(attempts)
    correct = sum(1 for a in attempts if a.is_correct)
    typos = sum(1 for a in attempts if a.is_typo)
    
    # Группируем попытки по словам
    word_attempts: dict[int, list[Attempt]] = {}
    for a in attempts:
        if a.word_id not in word_attempts:
            word_attempts[a.word_id] = []
        word_attempts[a.word_id].append(a)
    
    # Собираем прогресс по каждому слову
    words_progress: list[WordProgressOut] = []
    for word_id in session.word_ids:
        progress = await db.get(UserWordProgress, (session.user_id, word_id))
        word = await db.get(Word, word_id)
        if word is None:
            continue
        
        word_attempts_list = word_attempts.get(word_id, [])
        word_correct = sum(1 for a in word_attempts_list if a.is_correct)
        word_wrong = len(word_attempts_list) - word_correct
        
        words_progress.append(WordProgressOut(
            word_id=word_id,
            word=word.word,
            stage=progress.stage if progress else 1,
            is_correct=word_correct > 0 and word_wrong == 0,
            correct_count=progress.correct_count if progress else 0,
            wrong_count=progress.wrong_count if progress else 0,
            needs_relearn=word_wrong > 0,
        ))
    
    accuracy = (correct / total * 100) if total > 0 else 0
    
    return TestResultsOut(
        session_id=session.id,
        total_questions=total,
        correct_answers=correct,
        wrong_answers=total - correct,
        typos_accepted=typos,
        accuracy_percent=round(accuracy, 1),
        words_progress=words_progress,
        expansion_used=False,
        expansion_banner=None,
    )