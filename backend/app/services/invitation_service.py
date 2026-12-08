"""Приглашения на регистрацию (ТЗ п. 2: регистрация только по приглашению администратора)."""
from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email import email_provider
from app.core.time import utcnow
from app.models.models import Invitation, User


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def create_invitation(db: AsyncSession, admin_id: int, email: str,
                            role: str = "student", ttl_days: int = 14) -> tuple[Invitation, str]:
    """Создаёт приглашение, возвращает (запись, plain-токен для ссылки)."""
    email = email.lower().strip()
    token = secrets.token_urlsafe(32)
    inv = Invitation(
        email=email,
        token_hash=_hash_token(token),
        expires_at=utcnow() + timedelta(days=ttl_days),
        created_by=admin_id,
    )
    db.add(inv)
    await db.commit()
    await db.refresh(inv)

    link = f"{settings.frontend_url}/register?invite={token}"
    await email_provider.send(
        to=email,
        subject="Приглашение в LinguaCards",
        html=f"<p>Вас пригласили в LinguaCards. Зарегистрируйтесь: <a href=\"{link}\">{link}</a></p>",
    )
    return inv, token


async def validate_invitation_token(db: AsyncSession, token: str) -> Invitation | None:
    """Возвращает активное (не использованное, не просроченное) приглашение или None."""
    if not token:
        return None
    inv = (await db.execute(
        select(Invitation).where(Invitation.token_hash == _hash_token(token))
    )).scalar_one_or_none()
    if inv is None or inv.used_at is not None:
        return None
    if inv.expires_at < utcnow():
        return None
    return inv


async def consume_invitation(db: AsyncSession, inv: Invitation) -> None:
    inv.used_at = utcnow()
    await db.flush()


async def list_invitations(db: AsyncSession) -> list[Invitation]:
    return list((await db.execute(
        select(Invitation).order_by(Invitation.created_at.desc()).limit(200)
    )).scalars().all())
