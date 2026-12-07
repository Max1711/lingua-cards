from pydantic import BaseModel, ConfigDict


class ReviewQueueItemOut(BaseModel):
    """Элемент очереди повторений."""
    word_id: int
    word: str
    stage: int
    next_review_at: str
    is_overdue: bool


class ReviewQueueOut(BaseModel):
    """Очередь повторений для экрана."""
    total_due: int
    overdue_count: int
    words: list[ReviewQueueItemOut]


class ReviewAnswerRequest(BaseModel):
    """Ответ на вопрос повторения."""
    word_id: int
    test_type: str
    user_answer: str
    is_correct: bool


class ReviewAnswerResponse(BaseModel):
    """Результат обработки ответа."""
    word_id: int
    word: str
    is_correct: bool
    new_stage: int
    next_review_at: str
    is_difficult: bool