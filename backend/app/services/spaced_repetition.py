# backend/app/domain/spaced_repetition.py
from dataclasses import dataclass
from datetime import datetime, timedelta

MAX_STAGE = 9
MIN_STAGE_AFTER_FAIL = 2
KNOWN_STAGE = 9
KNOWN_REVIEW_DAYS = 30          # «знаю» → повторение через 30 дней (ТЗ п. 6.1)
LEARNED_REVIEW_DAYS = 30        # этап 9: случайное повторение ~раз в месяц

# Интервал до следующего повторения после УСПЕШНОГО перехода на этап (в минутах).
# Ключа 1 нет намеренно: этап 1 обрабатывается внутри сессии, интервала не имеет.
STAGE_INTERVALS_MIN: dict[int, int] = {
    2: 15,
    3: 2 * 60,
    4: 24 * 60,
    5: 4 * 24 * 60,
    6: 7 * 24 * 60,
    7: 14 * 24 * 60,
    8: 30 * 24 * 60,
    9: LEARNED_REVIEW_DAYS * 24 * 60,
}

INTERVALS = {
    1: timedelta(0),           # сразу после изучения
    2: timedelta(minutes=15),
    3: timedelta(hours=2),
    4: timedelta(hours=24),
    5: timedelta(days=4),
    6: timedelta(weeks=1),
    7: timedelta(weeks=2),
    8: timedelta(days=30),
    9: timedelta(days=30),     # случайное повторение раз в месяц
}

# Переходы при ОШИБКЕ — точно по таблице ТЗ п. 6.1
FAIL_TRANSITIONS: dict[int, int] = {
    1: 1,   # ре-обучение внутри сессии
    2: 2,   # остаться на этапе 2
    3: 2,
    4: 2,
    5: 3,
    6: 4,
    7: 5,
    8: 5,   # исключение из правила «минус 2» — явно по таблице ТЗ
    9: 5,   # страховка от «ложного знаю»
}


def _intervals(settings: dict | None) -> dict[int, int]:
    """Интервалы этапов из настроек администратора (ТЗ п.6), иначе дефолты."""
    if settings and settings.get("stage_intervals_min"):
        return {int(k): int(v) for k, v in settings["stage_intervals_min"].items()}
    return STAGE_INTERVALS_MIN


def _fail_transitions(settings: dict | None) -> dict[int, int]:
    if settings and settings.get("failure_transitions"):
        return {int(k): int(v) for k, v in settings["failure_transitions"].items()}
    return FAIL_TRANSITIONS


@dataclass(frozen=True)
class ReviewOutcome:
    new_stage: int
    next_review_at: datetime
    relearn_needed: bool = False   # True только при ошибке на этапе 1


def on_success(stage: int, now: datetime, settings: dict | None = None) -> ReviewOutcome:
    """Успешное повторение → этап вверх, интервал от нового этапа."""
    if stage == 1:
        new_stage = 2                       # успех в тесте сессии → +15 минут
    elif stage == MAX_STAGE:
        new_stage = MAX_STAGE               # выученное остаётся выученным
    else:
        new_stage = stage + 1
    return ReviewOutcome(
        new_stage=new_stage,
        next_review_at=now + timedelta(minutes=_intervals(settings)[new_stage]),
    )


def on_failure(stage: int, now: datetime, settings: dict | None = None) -> ReviewOutcome:
    """Ошибка → откат по таблице, повтор через интервал целевого этапа."""
    new_stage = _fail_transitions(settings)[stage]
    if stage == 1:
        # Этап 1: ре-обучение происходит НЕМЕДЛЕННО внутри сессии (ТЗ п. 6.1),
        # поэтому временного интервала нет — next_review_at = сейчас.
        return ReviewOutcome(new_stage=1, next_review_at=now, relearn_needed=True)
    return ReviewOutcome(
        new_stage=new_stage,
        next_review_at=now + timedelta(minutes=_intervals(settings)[new_stage]),
    )


def mark_known(now: datetime, settings: dict | None = None) -> ReviewOutcome:
    """«Я знаю это слово» → этап 9, повторение через ~30 дней (настраиваемо)."""
    days = KNOWN_REVIEW_DAYS
    if settings:
        days = int(settings.get("marked_known_days", KNOWN_REVIEW_DAYS))
    return ReviewOutcome(
        new_stage=KNOWN_STAGE,
        next_review_at=now + timedelta(days=days),
    )


def return_to_learning(now: datetime) -> ReviewOutcome:
    """«Вернуть в обучение» из словаря → этап 2, +15 минут (Сценарий 8.5)."""
    return ReviewOutcome(
        new_stage=2,
        next_review_at=now + timedelta(minutes=STAGE_INTERVALS_MIN[2]),
    )

def interval_from_now(stage: int, now: datetime) -> datetime:
    """Возвращает next_review_at для заданного этапа."""
    return now + INTERVALS.get(stage, timedelta(minutes=15))