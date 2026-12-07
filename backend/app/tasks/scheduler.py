"""Фоновый планировщик напоминаний (ARQ + Redis).

Задачи:
- hourly_reminders: каждый час ищет пользователей с просроченными повторениями
  и ставит задачу send_reminder для каждого.
- daily_summary: раз в сутки (например, в 10:00) отправляет дайджест прогресса.

Запуск: python -m app.tasks.worker
"""
from datetime import datetime, timedelta

from arq import cron
from sqlalchemy import select, func

from app.core.database import SessionLocal
from app.models.models import User, UserWordProgress
from app.tasks.notifications import send_reminder, send_daily_summary

from app.core.time import utcnow 


async def hourly_reminders(ctx: dict) -> dict:
    """Каждый час: ищем пользователей с просроченными повторениями.
    
    Анти-спам: не отправляем чаще 1 раза в сутки (last_reminder_at).
    """
    now = datetime.utcnow()
    due_cutoff = now + timedelta(hours=1)  # смотрим на ближайшие 1 час
    last_sent_cutoff = now - timedelta(hours=24)

    async with SessionLocal() as db:
        # Пользователи с просроченными повторениями,
        # которым мы не слали напоминание последние 24 часа
        q = (
            select(User)
            .join(UserWordProgress, UserWordProgress.user_id == User.id)
            .where(
                UserWordProgress.next_review_at <= due_cutoff,
                User.is_verified == True,
            )
            .group_by(User.id)
            .having(func.count(UserWordProgress.word_id) >= 3)  # минимум 3 слова
        )

        users = (await db.execute(q)).scalars().all()
        sent = 0
        for user in users:
            if user.last_reminder_at and user.last_reminder_at > last_sent_cutoff:
                continue
            settings = user.settings or {}
            notif = settings.get("notifications", {})
            if not notif.get("email_enabled", True):
                continue
            # Ставим задачу на отправку (ARQ обработает асинхронно)
            redis = ctx["redis"]
            await redis.enqueue_job("send_reminder", user.id, "hourly")
            user.last_reminder_at = now
            sent += 1
        await db.commit()
        return {"checked": len(users), "sent": sent}


async def daily_summary(ctx: dict) -> dict:
    """Ежедневный дайджест прогресса (в 10:00 UTC)."""
    async with SessionLocal() as db:
        users = (await db.execute(
            select(User).where(User.is_verified == True)
        )).scalars().all()
        sent = 0
        for user in users:
            settings = user.settings or {}
            notif = settings.get("notifications", {})
            if not notif.get("email_enabled", True):
                continue
            redis = ctx["redis"]
            await redis.enqueue_job("send_daily_summary", user.id)
            sent += 1
        return {"checked": len(users), "sent": sent}


async def purge_deleted_accounts(ctx: dict) -> dict:
    """Ежедневно удаляет аккаунты, помеченные на удаление > 30 дней назад."""
    cutoff = datetime.utcnow() - timedelta(days=30)
    async with SessionLocal() as db:
        from app.models.models import User
        users = (await db.execute(
            select(User).where(
                User.deleted_at.isnot(None),
                User.deleted_at <= cutoff,
            )
        )).scalars().all()
        for user in users:
            # Каскадное удаление благодаря ondelete=CASCADE в FK
            await db.delete(user)
        await db.commit()
        return {"purged": len(users)}


cron_jobs = [
    cron(hourly_reminders, hour={0, 6, 12, 18}, minute=0),
    cron(daily_summary, hour=10, minute=0),
    cron(purge_deleted_accounts, hour=3, minute=0),  # <-- НОВОЕ: ежедневно в 3:00 UTC
]
