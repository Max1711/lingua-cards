from enum import Enum
from pydantic import BaseModel, ConfigDict


class WordAction(str, Enum):
    MARK_KNOWN = "mark_known"              # Сценарий 8, шаг 4: "Я знаю это слово"
    MARK_DIFFICULT = "mark_difficult"      # Сценарий 8: "Сложное слово"
    UNMARK_DIFFICULT = "unmark_difficult"
    RETURN_TO_LEARNING = "return_to_learning"  # Сценарий 8.5: вернуть из "знаю" в обучение
    HIDE = "hide"                          # Скрыть из сессий и словаря (можно вернуть)
    UNHIDE = "unhide"


class WordActionRequest(BaseModel):
    action: WordAction


class WordActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    word_id: int
    status: str          # new / learning / learned / known / difficult / hidden
    stage: int
    is_hidden: bool
    is_difficult: bool