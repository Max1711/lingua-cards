"""Назначение роли администратора.

Запуск:
    python -m scripts.make_admin --email user@example.com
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
        user.role = "admin"
        await db.commit()
        print(f"OK: роль 'admin' назначена пользователю {user.email} (id={user.id})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Назначить роль admin пользователю")
    parser.add_argument("--email", required=True, help="E-mail пользователя")
    args = parser.parse_args()
    asyncio.run(main(args.email))