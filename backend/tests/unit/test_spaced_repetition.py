# backend/tests/unit/test_spaced_repetition.py
from datetime import datetime, timedelta, timezone
from backend.app.services import spaced_repetition as sr

NOW = datetime.now(timezone.utc)

def test_full_success_path_reaches_learned():
    """Полный путь успеха: 1→2→3→4→5→6→7→8→9."""
    stage, t = 1, NOW
    expected_intervals_min = [15, 120, 1440, 5760, 10080, 20160, 43200, 43200]
    for i, target in enumerate(range(2, 10)):
        out = sr.on_success(stage, t)
        assert out.new_stage == target
        assert out.next_review_at == t + timedelta(minutes=expected_intervals_min[i])
        stage, t = out.new_stage, out.next_review_at

def test_failure_never_drops_below_stage_2():
    for stage in (2, 3, 4):
        assert sr.on_failure(stage, NOW).new_stage == 2

def test_stage8_failure_goes_to_5_not_6():
    """Исключение из таблицы ТЗ: этап 8 → 5."""
    assert sr.on_failure(8, NOW).new_stage == 5

def test_stage9_failure_goes_to_5():
    """Страховка от «ложного знаю»."""
    assert sr.on_failure(9, NOW).new_stage == 5

def test_stage1_failure_triggers_relearn():
    out = sr.on_failure(1, NOW)
    assert out.relearn_needed is True and out.new_stage == 1

def test_mark_known_sets_stage9_and_30_days():
    out = sr.mark_known(NOW)
    assert out.new_stage == 9
    assert out.next_review_at == NOW + timedelta(days=30)

def test_learned_word_success_reschedules_month():
    out = sr.on_success(9, NOW)
    assert out.new_stage == 9
    assert out.next_review_at == NOW + timedelta(days=30)

def test_return_to_learning():
    out = sr.return_to_learning(NOW)
    assert out.new_stage == 2
    assert out.next_review_at == NOW + timedelta(minutes=15)