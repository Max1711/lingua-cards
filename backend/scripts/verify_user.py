"""Ручное подтверждение e-mail пользователя (для локальной разработки).

Запуск:
    python -m scripts.verify_user --email user@example.com
"""
import argparse
import asyncio

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.models import User


async def main(email: str) -> None:
    async with SessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            print(f"Пользователь с e-mail '{email}' не найден")
            return
        user.is_verified = True
        if user.status == "blocked":
            user.status = "active"
            print("Также снята блокировка (status=active)")
        await db.commit()
        print(f"OK: пользователь {user.email} (id={user.id}) подтверждён, вход разрешён")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Подтвердить e-mail пользователя вручную")
    parser.add_argument("--email", required=True, help="E-mail пользователя")
    args = parser.parse_args()
    asyncio.run(main(args.email))
