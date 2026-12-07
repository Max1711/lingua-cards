import pytest
from app.services import test_generator as tg


def test_generate_t1():
    word = {"id": 1, "word": "apple", "description": "A round fruit"}
    distractors = ["A yellow fruit", "A tropical fruit", "A citrus fruit"]
    q = tg.generate_t1(word, distractors)
    
    assert q.type == tg.QuestionType.T1_MEANING
    assert q.word_id == 1
    assert q.stimulus["word"] == "apple"
    assert q.correct_answer == "A round fruit"
    assert len(q.options) == 4
    assert "A round fruit" in q.options


def test_generate_t2():
    word = {"id": 2, "word": "dog", "description": "A domestic animal"}
    distractors = ["cat", "bird", "fish"]
    q = tg.generate_t2(word, distractors)
    
    assert q.type == tg.QuestionType.T2_WORD_BY_MEANING
    assert q.stimulus["description"] == "A domestic animal"
    assert q.correct_answer == "dog"
    assert "dog" in q.options


def test_generate_t3_no_image():
    word = {"id": 3, "word": "tree", "image_url": None}
    q = tg.generate_t3(word, ["flower", "grass", "bush"])
    assert q is None  # нет картинки, пропускаем


def test_generate_t3_with_image():
    word = {"id": 3, "word": "tree", "image_url": "/media/tree.jpg"}
    q = tg.generate_t3(word, ["flower", "grass", "bush"])
    assert q is not None
    assert q.stimulus["image_url"] == "/media/tree.jpg"


def test_generate_t6():
    word = {"id": 4, "word": "run", "description": "To move quickly"}
    q = tg.generate_t6(word)
    
    assert q.type == tg.QuestionType.T6_TYPING
    assert q.options is None  # нет вариантов
    assert q.correct_answer == "run"


def test_generate_t10():
    word = {"id": 5, "word": "happy"}
    example = {"id": 10, "sentence": "I am very happy today"}
    q = tg.generate_t10(word, example, ["sad", "angry", "tired"])
    
    assert q.type == tg.QuestionType.T10_FILL_BLANK
    assert "____" in q.stimulus["sentence"]
    assert q.correct_answer == "happy"
    assert q.example_id == 10


def test_replace_word_with_blank():
    sentence = "The cat sat on the mat"
    result = tg._replace_word_with_blank(sentence, "cat")
    assert result == "The ____ sat on the mat"


def test_replace_word_with_blank_case_insensitive():
    sentence = "The CAT is big"
    result = tg._replace_word_with_blank(sentence, "cat")
    assert result == "The ____ is big"


def test_shuffle_with_correct():
    correct = "apple"
    distractors = ["banana", "cherry", "date"]
    options = tg._shuffle_with_correct(correct, distractors)
    
    assert len(options) == 4
    assert correct in options
    assert all(d in options for d in distractors)