from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    password_confirm: str
    accept_terms: bool                     # обязательный чекбокс (Сценарий 1, шаг 2)
    email_notifications: bool = False      # опциональный чекбокс
    invite_token: str | None = None        # ТЗ п.2: регистрация только по приглашению


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class VerifyEmailRequest(BaseModel):
    token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    id: int
    email: EmailStr
    role: str
    is_verified: bool
    main_level_id: int | None
    expansion_policy: str
    settings: dict
    created_at: datetime

    model_config = {"from_attributes": True}