"""Оркестрация теста сессии: генерация, проверка ответов, ре-обучение."""
import random
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import spaced_repetition as sr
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

    Помеченные «знаю» (known_source == marked_known) исключаются (ТЗ п. 5.4).
    Использует test_generator: на слово — 1 вопрос на распознавание +
    1 на воспроизведение (ТЗ п. 5.4, п. 7).
    """
    known_ids = set()
    for word_id in session.word_ids:
        progress = await db.get(UserWordProgress, (session.user_id, word_id))
        if progress and progress.known_source == "marked_known":
            known_ids.add(word_id)

    tg_questions = await tg.generate_session_test(db, session.word_ids, known_ids)
    questions = [_question_to_out(q) for q in tg_questions]

    return TestSessionOut(
        session_id=session.id,
        questions=questions,
        total_questions=len(questions),
    )


def _question_to_out(q: tg.TestQuestion) -> QuestionOut:
    """Конвертирует внутренний TestQuestion в QuestionOut.

    Правильный ответ клиенту НЕ отдаётся — проверка выполняется на сервере
    (ТЗ п. 2: все данные проверяются на сервере; п. 7).
    """
    return QuestionOut(
        id=q.question_id,
        type=q.test_type,
        word_id=q.word_id,
        stimulus=q.prompt,
        correct_answer=None,
        options=q.options,
        example_id=None,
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
    """Генерирует карточку + повторный вопрос для проваленного слова (ТЗ п. 5.4).

    Тип вопроса не повторяет последний проваленный тип для этого слова.
    """
    word = await db.get(Word, word_id)
    if word is None or word_id not in session.word_ids:
        raise ValueError(f"Word {word_id} not found in session")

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

    # Генерируем пару вопросов через test_generator и берём вопрос другого типа
    questions = await tg.generate_session_test(db, [word_id], set())
    candidates = [q for q in questions if q.test_type != failed_type]
    question = candidates[0] if candidates else (questions[0] if questions else None)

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
        question=_question_to_out(question) if question else None,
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