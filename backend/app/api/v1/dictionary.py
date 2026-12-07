from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.models import User, UserWordProgress, Word
from app.schemas.dictionary import WordActionOut, WordActionRequest
from app.services import dictionary_service
from app.core.time import utcnow

router = APIRouter(prefix="/dictionary", tags=["dictionary"])


async def _get_or_create_progress(
    db: AsyncSession, user_id: int, word_id: int
) -> UserWordProgress:
    progress = await db.get(UserWordProgress, (user_id, word_id))
    if progress is None:
        # Если пользователь ещё не учил слово — создаём запись
        word = await db.get(Word, word_id)
        if word is None:
            raise HTTPException(404, "Word not found")
        progress = UserWordProgress(
            user_id=user_id,
            word_id=word_id,
            stage=1,
            next_review_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(progress)
        await db.flush()
    return progress


@router.post("/words/{word_id}/action", response_model=WordActionOut)
async def apply_word_action(
    word_id: int,
    req: WordActionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Применить действие к слову (Сценарий 8)."""
    progress = await _get_or_create_progress(db, user.id, word_id)
    progress = await dictionary_service.apply_action(progress, req.action)
    await db.commit()
    await db.refresh(progress)
    return WordActionOut(
        word_id=word_id,
        status=dictionary_service.get_status(progress),
        stage=progress.stage,
        is_hidden=progress.is_hidden,
        is_difficult=progress.is_difficult,
    )