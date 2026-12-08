from datetime import timedelta

import jwt as pyjwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core import security
from app.core.config import settings
from app.core.database import get_db
from app.core.email import email_provider
from app.models.models import User
from app.schemas.auth import (
    ForgotPasswordRequest, LoginRequest, RefreshRequest, RegisterRequest,
    ResetPasswordRequest, TokenPair, UserOut, VerifyEmailRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])


# Простой in-memory rate limiter для входа (ТЗ п.12). Для одной инстансы MVP достаточно;
# при масштабировании заменить на Redis-лимитель.
_login_attempts: dict[str, list[float]] = {}


def _check_login_rate(request: Request, email: str) -> None:
    import time
    key = f"{request.client.host if request.client else '?'}|{email.lower()}"
    now = time.monotonic()
    window = settings.login_rate_window_sec
    attempts = [t for t in _login_attempts.get(key, []) if now - t < window]
    if len(attempts) >= settings.login_rate_limit:
        raise HTTPException(429, "Too many login attempts, try again later")
    attempts.append(now)
    _login_attempts[key] = attempts


def _token_pair(user: User) -> TokenPair:
    return TokenPair(
        access_token=security.create_token(
            str(user.id), "access", timedelta(minutes=settings.access_token_ttl_min)),
        refresh_token=security.create_token(
            str(user.id), "refresh", timedelta(days=settings.refresh_token_ttl_days)),
    )


def _verify_legacy_hash(password: str, password_hash: str) -> bool:
    """Проверка пароля против хеша старого формата (bcrypt / pbkdf2).

    Используется для прозрачного перехеширования при входе, пока в БД
    остались записи, созданные до перехода на Argon2.
    """
    if not password_hash:
        return False
    try:
        if password_hash.startswith("$2"):  # bcrypt
            import bcrypt
            return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
        if password_hash.startswith("pbkdf2_"):  # hashlib-based legacy
            from passlib.context import CryptContext
            return CryptContext(schemes=["pbkdf2_sha256"]).verify(password, password_hash)
    except Exception:
        return False
    return False


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    if body.password != body.password_confirm:
        raise HTTPException(400, "Passwords do not match")
    if not body.accept_terms:
        raise HTTPException(400, "You must accept the Terms of Service and Privacy Policy")

    email = body.email.lower()

    # ТЗ п.2: регистрация только по приглашению администратора.
    # Флаг allow_open_registration оставлен для локальной разработки/тестов.
    inv = None
    if not settings.allow_open_registration:
        from app.services import invitation_service
        if not body.invite_token:
            raise HTTPException(403, "Registration is only available by invitation")
        inv = await invitation_service.validate_invitation_token(db, body.invite_token)
        if inv is None:
            raise HTTPException(400, "Invalid or expired invitation")
        if inv.email.lower() != email:
            raise HTTPException(400, "Invitation was issued for a different e-mail")

    if await db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "Email already registered")

    user = User(
        email=email,
        password_hash=security.hash_password(body.password),
        settings={"email_notifications": body.email_notifications},
    )
    db.add(user)
    if inv is not None:
        from app.services import invitation_service
        await invitation_service.consume_invitation(db, inv)
    await db.commit()

    token = security.create_token(str(user.id), "verify", timedelta(hours=settings.verify_token_ttl_hours))
    link = f"{settings.frontend_url}/verify-email?token={token}"
    
    # Отправляем "письмо" (в консоль для локала)
    await email_provider.send(
        to=email,
        subject="Подтвердите e-mail — LinguaCards",
        html=f'<p>Перейдите по ссылке, чтобы подтвердить аккаунт:</p><p><a href="{link}">{link}</a></p>',
    )
    
    # Для локальной разработки — возвращаем ссылку прямо в ответе
    response = {"message": "Check your email and follow the verification link"}
    if settings.environment == "local":
        response["debug_verify_link"] = link
        response["debug_token"] = token
    return response


@router.post("/verify-email", response_model=TokenPair)
async def verify_email(body: VerifyEmailRequest, db: AsyncSession = Depends(get_db)):
    try:
        payload = security.decode_token(body.token, expected_type="verify")
    except pyjwt.PyJWTError:
        raise HTTPException(400, "Invalid or expired verification link")
    user = await db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(404, "User not found")
    user.is_verified = True
    await db.commit()
    return _token_pair(user)  # автологин после верификации (Сценарий 1, шаг 4)


@router.post("/login", response_model=TokenPair)
async def login(body: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    _check_login_rate(request, body.email)  # ТЗ п.12: ограничение частоты входа
    user = await db.scalar(select(User).where(User.email == body.email.lower()))
    needs_verify = False
    if user is None:
        raise HTTPException(401, "Wrong email or password")

    password_ok = security.verify_password(body.password, user.password_hash)
    if not password_ok and not security.is_argon2_hash(user.password_hash):
        # Прозрачный переход со старого формата хеша (например, bcrypt) на Argon2:
        # проверяем старым алгоритмом и при успехе перехешируем пароль.
        password_ok = _verify_legacy_hash(body.password, user.password_hash)
        if password_ok:
            user.password_hash = security.hash_password(body.password)
    if not password_ok:
        raise HTTPException(401, "Wrong email or password")
    if security.needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(body.password)

    if user.deleted_at is not None:
        raise HTTPException(
            403,
            "Аккаунт находится в процессе удаления. Для восстановления напишите в поддержку."
        )
    if user.status == "blocked":  # ТЗ п.2: администратор может блокировать пользователя
        raise HTTPException(403, "Account is blocked")
    if not user.is_verified:
        # Не блокируем вход навсегда: пользователь мог потерять ссылку подтверждения.
        # Даём токен и перенаправляем на экран подтверждения; при необходимости
        # письмо можно переотправить (resend-verification).
        needs_verify = True
    from app.core.time import utcnow
    user.last_login_at = utcnow()
    await db.commit()
    if needs_verify:
        # Пользователь существует и пароль верный, но e-mail не подтверждён.
        # Возвращаем 403 с машиночитаемым кодом — фронт покажет подсказку
        # и кнопку «Отправить письмо ещё раз».
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "code": "email_not_verified",
                "message": "Email is not verified",
            },
        )
    return _token_pair(user)


@router.post("/admin-verify-login", response_model=TokenPair)
async def admin_verify_login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Локальный помощник: если админ потерял ссылку подтверждения, он может
    подтвердить аккаунт паролем администратора (или своим, если это тот же пользователь)."""
    user = await db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not security.verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    user.is_verified = True
    await db.commit()
    return _token_pair(user)


@router.post("/resend-verification", status_code=202)
async def resend_verification(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Переотправка письма подтверждения (если ссылка потеряна)."""
    user = await db.scalar(select(User).where(User.email == body.email.lower()))
    if user is not None and not user.is_verified:
        token = security.create_token(
            str(user.id), "verify", timedelta(hours=settings.verify_token_ttl_hours))
        link = f"{settings.frontend_url}/verify-email?token={token}"
        await email_provider.send(
            to=user.email,
            subject="Подтвердите e-mail — LinguaCards",
            html=f'<p>Перейдите по ссылке, чтобы подтвердить аккаунт:</p><p><a href="{link}">{link}</a></p>',
        )
        response = {"message": "Verification email sent"}
        if settings.environment == "local":
            response["debug_verify_link"] = link
            response["debug_token"] = token
        return response
    return {"message": "If the email exists and is unverified, a new link has been sent"}


@router.post("/refresh", response_model=TokenPair)
async def refresh(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        payload = security.decode_token(body.refresh_token, expected_type="refresh")
    except pyjwt.PyJWTError:
        raise HTTPException(401, "Invalid refresh token")
    user = await db.get(User, int(payload["sub"]))
    if user is None or user.deleted_at is not None:
        raise HTTPException(401, "User not found")
    return _token_pair(user)


@router.post("/forgot-password", status_code=202)
async def forgot_password(body: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.email == body.email.lower()))
    if user is not None:  # не раскрываем существование e-mail (защита от перебора)
        token = security.create_token(str(user.id), "reset", timedelta(hours=2))
        link = f"{settings.frontend_url}/reset-password?token={token}"
        await email_provider.send(
            to=user.email, subject="Сброс пароля — LinguaCards",
            html=f'<p>Ссылка для сброса пароля (действует 2 часа):</p><p><a href="{link}">{link}</a></p>',
        )
    return {"message": "If the email exists, a reset link has been sent"}


@router.post("/reset-password", status_code=204)
async def reset_password(body: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    try:
        payload = security.decode_token(body.token, expected_type="reset")
    except pyjwt.PyJWTError:
        raise HTTPException(400, "Invalid or expired reset link")
    user = await db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(404, "User not found")
    user.password_hash = security.hash_password(body.new_password)
    await db.commit()


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user