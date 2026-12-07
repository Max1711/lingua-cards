from datetime import date
from pydantic import BaseModel, ConfigDict


class AccuracyByType(BaseModel):
    test_type: str           # T1..T10
    total: int
    correct: int
    accuracy_percent: float


class DifficultWordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    word_id: int
    word: str
    wrong_count: int
    correct_count: int
    stage: int


class ActivityDay(BaseModel):
    date: date
    attempts: int

class LevelProgressOut(BaseModel):
    level_code: str
    total_words: int
    started_count: int
    learned_count: int
    started_percent: float
    learned_percent: float

class StatsOut(BaseModel):
    # Базовая статистика
    total_words_in_progress: int
    learned_count: int       # stage = 9
    difficult_count: int
    new_count: int           # слова уровня, которых нет в прогрессе
    
    # Стрик
    current_streak: int      # дни подряд с активностью
    longest_streak: int      # максимум за всё время
    total_active_days: int
    
    # Точность
    overall_accuracy_percent: float
    accuracy_by_type: list[AccuracyByType]
    
    # Топ сложных
    top_difficult: list[DifficultWordOut]
    
    # Активность за последние 30 дней (для календаря)
    activity_last_30_days: list[ActivityDay]

    level_progress: LevelProgressOut | None = None

