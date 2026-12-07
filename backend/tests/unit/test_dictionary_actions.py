from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.services import dictionary_service

from app.core.time import utcnow


def _make_progress(stage=3, known_source=None, is_difficult=False, is_hidden=False):
    p = MagicMock()
    p.stage = stage
    p.known_source = known_source
    p.marked_known_at = None
    p.is_difficult = is_difficult
    p.is_hidden = is_hidden
    p.hidden_at = None
    p.updated_at = None
    p.next_review_at = utcnow()
    return p


def test_get_status_new():
    assert dictionary_service.get_status(None) == "new"


def test_get_status_hidden_overrides_all():
    p = _make_progress(stage=9, known_source="marked_known", is_hidden=True)
    assert dictionary_service.get_status(p) == "hidden"


def test_get_status_known_vs_learned():
    p_known = _make_progress(stage=9, known_source="marked_known")
    p_learned = _make_progress(stage=9, known_source="learned")
    assert dictionary_service.get_status(p_known) == "known"
    assert dictionary_service.get_status(p_learned) == "learned"


def test_get_status_difficult():
    p = _make_progress(stage=5, is_difficult=True)
    assert dictionary_service.get_status(p) == "difficult"


@pytest.mark.asyncio
async def test_apply_mark_known():
    p = _make_progress(stage=3)
    await dictionary_service.apply_action(p, "mark_known")
    assert p.stage == 9
    assert p.known_source == "marked_known"
    assert p.is_difficult is False


@pytest.mark.asyncio
async def test_apply_return_to_learning_from_known():
    p = _make_progress(stage=9, known_source="marked_known")
    await dictionary_service.apply_action(p, "return_to_learning")
    assert p.stage == 2  # по алгоритму SR
    assert p.known_source is None
    assert p.marked_known_at is None


@pytest.mark.asyncio
async def test_apply_return_to_learning_ignores_non_known():
    p = _make_progress(stage=5)
    await dictionary_service.apply_action(p, "return_to_learning")
    # Не stage=9, поэтому действие игнорируется
    assert p.stage == 5


@pytest.mark.asyncio
async def test_apply_hide_unhide():
    p = _make_progress(stage=3)
    await dictionary_service.apply_action(p, "hide")
    assert p.is_hidden is True
    assert p.hidden_at is not None
    
    await dictionary_service.apply_action(p, "unhide")
    assert p.is_hidden is False
    assert p.hidden_at is None


@pytest.mark.asyncio
async def test_apply_mark_difficult():
    p = _make_progress(stage=3)
    await dictionary_service.apply_action(p, "mark_difficult")
    assert p.is_difficult is True
    
    await dictionary_service.apply_action(p, "unmark_difficult")
    assert p.is_difficult is False