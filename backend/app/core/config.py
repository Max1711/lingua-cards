from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "LinguaCards"
    environment: str = "local"                      # local / staging / prod
    api_prefix: str = "/api/v1"
    frontend_url: str = "http://localhost:5173"

    database_url: str = "postgresql+asyncpg://lingua:lingua@localhost:5432/lingua_cards"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_ttl_min: int = 60
    refresh_token_ttl_days: int = 30
    verify_token_ttl_hours: int = 24

    email_provider: str = "console"                 # console / resend
    resend_api_key: str = ""
    email_from: str = "no-reply@linguacards.local"

    media_root: str = "data/media"

    # ТЗ п.2: регистрация только по приглашению (открытая — лишь для dev/тестов)
    allow_open_registration: bool = True

    # ТЗ п.12: ограничение частоты входа (in-memory rate limiter)
    login_rate_limit: int = 10          # максимум попыток ...
    login_rate_window_sec: int = 60     # ... за окно в секундах на IP+email

    vapid_private_key: str = "x-fDptjPf--sqzn3DH6K34ObHCAzfCaLFJ_dO4touYc"
    vapid_public_key: str = "BKk4EbHz8MG5pNt2FDzirPpbjJbtRBowFn45DJX-32nwG7h4ehNgxP6R31voeGEr5qwJzSHlHcLqDBMDCtOII6A"
    vapid_subject: str = "mailto:admin@linguacards.local"


settings = Settings()