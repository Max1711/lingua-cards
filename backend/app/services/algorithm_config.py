"""Загрузка параметров алгоритма из БД (ТЗ п. 6: настраивается админом без изменения кода)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import AlgorithmSettings, DEFAULT_ALGORITHM_SETTINGS


async def get_algorithm_settings(db: AsyncSession) -> dict:
    """Возвращает актуальные параметры алгоритма; при отсутствии записи — дефолты ТЗ.

    Если таблица algorithm_settings ещё не создана (миграция не применена),
    не роняем запрос в 500, а возвращаем дефолты ТЗ.
    """
    try:
        row = (await db.execute(select(AlgorithmSettings).where(AlgorithmSettings.id == 1))).scalar_one_or_none()
    except SQLAlchemyError:
        await db.rollback()
        return dict(DEFAULT_ALGORITHM_SETTINGS)
    if row is None:
        return dict(DEFAULT_ALGORITHM_SETTINGS)
    return {
        "stage_intervals_min": row.stage_intervals_min or DEFAULT_ALGORITHM_SETTINGS["stage_intervals_min"],
        "failure_transitions": row.failure_transitions or DEFAULT_ALGORITHM_SETTINGS["failure_transitions"],
        "monthly_sampling": row.monthly_sampling or DEFAULT_ALGORITHM_SETTINGS["monthly_sampling"],
        "daily_limits": row.daily_limits or DEFAULT_ALGORITHM_SETTINGS["daily_limits"],
        "marked_known_days": row.marked_known_days,
        "expansion_policy": row.expansion_policy,
    }


def settings_from_row(row: AlgorithmSettings | None) -> dict:
    if row is None:
        return dict(DEFAULT_ALGORITHM_SETTINGS)
    return {
        "stage_intervals_min": row.stage_intervals_min or DEFAULT_ALGORITHM_SETTINGS["stage_intervals_min"],
        "failure_transitions": row.failure_transitions or DEFAULT_ALGORITHM_SETTINGS["failure_transitions"],
        "monthly_sampling": row.monthly_sampling or DEFAULT_ALGORITHM_SETTINGS["monthly_sampling"],
        "daily_limits": row.daily_limits or DEFAULT_ALGORITHM_SETTINGS["daily_limits"],
        "marked_known_days": row.marked_known_days,
        "expansion_policy": row.expansion_policy,
    }
