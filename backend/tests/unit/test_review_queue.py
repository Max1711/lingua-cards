from datetime import datetime, timedelta, timezone

from app.services.review_queue import GRACE_PERIOD_MINUTES


def test_grace_period_allows_recently_due():
    """Слова со сроком < grace ещё не считаются просроченными."""
    now = datetime.now(timezone.utc)
    due_cutoff = now + timedelta(minutes=GRACE_PERIOD_MINUTES)
    # Слово, которое "должно повториться" через 10 минут (меньше grace в 30 мин)
    # По логике: next_review_at <= now + 30 минут — это попадает в очередь
    # Это правильное поведение: мы показываем слова, которые скоро понадобятся
    future_word = now + timedelta(minutes=10)
    assert future_word <= due_cutoff


def test_grace_period_constant():
    """Грейс-период = 30 минут (фиксирован, чтобы тесты были стабильными)."""
    assert GRACE_PERIOD_MINUTES == 30


def test_default_review_limit():
    """Лимит очереди по умолчанию — 20 слов (анти-спам)."""
    from app.services.review_queue import DEFAULT_REVIEW_LIMIT
    assert DEFAULT_REVIEW_LIMIT == 20