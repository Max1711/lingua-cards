import pytest
from app.services.test_service import _check_user_answer, _levenshtein_distance


def test_check_answer_t1_exact():
    is_correct, is_typo = _check_user_answer("T1", "A round fruit", "apple", "A round fruit")
    assert is_correct is True
    assert is_typo is False


def test_check_answer_t2_exact():
    is_correct, is_typo = _check_user_answer("T2", "apple", "apple", "A round fruit")
    assert is_correct is True


def test_check_answer_t2_typo():
    is_correct, is_typo = _check_user_answer("T2", "aple", "apple", "A round fruit")
    assert is_correct is True
    assert is_typo is True  # 1 опечатка засчитана


def test_check_answer_t2_wrong():
    is_correct, is_typo = _check_user_answer("T2", "banana", "apple", "A round fruit")
    assert is_correct is False
    assert is_typo is False


def test_check_answer_t6_typo():
    is_correct, is_typo = _check_user_answer("T6", "aple", "apple", "A round fruit")
    assert is_correct is True
    assert is_typo is True


def test_levenshtein_distance_same():
    assert _levenshtein_distance("apple", "apple") == 0


def test_levenshtein_distance_one_typo():
    assert _levenshtein_distance("apple", "aple") == 1


def test_levenshtein_distance_two_typos():
    assert _levenshtein_distance("apple", "aple") == 1
    assert _levenshtein_distance("apple", "apl") == 2


def test_levenshtein_distance_different_words():
    assert _levenshtein_distance("apple", "banana") > 1