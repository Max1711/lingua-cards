from pydantic import BaseModel, ConfigDict


class TestQuestionOut(BaseModel):
    """Вопрос теста для фронтенда."""
    question_id: str
    word_id: int
    test_type: str
    prompt: str
    stimulus_media: str | None = None
    options: list[str] | None = None
    correct_answer: str
    input_mode: bool
    example_sentence: str | None = None


class GenerateTestRequest(BaseModel):
    """Запрос на генерацию теста."""
    known_word_ids: list[int] = []


class GenerateTestResponse(BaseModel):
    """Ответ с тестом."""
    questions: list[TestQuestionOut]
    total_questions: int


class AnswerSubmission(BaseModel):
    """Ответ на один вопрос."""
    question_id: str
    word_id: int
    user_answer: str
    is_correct: bool


class SubmitTestRequest(BaseModel):
    """Запрос на отправку результатов теста."""
    answers: list[AnswerSubmission]
    known_word_ids: list[int] = []


class WordResult(BaseModel):
    """Результат по одному слову."""
    word_id: int
    word: str
    success: bool  # оба вопроса верны
    is_difficult: bool  # помечено как сложное после второй неудачи
    needs_relearning: bool  # требуется ре-обучение


class SubmitTestResponse(BaseModel):
    """Ответ после обработки результатов теста."""
    total_words: int
    successful_words: int
    failed_words: int
    word_results: list[WordResult]
    next_review_in_minutes: int  # когда будет следующее повторение (15 мин по ТЗ п. 6.1)