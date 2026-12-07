from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.time import utcnow
from app.models.models import Attempt, User, UserWordProgress, Session

router = APIRouter(prefix="/account", tags=["account"])


@router.get("/export")
async def export_account(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Экспорт всех данных пользователя в JSON (п. 18.2 ТЗ, GDPR)."""
    progress = (await db.execute(
        select(UserWordProgress).where(UserWordProgress.user_id == user.id)
    )).scalars().all()
    
    attempts = (await db.execute(
        select(Attempt).where(Attempt.user_id == user.id)
    )).scalars().all()
    
    sessions = (await db.execute(
        select(Session).where(Session.user_id == user.id)
    )).scalars().all()
    
    export_data = {
        "user": {
            "email": user.email,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "role": user.role,
            "expansion_policy": user.expansion_policy,
            "settings": user.settings,
        },
        "progress": [
            {
                "word_id": p.word_id,
                "stage": p.stage,
                "correct_count": p.correct_count,
                "wrong_count": p.wrong_count,
                "is_difficult": p.is_difficult,
                "is_hidden": p.is_hidden,
                "known_source": p.known_source,
                "started_at": p.started_at.isoformat() if p.started_at else None,
                "next_review_at": p.next_review_at.isoformat() if p.next_review_at else None,
            }
            for p in progress
        ],
        "attempts": [
            {
                "word_id": a.word_id,
                "test_type": a.test_type,
                "is_correct": a.is_correct,
                "is_typo": a.is_typo,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in attempts
        ],
        "sessions": [
            {
                "id": s.id,
                "type": s.type,
                "level_code": s.level_code,
                "word_ids": s.word_ids,
                "started_at": s.started_at.isoformat() if s.started_at else None,
                "finished_at": s.finished_at.isoformat() if s.finished_at else None,
            }
            for s in sessions
        ],
        "exported_at": utcnow().isoformat(),
    }
    
    return JSONResponse(
        content=export_data,
        headers={"Content-Disposition": f"attachment; filename=linguacards_export_{user.id}.json"},
    )

class DeleteAccountRequest(BaseModel):
    confirm: bool


@router.post("/delete", status_code=202)
async def delete_account(
    body: DeleteAccountRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Soft delete аккаунта. Данные сохраняются 30 дней для возможного восстановления.
    После 30 дней cron-задача удалит всё полностью (п. 18.2 ТЗ)."""
    if not body.confirm:
        return {"status": "cancelled"}
    
    user.deleted_at = utcnow()
    # Анулируем все сессии: сбросим refresh токены через пометку
    user.settings = {**(user.settings or {}), "deletion_requested": True}
    await db.commit()
    return {
        "status": "scheduled",
        "hard_delete_after_days": 30,
        "message": "Аккаунт будет полностью удалён через 30 дней. Для отмены напишите в поддержку.",
    }