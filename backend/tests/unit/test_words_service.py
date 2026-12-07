from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from app.models.models import Category, Level, UserWordProgress, Word
from app.services.words_service import _derive_status


def test_derive_status_new_when_no_progress():
    assert _derive_status(None) == "new"


def test_derive_status_learned_vs_known():
    learned = UserWordProgress(stage=9, known_source="learned")
    marked = UserWordProgress(stage=9, known_source="marked_known")
    assert _derive_status(learned) == "learned"
    assert _derive_status(marked) == "known"


def test_derive_status_difficult_flag_takes_precedence_over_learning():
    p = UserWordProgress(stage=3, is_difficult=True)
    assert _derive_status(p) == "difficult"


def test_derive_status_learning_for_intermediate_stages():
    for stage in (1, 2, 3, 4, 5, 6, 7, 8):
        p = UserWordProgress(stage=stage, is_difficult=False)
        assert _derive_status(p) == "learning"