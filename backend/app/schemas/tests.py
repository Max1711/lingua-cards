from pydantic import BaseModel, ConfigDict


class TestQuestionOut(BaseModel):
    """Вопрос теста для фронтенда.

    correct_answer намеренно не раскрывается (ТЗ п. 2, п. 7):
    корректность проверяется на сервере.
    """
    question_id: str
    word_id: int
    test_type: str
    prompt: str
    stimulus_media: str | None = None
    options: list[str] | None = None
    input_mode: bool
    example_sentence: str | None = None


class CheckAnswerRequest(BaseModel):
    """Мгновенная серверная проверка одного ответа (для показа фидбека)."""
    session_id: int
    question_id: str
    user_answer: str


class CheckAnswerResponse(BaseModel):
    question_id: str
    is_correct: bool
    correct_answer: str
    is_typo: bool = False


class GenerateTestRequest(BaseModel):
    """Запрос на генерацию теста."""
    known_word_ids: list[int] = []


class GenerateTestResponse(BaseModel):
    """Ответ с тестом."""
    questions: list[TestQuestionOut]
    total_questions: int


class AnswerSubmission(BaseModel):
    """Ответ на один вопрос.

    Поле is_correct оставлено опциональным для обратной совместимости,
    но сервер НЕ доверяет клиенту: корректность определяется на сервере
    по user_answer (ТЗ п. 2, п. 7).
    """
    question_id: str
    word_id: int
    user_answer: str
    is_correct: bool | None = None
    idempotency_key: str | None = None  # защита от дублей (ТЗ п. 6.2)


class SubmitTestRequest(BaseModel):
    """Запрос на отправку результатов теста."""
    answers: list[AnswerSubmission]
    known_word_ids: list[int] = []
    idempotency_key: str | None = None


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


# ---------------------------------------------------------------------------
# Схемы для app/services/test_service.py (серверная проверка ответов, ТЗ п.7)
# ---------------------------------------------------------------------------

class QuestionOut(BaseModel):
    """Вопрос, отдаваемый клиенту. correct_answer намеренно не раскрывается."""
    id: str
    type: str
    word_id: int
    stimulus: str
    correct_answer: str | None = None
    options: list[str] | None = None
    example_id: int | None = None


class AnswerResult(BaseModel):
    """Результат серверной проверки одного ответа."""
    question_id: str
    is_correct: bool
    correct_answer: str
    is_typo: bool = False


class RelearnQuestionOut(BaseModel):
    """Карточка + новый вопрос для ре-обучения проваленного слова (ТЗ п. 5.4)."""
    word_id: int
    word_data: dict
    question: QuestionOut | None = None


class WordProgressOut(BaseModel):
    """Итог по одному слову в результатах теста."""
    word_id: int
    word: str
    stage: int
    is_correct: bool
    correct_count: int
    wrong_count: int
    needs_relearn: bool


class TestSessionOut(BaseModel):
    """Сгенерированный тест сессии."""
    session_id: int
    questions: list[QuestionOut]
    total_questions: int


class TestResultsOut(BaseModel):
    """Итоги теста сессии (ТЗ п. 5.4: результат, известные, ошибки)."""
    session_id: int
    total_questions: int
    correct_answers: int
    wrong_answers: int
    typos_accepted: int
    accuracy_percent: float
    words_progress: list[WordProgressOut]
    expansion_used: bool = False
    expansion_banner: str | None = None