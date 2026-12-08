from app.services.pure_session_builder import compose_session, expansion_pool_orders


# ---------- expansion_pool_orders ----------

def test_next_policy():
    assert expansion_pool_orders(2, "next") == [3]


def test_next_at_max_level():
    # На B2 (order=4) следующего уровня нет
    assert expansion_pool_orders(4, "next") == []


def test_prev_policy():
    assert expansion_pool_orders(2, "prev") == [1]


def test_prev_at_min_level():
    # На A1 (order=1) предыдущего уровня нет
    assert expansion_pool_orders(1, "prev") == []


def test_mixed_policy():
    assert expansion_pool_orders(2, "mixed") == [3, 1]


def test_mixed_at_max_level():
    assert expansion_pool_orders(4, "mixed") == [3]


def test_stop_policy():
    assert expansion_pool_orders(2, "stop") == []


# ---------- compose_session ----------

def test_enough_main_words_no_expansion():
    comp = compose_session([1, 2, 3, 4, 5, 6], [[10, 11]], size=5)
    assert comp.word_ids == [1, 2, 3, 4, 5]
    assert comp.expansion_used is False
    assert comp.is_empty is False


def test_partial_main_fills_from_expansion():
    comp = compose_session([1, 2, 3], [[10, 11, 12]], size=5)
    assert comp.word_ids == [1, 2, 3, 10, 11]
    assert comp.expansion_used is True


def test_no_main_words_full_expansion():
    comp = compose_session([], [[10, 11, 12]], size=2)
    assert comp.word_ids == [10, 11]
    assert comp.expansion_used is True


def test_expansion_across_multiple_pools():
    comp = compose_session([], [[10], [20, 21]], size=3)
    assert comp.word_ids == [10, 20, 21]
    assert comp.expansion_used is True


def test_empty_everywhere():
    comp = compose_session([], [], size=5)
    assert comp.word_ids == []
    assert comp.is_empty is True


def test_not_enough_words_anywhere():
    comp = compose_session([1], [[2]], size=5)
    assert comp.word_ids == [1, 2]
    assert comp.expansion_used is True
    assert comp.is_empty is False