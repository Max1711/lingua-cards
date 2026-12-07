from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.models import User
from app.services import push_service

router = APIRouter(prefix="/push", tags=["push"])


class SubscriptionIn(BaseModel):
    endpoint: str
    keys: dict  # {"p256dh": "...", "auth": "..."}
    user_agent: str | None = None


class VapidPublicKeyOut(BaseModel):
    public_key: str


@router.get("/vapid-public-key", response_model=VapidPublicKeyOut)
async def get_vapid_public_key():
    """Фронтенд запрашивает публичный VAPID-ключ для подписки."""
    return VapidPublicKeyOut(public_key=settings.vapid_public_key)


@router.post("/subscribe", status_code=201)
async def subscribe(
    sub: SubscriptionIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Сохранить подписку Web Push."""
    saved = await push_service.save_subscription(db, user.id, sub.model_dump(), sub.user_agent)
    return {"id": saved.id, "endpoint": saved.endpoint}


@router.post("/test", status_code=200)
async def test_push(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Отправить тестовый push самому себе."""
    result = await push_service.send_push_to_user(
        db, user.id,
        title="LinguaCards",
        body="Тестовое уведомление работает!",
        url="/dashboard",
    )
    return result