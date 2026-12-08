"""Диагностика и починка хешей паролей пользователей.

Проблема: часть записей в таблице users может содержать хеши не-Argon2
формата (bcrypt, sha256, plaintext и т.п.) — например, после смены алгоритма
хеширования. При входе argon2 бросает InvalidHashError (HTTP 500).

Скрипт:
  1) Сканирует всех пользователей и классифицирует формат password_hash.
  2) С флагом --set-password <email>=<новый_пароль> ставит конкретному
     пользователю новый пароль (перехешированный в Argon2).
  3) С флагом --reset-invalid без аргументов — блокирует вход для записей
     с невалидными хешами (ставит случайный Argon2-хеш), чтобы система
     не падала; пользователю затем сбрасывают пароль через forgot-password.

Запуск (из папки backend):
    python -m scripts.repair_passwords
    python -m scripts.repair_passwords --set-password user@example.com=NewPass123
    python -m scripts.repair_passwords --reset-invalid
"""
import argparse
import asyncio
import secrets

from sqlalchemy import select

from app.core import security
from app.core.database import SessionLocal
from app.models.models import User


def classify_hash(password_hash: str | None) -> str:
    """Возвращает метку формата хеша."""
    if not password_hash:
        return "empty"
    if password_hash.startswith("$argon2"):
        return "argon2"
    if password_hash.startswith("$2"):
        return "bcrypt"
    if password_hash.startswith("pbkdf2_"):
        return "pbkdf2"
    if len(password_hash) in (32, 64) and all(c in "0123456789abcdef" for c in password_hash.lower()):
        return "raw-hash(sha/md5)"
    return "unknown/plaintext"


async def scan(db) -> list[User]:
    users = (await db.scalars(select(User).order_by(User.id))).all()
    print(f"Всего пользователей: {len(users)}")
    broken = []
    for u in users:
        fmt = classify_hash(u.password_hash)
        flag = "" if fmt == "argon2" else "  <-- ТРЕБУЕТ ПОЧИНКИ"
        print(f"  id={u.id:<4} {u.email:<40} format={fmt}{flag}")
        if fmt != "argon2":
            broken.append(u)
    print(f"\nЗаписей с не-Argon2 хешем: {len(broken)}")
    return broken


async def main() -> None:
    parser = argparse.ArgumentParser(description="Диагностика/починка хешей паролей")
    parser.add_argument("--set-password", metavar="EMAIL=PASSWORD",
                        help="Установить новый пароль (Argon2) конкретному пользователю")
    parser.add_argument("--reset-invalid", action="store_true",
                        help="Перезаписать все невалидные хеши случайным паролем "
                             "(пользователь восстановит доступ через 'забыли пароль')")
    args = parser.parse_args()

    async with SessionLocal() as db:
        if args.set_password:
            if "=" not in args.set_password:
                print("Формат: --set-password email@example.com=НовыйПароль")
                return
            email, new_password = args.set_password.split("=", 1)
            user = await db.scalar(select(User).where(User.email == email.lower()))
            if user is None:
                print(f"Пользователь '{email}' не найден")
                return
            user.password_hash = security.hash_password(new_password)
            user.is_verified = True  # заодно снимаем непроходимость из-за неверификации
            await db.commit()
            print(f"OK: пароль для {user.email} установлен, e-mail помечен подтверждённым")
            return

        broken = await scan(db)

        if args.reset_invalid:
            for u in broken:
                u.password_hash = security.hash_password(secrets.token_urlsafe(24))
            await db.commit()
            print(f"OK: {len(broken)} невалидных хешей перезаписаны случайными паролями.")
            print("Пользователи должны воспользоваться восстановлением пароля.")
        elif broken:
            print("\nДля починки конкретного аккаунта:")
            print("  python -m scripts.repair_passwords --set-password EMAIL=ПАРОЛЬ")
            print("Массовая перезапись невалидных хешей:")
            print("  python -m scripts.repair_passwords --reset-invalid")


if __name__ == "__main__":
    asyncio.run(main())
