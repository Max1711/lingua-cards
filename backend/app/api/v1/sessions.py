from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.time import utcnow
from app.models.models import User, Session, UserWordProgress, Word
from app.schemas.sessions import (
    SessionOptionsOut,
    CreateSessionRequest,
    SessionOut,
)
from app.services import sessions_service, review_queue

from app.schemas.words import WordCardOut
from app.services import words_service

from app.schemas.review import ReviewQueueOut, ReviewQueueItemOut, ReviewAnswerRequest, ReviewAnswerResponse
from app.services import review_queue
from app.services.spaced_repetition import on_success, on_failure

from app.services import test_generator
from app.schemas.tests import TestQuestionOut

router = APIRouter(prefix="/sessions", tags=["sessions"])


# ============================================================
# СТАТИЧЕСКИЕ РОУТЫ (ОБЯЗАТЕЛЬНО ВЫШЕ ДИНАМИЧЕСКИХ)
# ============================================================

@router.get("/options", response_model=SessionOptionsOut)
async def session_options(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Опции для экрана выбора сессии (Сценарий 3, шаг 1)."""
    return await sessions_service.get_session_options(db, user)


@router.post("", response_model=SessionOut, status_code=201)
async def create_session(
    req: CreateSessionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Создать сессию изучения новых слов (Сценарий 3, шаг 4)."""
    return await sessions_service.create_learning_session(
        db, user, req.level_id, req.category_ids, req.size
    )


@router.get("/review-queue", response_model=ReviewQueueOut)
async def review_queue_status(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Очередь повторений (Сценарий 7, шаг 1)."""
    queue = await review_queue.get_review_queue(db, user.id)
    overdue_count = sum(1 for w in queue if w["is_overdue"])

    return ReviewQueueOut(
        total_due=len(queue),
        overdue_count=overdue_count,
        words=[
            ReviewQueueItemOut(
                word_id=w["word_id"],
                word=w["word"],
                stage=w["stage"],
                next_review_at=w["next_review_at"],
                is_overdue=w["is_overdue"],
            )
            for w in queue
        ],
    )



@router.post("/review", response_model=SessionOut, status_code=201)
async def create_review_session_endpoint(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Создать сессию повторения (Сценарий 7, шаг 2)."""
    queue = await review_queue.get_review_queue(db, user.id)
    monthly_ids = await review_queue.get_monthly_review_words(db, user.id)

    word_ids = [w["word_id"] for w in queue]
    all_words = list(dict.fromkeys(word_ids + monthly_ids))

    if not all_words:
        raise HTTPException(404, "Нет слов к повторению")

    session = Session(
        user_id=user.id,
        type="review",
        word_ids=all_words,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return SessionOut(
        id=session.id,
        type=session.type,
        word_ids=session.word_ids,
        total_words=len(session.word_ids),
        expansion_info=None,
    )

@router.post("/{session_id}/review-answer", response_model=ReviewAnswerResponse)
async def submit_review_answer(
    session_id: int,
    req: ReviewAnswerRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Обрабатывает ответ на вопрос повторения и применяет алгоритм SR (ТЗ п. 6.1)."""
    session = await db.get(Session, session_id)
    if not session or session.user_id != user.id or session.type != "review":
        raise HTTPException(404, "Review session not found")

    if req.word_id not in session.word_ids:
        raise HTTPException(400, "Слово не входит в сессию повторения")

    # Загружаем прогресс
    progress = await db.get(UserWordProgress, (user.id, req.word_id))
    if progress is None:
        raise HTTPException(404, "Прогресс слова не найден")

    # Загружаем слово для имени
    word = await db.get(Word, req.word_id)

    # Серверная проверка ответа: клиентскому is_correct не доверяем (ТЗ п. 2, п. 7).
    # Самопроверка «Помню / Не помню» — резервный вариант (user_answer == "self:known"/"self:forgot").
    from app.services.test_service import _check_user_answer
    if req.user_answer in ("self:known",):
        is_correct = True
    elif req.user_answer in ("self:forgot",):
        is_correct = False
    elif word is not None and req.user_answer:
        is_correct, _is_typo = _check_user_answer(
            req.test_type, req.user_answer, word.word, word.description
        )
    else:
        is_correct = bool(req.is_correct)

    # Применяем алгоритм SR (ТЗ п. 6.1)
    now = utcnow()
    if is_correct:
        outcome = on_success(progress.stage, now)
        progress.is_difficult = False
    else:
        outcome = on_failure(progress.stage, now)
        # Если уже было сложным и снова ошибка — оставляем флаг
        if progress.is_difficult:
            progress.is_difficult = True

    progress.stage = outcome.new_stage
    progress.next_review_at = outcome.next_review_at
    progress.updated_at = now

    # Обновляем счётчики (по серверной оценке корректности)
    if is_correct:
        progress.correct_count = (progress.correct_count or 0) + 1
    else:
        progress.wrong_count = (progress.wrong_count or 0) + 1

    await db.commit()

    return ReviewAnswerResponse(
        word_id=req.word_id,
        word=word.word if word else "",
        is_correct=is_correct,
        new_stage=outcome.new_stage,
        next_review_at=outcome.next_review_at.isoformat(),
        is_difficult=progress.is_difficult,
    )

class RelearnRequest(BaseModel):
    """Запрос на создание сессии ре-обучения."""
    word_ids: list[int]


@router.post("/{session_id}/relearn", response_model=SessionOut, status_code=201)
async def create_relearn_session(
    session_id: int,
    req: RelearnRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Создаёт мини-сессию ре-обучения из проваленных слов (Сценарий 6, шаг 3).
    
    По ТЗ п. 5.5: карточка показывается ещё раз + повторный тест по проваленным словам.
    """
    # Проверяем исходную сессию
    original = await db.get(Session, session_id)
    if not original or original.user_id != user.id:
        raise HTTPException(404, "Session not found")

    # Фильтруем: только слова из исходной сессии (защита от подмены ID)
    valid_word_ids = [wid for wid in req.word_ids if wid in original.word_ids]
    if not valid_word_ids:
        raise HTTPException(400, "Нет слов для ре-обучения")

    # Создаём новую сессию типа "relearn"
    session = Session(
        user_id=user.id,
        type="relearn",
        word_ids=valid_word_ids,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return SessionOut(
        id=session.id,
        type=session.type,
        word_ids=session.word_ids,
        total_words=len(session.word_ids),
        expansion_info=None,
    )

@router.post("/{session_id}/review-questions")
async def generate_review_questions(
    session_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Генерирует вопросы для повторения: 1 случайный вопрос на каждое слово (Сценарий 7, шаг 2)."""
    session = await db.get(Session, session_id)
    if not session or session.user_id != user.id or session.type != "review":
        raise HTTPException(404, "Review session not found")

    # Генерируем 1 вопрос на слово (вместо 2 как в тесте сессии)
    questions = []
    for word_id in session.word_ids:
        # Загружаем слово
        word = await db.get(Word, word_id)
        if not word:
            continue

        # Случайный тип: распознавание или воспроизведение
        import random
        test_type = random.choice(["T1", "T2", "T4", "T6", "T10"])

        # Загружаем все слова уровня для дистракторов
        all_level_words_q = select(Word).where(
            Word.level_id == word.level_id,
            Word.status == "published",
        )
        all_level_words = list((await db.execute(all_level_words_q)).scalars().all())

        # Генерируем вопрос
        if test_type in ["T1", "T2", "T4"]:
            q = await test_generator._generate_recognition_question(db, word, all_level_words, test_type)
        else:
            q = await test_generator._generate_reproduction_question(db, word, all_level_words, test_type)

        if q:
            questions.append(q)

    # Перемешиваем вопросы
    random.shuffle(questions)

    return {
        "questions": [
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
        "total_questions": len(questions),
    }


# ============================================================
# ДИНАМИЧЕСКИЕ РОУТЫ (С {session_id} - ОБЯЗАТЕЛЬНО В КОНЦЕ)
# ============================================================

@router.get("/{session_id}", response_model=SessionOut)
async def get_session(
    session_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Получить детали сессии."""
    session = await db.get(Session, session_id)
    if not session or session.user_id != user.id:
        raise HTTPException(404, "Session not found")
        
    return SessionOut(
        id=session.id,
        type=session.type,
        word_ids=session.word_ids,
        total_words=len(session.word_ids),
        expansion_info=None,
    )

@router.get("/{session_id}/words", response_model=list[WordCardOut])
async def get_session_words_endpoint(
    session_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Получить карточки слов сессии (Сценарий 4)."""
    session = await db.get(Session, session_id)
    if not session or session.user_id != user.id:
        raise HTTPException(404, "Session not found")

    cards = await words_service.get_session_words(db, session.word_ids)
    return cards


@router.post("/{session_id}/words/{word_id}/known", status_code=200)
async def mark_known(
    session_id: int,
    word_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Пометить слово как известное (Сценарий 4, шаг 5)."""
    session = await db.get(Session, session_id)
    if not session or session.user_id != user.id:
        raise HTTPException(404, "Session not found")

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

    from app.services import spaced_repetition as sr
    outcome = sr.mark_known(utcnow())
    
    progress.stage = outcome.new_stage
    progress.next_review_at = outcome.next_review_at
    progress.known_source = "marked_known"
    progress.marked_known_at = utcnow()
    progress.is_difficult = False
    progress.updated_at = utcnow()

    await db.commit()
    return {"status": "marked_known", "stage": progress.stage}
