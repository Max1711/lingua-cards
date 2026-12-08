from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.models import User, Session, Attempt
from app.schemas.tests import (
    GenerateTestRequest, GenerateTestResponse,
    SubmitTestRequest, SubmitTestResponse,
    TestQuestionOut, WordResult,
    CheckAnswerRequest, CheckAnswerResponse,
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
                input_mode=q.input_mode,
                example_sentence=q.example_sentence,
            )
            for q in questions
        ],
        total_questions=len(questions),
    )


@router.post("/check-answer", response_model=CheckAnswerResponse)
async def check_answer(
    session_id: int,
    req: CheckAnswerRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Серверная проверка одного ответа (ТЗ п. 2, п. 7).

    Правильный ответ не передаётся клиенту в /test; фидбек о корректности
    формируется на сервере. Ответ не сохраняется — попытка фиксируется
    только при submit-test (история = атомарная запись).
    """
    from app.services.test_service import _check_user_answer

    session = await db.get(Session, session_id)
    if not session or session.user_id != user.id:
        raise HTTPException(404, "Session not found")

    known_ids = set()
    questions = await test_generator.generate_session_test(
        db, session.word_ids, known_ids
    )
    q = next((x for x in questions if x.question_id == req.question_id), None)
    if q is None:
        raise HTTPException(404, "Question not found")

    from app.models.models import Word as WordModel
    w = await db.get(WordModel, q.word_id)
    if w is None:
        raise HTTPException(404, "Word not found")

    is_correct, is_typo = _check_user_answer(
        q.test_type, req.user_answer or "", w.word, w.description
    )
    return CheckAnswerResponse(
        question_id=req.question_id,
        is_correct=is_correct,
        correct_answer=q.correct_answer,
        is_typo=is_typo,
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

    # Идемпотентность: повторная отправка того же запроса не должна
    # дублировать попытки и повторно менять этап (ТЗ п. 6.2, 11.1, 17).
    from sqlalchemy import select as sa_select
    if req.idempotency_key:
        existing = (await db.execute(
            sa_select(Attempt).where(Attempt.idempotency_key == req.idempotency_key).limit(1)
        )).scalar_one_or_none()
        if existing is not None:
            return SubmitTestResponse(
                total_words=0, successful_words=0, failed_words=0,
                word_results=[], next_review_in_minutes=15,
            )

    # Серверная проверка ответов: корректность определяется по user_answer,
    # клиентскому is_correct не доверяем (ТЗ п. 2, п. 7).
    from app.services.test_service import _check_user_answer

    word_answers: dict[int, list[bool]] = {}
    for ans in req.answers:
        w = await db.get(Word, ans.word_id)
        if w is None:
            continue
        qtype = ans.question_id.split("_")[0] if ans.question_id else "T2"
        is_correct, is_typo = _check_user_answer(qtype, ans.user_answer or "", w.word, w.description)
        word_answers.setdefault(ans.word_id, []).append(is_correct)
        db.add(Attempt(
            user_id=user.id,
            word_id=ans.word_id,
            session_id=session.id,
            test_type=qtype,
            is_correct=is_correct,
            is_typo=is_typo,
            answer_payload={"user_answer": ans.user_answer, "question_id": ans.question_id},
            idempotency_key=(req.idempotency_key + ":" + ans.question_id) if req.idempotency_key else ans.idempotency_key,
            created_at=utcnow(),
        ))
    await db.flush()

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

        # Определяем успех: оба вопроса верны (ТЗ п. 5.4)
        all_correct = all(answers) and len(answers) >= 1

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