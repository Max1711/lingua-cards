from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


class _EmptyToNoneMixin:
    """Миксин: превращает 0 и пустые строки в None для FK и опциональных строк."""

    @field_validator(
        "video_clip_id", "category_id", "level_id", "main_level_id",
        mode="before",
        check_fields=False,   # <-- ДОБАВЛЕНО: разрешает отсутствие поля в наследнике
    )
    @classmethod
    def zero_to_none(cls, v):
        if v in (0, "0", ""):
            return None
        return v

    @field_validator(
        "translation", "audio_url", "image_url", "audio_dict_url",
        "transcription", "pos_raw",
        mode="before",
        check_fields=False,   # <-- ДОБАВЛЕНО
    )
    @classmethod
    def empty_str_to_none(cls, v):
        if v == "":
            return None
        return v


class WordCreate(_EmptyToNoneMixin, BaseModel):
    word: str = Field(min_length=1, max_length=120)
    part_of_speech: str
    pos_raw: str | None = None
    level_id: int                       # обязательный, но 0 -> None отловится валидатором
    transcription: str | None = None
    description: str
    category_id: int                    # обязательный
    image_url: str | None = None
    audio_dict_url: str | None = None
    status: str = "draft"


class WordUpdate(_EmptyToNoneMixin, BaseModel):
    word: str | None = None
    part_of_speech: str | None = None
    pos_raw: str | None = None
    level_id: int | None = None
    transcription: str | None = None
    description: str | None = None
    category_id: int | None = None
    image_url: str | None = None
    audio_dict_url: str | None = None
    status: str | None = None


class ExampleCreate(_EmptyToNoneMixin, BaseModel):
    sentence: str = Field(min_length=1)
    audio_url: str | None = None
    video_clip_id: int | None = None
    sort_order: int = 0


class ExampleUpdate(_EmptyToNoneMixin, BaseModel):
    sentence: str | None = None
    audio_url: str | None = None
    video_clip_id: int | None = None
    sort_order: int | None = None


class WordAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    word: str
    part_of_speech: str
    pos_raw: str | None
    level_id: int
    transcription: str | None
    description: str
    category_id: int
    image_url: str | None
    audio_dict_url: str | None
    status: str
    created_at: datetime | None


class ExampleAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    word_id: int
    sentence: str
    audio_url: str | None
    video_clip_id: int | None
    sort_order: int


class PaginatedWords(BaseModel):
    items: list[WordAdminOut]
    total: int
    page: int
    page_size: int