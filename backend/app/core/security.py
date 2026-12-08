from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

from app.core.config import settings

_ph = PasswordHasher()

# Типы токенов: access, refresh, verify (подтверждение e-mail), reset (сброс пароля)


def hash_password(password: str) -> str:
    return _ph.hash(password)


def is_argon2_hash(password_hash: str | None) -> bool:
    """Проверяет, что строка выглядит как валидный хеш Argon2."""
    if not password_hash:
        return False
    return password_hash.startswith("$argon2")


def needs_rehash(password_hash: str) -> bool:
    """True, если хеш не является актуальным Argon2-хешем (например, старый bcrypt)."""
    return not is_argon2_hash(password_hash) or _ph.check_needs_rehash(password_hash)


def verify_password(password: str, password_hash: str) -> bool:
    """Сравнение пароля с хешем.

    Возвращает False вместо исключения при неверном/нестандартном формате хеша
    (например, bcrypt-хеши, оставшиеся после смены алгоритма), чтобы эндпоинт
    входа отвечал корректной ошибкой 401, а не падал с 500 (InvalidHashError).
    """
    if not is_argon2_hash(password_hash):
        # Невалидный или устаревший формат хеша — считаем пароль неверным.
        return False
    try:
        return _ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except (VerificationError, InvalidHashError):
        return False


def create_token(subject: str, token_type: str, ttl: timedelta, **extra) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": subject, "type": token_type, "iat": now, "exp": now + ttl, **extra}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str, expected_type: str) -> dict:
    """Бросает jwt.PyJWTError при невалидности, истечении или неверном типе."""
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("wrong token type")
    return payload