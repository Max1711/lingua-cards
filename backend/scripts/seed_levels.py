"""Создание справочника уровней. Запуск: python -m scripts.seed_levels"""
import asyncio

from app.core.database import SessionLocal
from app.models.models import Level

LEVELS = [("A1", 1), ("A2", 2), ("B1", 3), ("B2", 4)]


async def main() -> None:
    async with SessionLocal() as db:
        for code, order in LEVELS:
            exists = await db.scalar(Level.__table__.select().where(Level.code == code))
            if not exists:
                db.add(Level(code=code, order=order))
        await db.commit()
        print("Levels seeded:", [c for c, _ in LEVELS])


if __name__ == "__main__":
    asyncio.run(main())