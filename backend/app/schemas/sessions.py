from pydantic import BaseModel, ConfigDict


# ============================================================
# ЭКРАНЫ ВЫБОРА СЕССИИ (Сценарий 3)
# ============================================================

class LevelOptionOut(BaseModel):
    """Уровень с количеством оставшихся новых слов."""
    id: int
    code: str
    name: str
    remaining_new_words: int


class CategoryGroupOut(BaseModel):
    """Группа категорий верхнего уровня (включает подкатегории)."""
    key: str
    name: str
    words_count: int
    category_ids: list[int]


class SessionOptionsOut(BaseModel):
    """Опции для экрана выбора сессии."""
    levels: list[LevelOptionOut]
    categories: list[CategoryGroupOut]
    default_level_id: int | None
    expansion_policy: str
    default_session_size: int


class CreateSessionRequest(BaseModel):
    """Запрос на создание сессии обучения."""
    level_id: int
    category_ids: list[int] | None = None   # <-- МНОЖЕСТВЕННОЕ ЧИСЛО
    size: int = 5


# ============================================================
# РЕЗУЛЬТАТ СОЗДАНИЯ СЕССИИ
# ============================================================

class ExpansionInfo(BaseModel):
    """Информация о пуле расширения (Сценарий 3, шаг 3)."""
    main_level_remaining: int
    expansion_level_id: int
    expansion_count: int


class SessionOut(BaseModel):
    """Результат создания сессии."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    type: str
    word_ids: list[int]
    total_words: int
    expansion_info: ExpansionInfo | None = None