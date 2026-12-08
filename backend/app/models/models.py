# backend/app/models/models.py
from datetime import datetime
from sqlalchemy import (
    String, Integer, Boolean, DateTime, ForeignKey, Text, UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from sqlalchemy import func


class Level(Base):
    __tablename__ = "levels"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(4), unique=True)
    order: Mapped[int] = mapped_column(Integer, unique=True)

    # СВЯЗЬ: уровень -> список слов
    words: Mapped[list["Word"]] = relationship(back_populates="level")


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    slug: Mapped[str] = mapped_column(String(140), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)  # ТЗ п.11

    # СВЯЗЬ (ТЗ п.3.3): категория <-> слова, many-to-many через word_categories
    words: Mapped[list["Word"]] = relationship(
        secondary="word_categories", back_populates="categories"
    )


class WordCategory(Base):
    """Связь многие-ко-многим слово/значение — категория (ТЗ п. 3.3)."""
    __tablename__ = "word_categories"
    word_id: Mapped[int] = mapped_column(
        ForeignKey("words.id", ondelete="CASCADE"), primary_key=True
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True
    )


class Word(Base):
    __tablename__ = "words"
    id: Mapped[int] = mapped_column(primary_key=True)
    word: Mapped[str] = mapped_column(String(120), index=True)
    part_of_speech: Mapped[str] = mapped_column(String(32))
    pos_raw: Mapped[str | None] = mapped_column(String(64))
    level_id: Mapped[int] = mapped_column(ForeignKey("levels.id"))
    transcription: Mapped[str | None] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    image_url: Mapped[str | None] = mapped_column(String(500))
    audio_dict_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft/published/archived (ТЗ п.10)
    external_ref: Mapped[str | None] = mapped_column(String(120), index=True)  # стабильный ключ импорта (ТЗ п.3.4)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # СВЯЗИ: слово -> уровень, категории (m2m), примеры, медиа
    level: Mapped["Level"] = relationship(back_populates="words")
    category: Mapped["Category"] = relationship()  # основная категория (исторически, nullable)
    categories: Mapped[list["Category"]] = relationship(
        secondary="word_categories", back_populates="words"
    )
    examples: Mapped[list["WordExample"]] = relationship(
        back_populates="word", 
        cascade="all, delete-orphan",
        order_by="WordExample.sort_order",  # <-- сортировка примеров
    )
    media: Mapped[list["WordMedia"]] = relationship(back_populates="word", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("word", "part_of_speech", "level_id", name="uq_word_pos_level"),
        Index("ix_words_level_status", "level_id", "status"),
        Index("ix_words_category", "category_id"),
    )


class WordExample(Base):
    __tablename__ = "word_examples"
    id: Mapped[int] = mapped_column(primary_key=True)
    word_id: Mapped[int] = mapped_column(ForeignKey("words.id", ondelete="CASCADE"))
    sentence: Mapped[str] = mapped_column(Text)
    audio_url: Mapped[str | None] = mapped_column(String(500))
    video_clip_id: Mapped[int | None] = mapped_column(ForeignKey("word_media.id"))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    word: Mapped["Word"] = relationship(back_populates="examples")


class WordMedia(Base):
    __tablename__ = "word_media"
    id: Mapped[int] = mapped_column(primary_key=True)
    word_id: Mapped[int] = mapped_column(ForeignKey("words.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(String(16))
    source_url: Mapped[str] = mapped_column(String(500))
    start_sec: Mapped[float | None]
    end_sec: Mapped[float | None]
    subtitle_text: Mapped[str | None] = mapped_column(Text)

    # СВЯЗЬ: медиа -> слово
    word: Mapped["Word"] = relationship(back_populates="media")


class Invitation(Base):
    """Приглашение на регистрацию (ТЗ п. 2: регистрация только по приглашению)."""
    __tablename__ = "invitations"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    token_hash: Mapped[str] = mapped_column(String(255), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default="student")   # student/admin
    status: Mapped[str] = mapped_column(String(16), default="active")  # active/blocked (ТЗ п. 2/10)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    main_level_id: Mapped[int | None] = mapped_column(ForeignKey("levels.id"))
    expansion_policy: Mapped[str] = mapped_column(String(10), default="next")  # next/prev/mixed/stop
    settings: Mapped[dict] = mapped_column(JSONB, default=dict)
    # settings: {daily_new_limit, session_size, autoplay, show_translations,
    #            channels:{push,email}, quiet_hours:{from,to}}
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)  # soft delete 30 дней (п.18.2)
    last_reminder_at: Mapped[datetime | None] = mapped_column(DateTime)


class UserWordProgress(Base):
    __tablename__ = "user_word_progress"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    word_id: Mapped[int] = mapped_column(ForeignKey("words.id", ondelete="CASCADE"), primary_key=True)
    stage: Mapped[int] = mapped_column(Integer, default=1)         # 1..9
    next_review_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    is_difficult: Mapped[bool] = mapped_column(Boolean, default=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0)
    wrong_count: Mapped[int] = mapped_column(Integer, default=0)
    known_source: Mapped[str | None] = mapped_column(String(16))   # learned / marked_known
    marked_known_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)   # ТЗ п.11
    control_review_at: Mapped[datetime | None] = mapped_column(DateTime)  # контроль этапа 9 (ТЗ п.6.3)
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, onupdate=datetime.utcnow)
    __table_args__ = (
        UniqueConstraint("user_id", "word_id", name="uq_progress_user_word"),  # ТЗ п.11.1
        Index("ix_progress_user_review", "user_id", "next_review_at"),  # очередь повторений
    )
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime)



class Attempt(Base):
    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    word_id: Mapped[int] = mapped_column(ForeignKey("words.id", ondelete="CASCADE"))
    session_id: Mapped[int | None] = mapped_column(ForeignKey("sessions.id"))
    test_type: Mapped[str] = mapped_column(String(4))              # T1..T10
    is_correct: Mapped[bool] = mapped_column(Boolean)
    is_typo: Mapped[bool] = mapped_column(
        Boolean, 
        default=False, 
        server_default="false"  # <-- ДОБАВЛЕНО
    )  # <-- ДОБАВЛЕНО
    score: Mapped[int | None] = mapped_column(Integer)             # для произношения (фаза 2)
    answer_payload: Mapped[dict | None] = mapped_column(JSONB)     # минимальный ответ (ТЗ п.11)
    idempotency_key: Mapped[str | None] = mapped_column(String(64))  # защита от дублей (ТЗ п.6.2/11)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    __table_args__ = (
        Index("ix_attempts_user_type", "user_id", "test_type"),  # точность по типам тестов
        UniqueConstraint("idempotency_key", name="uq_attempt_idempotency"),
    )

class AlgorithmSettings(Base):
    """Настраиваемые параметры алгоритма SRS (ТЗ п. 6, 10, 11)."""
    __tablename__ = "algorithm_settings"
    id: Mapped[int] = mapped_column(primary_key=True, default=1, unique=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    stage_intervals_min: Mapped[dict] = mapped_column(JSONB, default=dict)      # {"2":15,...}
    failure_transitions: Mapped[dict] = mapped_column(JSONB, default=dict)       # {"3":2,...}
    monthly_sampling: Mapped[dict] = mapped_column(
        JSONB, default=lambda: {"percent": 10, "min": 5, "period_days": 30}
    )
    daily_limits: Mapped[dict] = mapped_column(
        JSONB, default=lambda: {"new_words": 10, "reviews": 50}
    )
    marked_known_days: Mapped[int] = mapped_column(Integer, default=30)          # «знаю» → контроль через N дней
    expansion_policy: Mapped[str] = mapped_column(String(10), default="next")    # next→prev
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=datetime.utcnow)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


DEFAULT_ALGORITHM_SETTINGS = {
    "stage_intervals_min": {str(k): v for k, v in {
        2: 15, 3: 120, 4: 1440, 5: 5760, 6: 10080, 7: 20160, 8: 43200, 9: 43200,
    }.items()},
    "failure_transitions": {"1": 1, "2": 2, "3": 2, "4": 2, "5": 3, "6": 4, "7": 5, "8": 5, "9": 5},
    "monthly_sampling": {"percent": 10, "min": 5, "period_days": 30},
    "daily_limits": {"new_words": 10, "reviews": 50},
    "marked_known_days": 30,
    "expansion_policy": "next",
}


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    endpoint: Mapped[str] = mapped_column(String(500), unique=True)
    p256dh: Mapped[str] = mapped_column(String(500))
    auth: Mapped[str] = mapped_column(String(200))
    user_agent: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

class Session(Base):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(10))                  # learn/review/test
    status: Mapped[str] = mapped_column(String(16), default="active")  # active/finished/abandoned (ТЗ п.5.1)
    level_code: Mapped[str | None] = mapped_column(String(4))      # уровень, выбранный пользователем
    selected_category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    requested_size: Mapped[int | None] = mapped_column(Integer)    # 5 или 10 (ТЗ п.5.1)
    word_ids: Mapped[list] = mapped_column(JSONB, default=list)    # слова сессии (legacy)
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    result: Mapped[dict | None] = mapped_column(JSONB)


class SessionItem(Base):
    """Элементы сессии — отдельная таблица (ТЗ п. 11.1)."""
    __tablename__ = "session_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    word_id: Mapped[int] = mapped_column(ForeignKey("words.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer, default=0)
    item_status: Mapped[str] = mapped_column(String(16), default="pending")  # pending/learned/quizzed/done
    was_marked_known: Mapped[bool] = mapped_column(Boolean, default=False)
    test_result: Mapped[str | None] = mapped_column(String(16))    # passed / failed / retry_failed
    from_expansion: Mapped[bool] = mapped_column(Boolean, default=False)  # добрано из др. уровня (ТЗ п.5.2)

    session: Mapped["Session"] = relationship(back_populates="items")

    __table_args__ = (UniqueConstraint("session_id", "word_id", name="uq_session_word"),)


Session.items = relationship(
    "SessionItem", back_populates="session", cascade="all, delete-orphan",
    order_by="SessionItem.position",
)