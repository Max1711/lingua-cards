from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ExampleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sentence: str
    audio_url: str | None
    sort_order: int


class WordMediaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    type: str                      # audio / video
    source: str                    # youtube / file
    source_url: str
    start_sec: float | None
    end_sec: float | None
    subtitle_text: str | None


class WordCardOut(BaseModel):
    """Полная карточка слова для экрана изучения."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    word: str
    part_of_speech: str
    transcription: str | None = None
    description: str | None = None
    image_url: str | None = None
    audio_dict_url: str | None = None
    
    level_id: int
    level_code: str
    level_name: str
    
    category_id: int | None = None
    category_name: str | None = None
    
    examples: list[ExampleOut] = []
    media: list[WordMediaOut] = []


class WordListItem(BaseModel):
    """Краткая запись для словаря (Сценарий 8)."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    word: str
    part_of_speech: str
    level_code: str
    category_name: str
    # статусы — производные от прогресса пользователя
    status: str                    # new / learning / learned / known / difficult
    stage: int | None              # 1..9
    is_difficult: bool


class DictionaryOut(BaseModel):
    items: list[WordListItem]
    total: int
    page: int
    page_size: int