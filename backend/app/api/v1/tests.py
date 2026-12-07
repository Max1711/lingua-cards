from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.models import User, Session
from app.schemas.tests import (
    GenerateTestRequest, GenerateTestResponse,
    SubmitTestRequest, SubmitTestResponse,
    TestQuestionOut, WordResult,
)
from app.services import test_generator
from app.services import spaced_repetition as sr
from app.core.time import utcnow

router = APIRouter(prefix="/sessions/{session_id}", tags=["tests"])


@router.post("/test", response_model=GenerateTestResponse)
async def generate_test(
    session_id: int,
    req: GenerateTestRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Генерирует тест для сессии изучения (Сценарий 5, шаг 1).
    
    На каждое учившееся слово — 2 вопроса разных типов.
    Помеченные «знаю» исключаются.
    """
    session = await db.get(Session, session_id)
    if not session or session.user_id != user.id:
        raise HTTPException(404, "Session not found")

    known_ids = set(req.known_word_ids)
    questions = await test_generator.generate_session_test(
        db, session.word_ids, known_ids
    )

    if not questions:
        raise HTTPException(400, "Нет слов для теста (все помечены как «знаю»)")

    return GenerateTestResponse(
        questions=[
            TestQuestionOut(
                question_id=q.question_id,
                word_id=q.word_id,
                test_type=q.test_type,
                prompt=q.prompt,
                stimulus_media=q.stimulus_media,
                options=q.options,
                correct_answer=q.correct_answer,
                input_mode=q.input_mode,
                example_sentence=q.example_sentence,
            )
            for q in questions
        ],
        total_questions=len(questions),
    )


@router.post("/submit-test", response_model=SubmitTestResponse)
async def submit_test(
    session_id: int,
    req: SubmitTestRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Обрабатывает результаты теста и обновляет прогресс слов (ТЗ п. 5.5).
    
    Логика:
    - Оба вопроса верны → слово на этап 2 (next_review_at = +15 мин)
    - Есть ошибка → требуется ре-обучение (карточка + повторный тест)
    - Вторая неудача → флаг «сложное» (is_difficult=True), всё равно этап 2
    """
    from sqlalchemy import select
    from app.models.models import UserWordProgress, Word

    session = await db.get(Session, session_id)
    if not session or session.user_id != user.id:
        raise HTTPException(404, "Session not found")

    # Группируем ответы по word_id
    word_answers: dict[int, list[bool]] = {}
    for ans in req.answers:
        word_answers.setdefault(ans.word_id, []).append(ans.is_correct)

    known_ids = set(req.known_word_ids)
    word_results: list[WordResult] = []
    successful = 0
    failed = 0

    for word_id, answers in word_answers.items():
        if word_id in known_ids:
            continue  # помеченные «знаю» не обрабатываем

        # Загружаем слово для имени
        word = await db.get(Word, word_id)
        if not word:
            continue

        # Проверяем/создаём прогресс
        progress = await db.get(UserWordProgress, (user.id, word_id))
        if progress is None:
            progress = UserWordProgress(
                user_id=user.id,
                word_id=word_id,
                stage=1,
                next_review_at=utcnow(),
                updated_at=utcnow(),
            )
            db.add(progress)
            await db.flush()

        # Определяем успех: оба вопроса верны (ТЗ п. 5.5)
        all_correct = all(answers)

        if all_correct:
            # Успех → этап 2, next_review_at = +15 мин (ТЗ п. 6.1)
            progress.stage = 2
            progress.next_review_at = sr.interval_from_now(2, utcnow())
            progress.is_difficult = False
            progress.updated_at = utcnow()
            successful += 1
            word_results.append(WordResult(
                word_id=word_id,
                word=word.word,
                success=True,
                is_difficult=False,
                needs_relearning=False,
            ))
        else:
            # Ошибка → ре-обучение (ТЗ п. 5.5)
            # Проверяем, была ли уже попытка ре-обучения (флаг в сессии или счётчик)
            # Для MVP: первая ошибка → ре-обучение, вторая → флаг «сложное»
            # Упрощение: если stage уже 1 (первый раз), то ре-обучение без флага
            # Если stage > 1 или уже был откат → флаг «сложное»
            
            is_second_failure = progress.stage > 1 or progress.is_difficult
            
            if is_second_failure:
                # Вторая неудача → флаг «сложное», всё равно этап 2
                progress.stage = 2
                progress.next_review_at = sr.interval_from_now(2, utcnow())
                progress.is_difficult = True
            else:
                # Первая неудача → ре-обучение, остаёмся на этапе 1
                progress.stage = 1
                progress.next_review_at = utcnow()  # повторить сразу
                progress.is_difficult = False
            
            progress.updated_at = utcnow()
            failed += 1
            word_results.append(WordResult(
                word_id=word_id,
                word=word.word,
                success=False,
                is_difficult=is_second_failure,
                needs_relearning=True,
            ))

    await db.commit()

    return SubmitTestResponse(
        total_words=len(word_results),
        successful_words=successful,
        failed_words=failed,
        word_results=word_results,
        next_review_in_minutes=15,
    )