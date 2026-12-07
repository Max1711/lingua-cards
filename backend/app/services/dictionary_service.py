"""Действия пользователя над словами в словаре (Сценарий 8 ТЗ)."""
from app.core.time import utcnow
from app.services import spaced_repetition
from app.models.models import UserWordProgress


async def apply_action(progress: UserWordProgress, action: str) -> UserWordProgress:
    """Применяет действие к прогрессу слова. Возвращает обновлённый прогресс."""
    now = utcnow()

    if action == "mark_known":
        outcome = spaced_repetition.mark_known(now)
        progress.stage = outcome.new_stage
        progress.next_review_at = outcome.next_review_at
        progress.known_source = "marked_known"
        progress.marked_known_at = now
        progress.is_difficult = False

    elif action == "mark_difficult":
        progress.is_difficult = True

    elif action == "unmark_difficult":
        progress.is_difficult = False

    elif action == "return_to_learning":
        # Сценарий 8.5: возврат из "знаю" в обучение
        if progress.stage == 9:
            outcome = spaced_repetition.return_to_learning(now)
            progress.stage = outcome.new_stage
            progress.next_review_at = outcome.next_review_at
            progress.known_source = None
            progress.marked_known_at = None

    elif action == "hide":
        progress.is_hidden = True
        progress.hidden_at = now

    elif action == "unhide":
        progress.is_hidden = False
        progress.hidden_at = None

    progress.updated_at = now
    return progress


def get_status(progress: UserWordProgress | None) -> str:
    """Производный статус слова — тот же, что в words_service._derive_status, + hidden."""
    if progress is None:
        return "new"
    if progress.is_hidden:
        return "hidden"
    if progress.stage == 9:
        return "known" if progress.known_source == "marked_known" else "learned"
    if progress.is_difficult:
        return "difficult"
    return "learning"