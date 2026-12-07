"""Сессия повторения: берёт слова из очереди и создаёт тест-сессию."""
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Session, User
from app.services import review_queue as rq


async def create_review_session(
    db: AsyncSession, user: User, limit: int = 10, include_monthly: bool = True
) -> tuple[Session, rq.ReviewQueue]:
    """Создаёт сессию повторения (Сценарий 7 ТЗ)."""
    queue = await rq.get_due_words(db, user.id, limit=limit, include_monthly_review=include_monthly)

    if not queue.word_ids:
        # Нечего повторять — всё равно создаём пустую сессию,
        # чтобы фронтенд показал сообщение «Вы всё повторили!»
        session = Session(
            user_id=user.id,
            type="review",
            word_ids=[],
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)
        return session, queue

    session = Session(
        user_id=user.id,
        type="review",
        word_ids=queue.word_ids,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session, queue