from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.models import Level, User
from app.schemas.auth import UserOut
from app.schemas.users import UserUpdateRequest

from pydantic import BaseModel

router = APIRouter(prefix="/users", tags=["users"])


class FullSettingsIn(BaseModel):
    # Обучение
    main_level_code: str | None = None
    expansion_policy: str | None = None
    session_size: int | None = None
    daily_new_limit: int | None = None       # лимит новых слов в день
    autoplay_audio: bool | None = None
    show_translations: bool | None = None
    
    # Уведомления
    email_notifications: bool | None = None
    push_notifications: bool | None = None
    quiet_hours_from: str | None = None
    quiet_hours_to: str | None = None
    timezone: str | None = None


@router.patch("/me/settings", response_model=UserOut)
async def update_settings(
    body: FullSettingsIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Единый эндпоинт обновления всех настроек (Сценарий 11)."""
    if body.main_level_code is not None:
        level = await db.scalar(select(Level).where(Level.code == body.main_level_code))
        if level is None:
            raise HTTPException(400, f"Unknown level code: {body.main_level_code}")
        user.main_level_id = level.id
    if body.expansion_policy is not None:
        user.expansion_policy = body.expansion_policy
    
    # Все остальные настройки — в JSONB settings
    current = user.settings or {}
    updates = body.model_dump(exclude_unset=True, exclude={"main_level_code", "expansion_policy"})
    
    # Вложенные: уведомления
    notif_keys = {"email_notifications", "push_notifications", "quiet_hours_from", "quiet_hours_to", "timezone"}
    notif_updates = {k: updates.pop(k) for k in list(updates.keys()) if k in notif_keys}
    if notif_updates:
        current_notif = current.get("notifications", {})
        current_notif.update(notif_updates)
        current["notifications"] = current_notif
    
    # Обучение
    learn_keys = {"session_size", "daily_new_limit", "autoplay_audio", "show_translations"}
    learn_updates = {k: updates.pop(k) for k in list(updates.keys()) if k in learn_keys}
    if learn_updates:
        current.update(learn_updates)
    
    user.settings = current
    await db.commit()
    await db.refresh(user)
    return user