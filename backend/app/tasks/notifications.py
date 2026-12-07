"""Задачи отправки уведомлений (email, push)."""
from sqlalchemy import select, func

from app.core.database import SessionLocal
from app.core.email import email_provider
from app.models.models import User, UserWordProgress


async def send_reminder(ctx: dict, user_id: int, reminder_type: str = "hourly") -> dict:
    """Отправляет напоминание о повторении."""
    async with SessionLocal() as db:
        user = await db.get(User, user_id)
        if user is None:
            return {"skipped": "user not found"}

        due_count = (await db.execute(
            select(func.count(UserWordProgress.word_id))
            .where(
                UserWordProgress.user_id == user_id,
                UserWordProgress.next_review_at <= func.now(),
            )
        )).scalar_one()

        if due_count == 0:
            return {"skipped": "nothing due"}

        subject = f"У вас {due_count} слов к повторению — LinguaCards"
        html = f"""
        <p>Привет!</p>
        <p>У вас накопилось <strong>{due_count}</strong> слов к повторению.</p>
        <p>Зайдите в приложение, чтобы не забыть изученное:
        <a href="http://localhost:5173/dashboard">Открыть LinguaCards</a></p>
        <hr>
        <p style="color: gray; font-size: 12px;">
        Это автоматическое напоминание. Отключить можно в настройках аккаунта.
        </p>
        """
        await email_provider.send(user.email, subject, html)
        return {"sent_to": user.email, "due_count": due_count}


async def send_daily_summary(ctx: dict, user_id: int) -> dict:
    """Ежедневный дайджест: сколько слов выучено за неделю."""
    async with SessionLocal() as db:
        user = await db.get(User, user_id)
        if user is None:
            return {"skipped": "user not found"}

        # TODO: считать реальную статистику за неделю
        subject = "Ваш прогресс за неделю — LinguaCards"
        html = f"""
        <p>Привет, {user.email}!</p>
        <p>Вот ваш прогресс за последнюю неделю (заглушка MVP).</p>
        <p><a href="http://localhost:5173/stats">Посмотреть полную статистику</a></p>
        """
        await email_provider.send(user.email, subject, html)
        return {"sent_to": user.email}