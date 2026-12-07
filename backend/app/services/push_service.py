"""Отправка Web Push уведомлений."""
import json
import logging

from pywebpush import WebPusher, WebPushException
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.models import PushSubscription

logger = logging.getLogger("lingua.push")


def get_vapid_claims() -> dict:
    return {"sub": settings.vapid_subject}


async def save_subscription(
    db: AsyncSession, user_id: int, subscription: dict, user_agent: str | None = None
) -> PushSubscription:
    """Сохраняет подписку Web Push."""
    endpoint = subscription["endpoint"]
    keys = subscription.get("keys", {})

    # Удаляем старые подписки с тем же endpoint (перезаписываем)
    await db.execute(
        delete(PushSubscription).where(PushSubscription.endpoint == endpoint)
    )

    sub = PushSubscription(
        user_id=user_id,
        endpoint=endpoint,
        p256dh=keys.get("p256dh", ""),
        auth=keys.get("auth", ""),
        user_agent=user_agent,
    )
    db.add(sub)
    await db.commit()
    await db.refresh(sub)
    return sub


async def send_push_to_user(
    db: AsyncSession, user_id: int, title: str, body: str, url: str = "/"
) -> dict:
    """Отправляет push всем подпискам пользователя."""
    subs = (await db.execute(
        select(PushSubscription).where(PushSubscription.user_id == user_id)
    )).scalars().all()

    payload = json.dumps({
        "title": title,
        "body": body,
        "url": url,
        "icon": "/icon-192.png",
    })

    sent, failed = 0, 0
    for sub in subs:
        sub_info = {
            "endpoint": sub.endpoint,
            "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
        }
        try:
            WebPusher(sub_info).send(
                payload,
                vapid_private_key=settings.vapid_private_key,
                vapid_claims=get_vapid_claims(),
                ttl=86400,
            )
            sent += 1
        except WebPushException as e:
            logger.warning("Push failed for %s: %s", sub.endpoint, e)
            # Если подписка невалидна (404/410) — удаляем
            if "410" in str(e) or "404" in str(e):
                await db.delete(sub)
                await db.commit()
            failed += 1

    return {"sent": sent, "failed": failed, "total": len(subs)}