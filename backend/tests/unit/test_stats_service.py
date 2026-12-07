from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from app.services.stats_service import _calculate_streaks


def _mock_attempt(day_offset: int, is_correct: bool = True):
    """Создаёт мок-attempt с created_at = today - day_offset дней."""
    a = MagicMock()
    # Используем naive datetime (без tzinfo) для соответствия БД
    from datetime import date
    target_date = date.today() - timedelta(days=day_offset)
    a.created_at = datetime.combine(target_date, datetime.min.time())
    a.is_correct = is_correct
    return a


def test_no_attempts_all_zeros():
    current, longest, active = _calculate_streaks([])
    assert current == 0 and longest == 0 and active == 0


def test_streak_today_only():
    attempts = [_mock_attempt(0), _mock_attempt(0), _mock_attempt(0)]
    current, longest, active = _calculate_streaks(attempts)
    assert current == 1
    assert active == 1


def test_streak_3_days_consecutive():
    attempts = [_mock_attempt(0), _mock_attempt(1), _mock_attempt(2)]
    current, longest, active = _calculate_streaks(attempts)
    assert current == 3
    assert longest == 3
    assert active == 3


def test_streak_broken_gap():
    # Сегодня, вчера, позавчера, потом пропуск 2 дня, потом 5, 6 дней назад
    attempts = [_mock_attempt(0), _mock_attempt(1), _mock_attempt(2),
                _mock_attempt(5), _mock_attempt(6)]
    current, longest, active = _calculate_streaks(attempts)
    assert current == 3  # последние 3 дня
    assert longest == 3  # максимум — те же 3 дня
    assert active == 5


def test_longest_exceeds_current():
    # Сегодня только 1 попытка, но 5-7 дней назад был стрик из 3
    attempts = [_mock_attempt(0),
                _mock_attempt(5), _mock_attempt(6), _mock_attempt(7)]
    current, longest, active = _calculate_streaks(attempts)
    assert current == 1
    assert longest == 3
    assert active == 4


def test_not_today_yesterday_streak():
    # Сегодня попыток нет — текущий стрик 0, но есть стрик "вчера-позавчера"
    attempts = [_mock_attempt(1), _mock_attempt(2)]
    current, longest, active = _calculate_streaks(attempts)
    # По нашей логике: если сегодня не занимался, текущий стрик = 0
    # Но longest всё равно считает исторические стрики
    assert current == 0
    assert longest == 2
    assert active == 2