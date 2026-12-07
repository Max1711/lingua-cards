"""Статистика пользователя (Сценарий 10 ТЗ)."""
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import utcnow
from app.models.models import Attempt, Level, UserWordProgress, Word
from app.schemas.stats import (
    ActivityDay, AccuracyByType, DifficultWordOut, StatsOut,
)
from app.services import session_builder as sb


async def get_stats(db: AsyncSession, user_id: int, main_level_id: int | None) -> StatsOut:
    now = utcnow()
    
    # ---------- 1. Базовые счётчики ----------
    progress_rows = (await db.execute(
        select(UserWordProgress).where(UserWordProgress.user_id == user_id)
    )).scalars().all()
    
    total_in_progress = len(progress_rows)
    learned = sum(1 for p in progress_rows if p.stage == 9)
    difficult = sum(1 for p in progress_rows if p.is_difficult)
    
    new_count = 0
    if main_level_id:
        new_words = await sb._get_new_words(db, user_id, main_level_id, None)
        new_count = len(new_words)
    
    # ---------- 2. Точность и стрики по attempts ----------
    attempts = (await db.execute(
        select(Attempt).where(Attempt.user_id == user_id)
    )).scalars().all()
    
    total_attempts = len(attempts)
    correct_attempts = sum(1 for a in attempts if a.is_correct)
    overall_accuracy = (
        (correct_attempts / total_attempts * 100) if total_attempts > 0 else 0.0
    )
    
    # Точность по типам тестов
    by_type: dict[str, dict] = {}
    for a in attempts:
        if a.test_type not in by_type:
            by_type[a.test_type] = {"total": 0, "correct": 0}
        by_type[a.test_type]["total"] += 1
        if a.is_correct:
            by_type[a.test_type]["correct"] += 1
    
    accuracy_by_type = [
        AccuracyByType(
            test_type=tt,
            total=d["total"],
            correct=d["correct"],
            accuracy_percent=round(d["correct"] / d["total"] * 100, 1) if d["total"] else 0.0,
        )
        for tt, d in sorted(by_type.items())
    ]
    
    # ---------- 3. Стрик ----------
    current_streak, longest_streak, total_active_days = _calculate_streaks(attempts)
    
    # ---------- 4. Топ сложных слов ----------
    word_stats = await db.execute(
        select(UserWordProgress, Word.word)
        .join(Word, Word.id == UserWordProgress.word_id)
        .where(UserWordProgress.user_id == user_id, UserWordProgress.wrong_count > 0)
        .order_by(UserWordProgress.wrong_count.desc())
        .limit(10)
    )
    top_difficult = [
        DifficultWordOut(
            word_id=p.word_id,
            word=word_text,
            wrong_count=p.wrong_count,
            correct_count=p.correct_count,
            stage=p.stage,
        )
        for p, word_text in word_stats.all()
    ]
    
    # ---------- 5. Активность за 30 дней ----------
    activity_last_30 = _activity_last_30_days(attempts, now)

    level_progress = await _level_progress(db, user_id, main_level_id)
    
    return StatsOut(
        total_words_in_progress=total_in_progress,
        learned_count=learned,
        difficult_count=difficult,
        new_count=new_count,
        current_streak=current_streak,
        longest_streak=longest_streak,
        total_active_days=total_active_days,
        overall_accuracy_percent=round(overall_accuracy, 1),
        accuracy_by_type=accuracy_by_type,
        top_difficult=top_difficult,
        activity_last_30_days=activity_last_30,
        level_progress=level_progress,
    )


def _calculate_streaks(attempts: list[Attempt]) -> tuple[int, int, int]:
    """Стрик = количество дней подряд, когда пользователь делал попытки.
    Считаем от сегодня назад: если сегодня попыток не было, текущий стрик = 0."""
    if not attempts:
        return 0, 0, 0
    
    today = date.today()
    
    # Уникальные дни с активностью (UTC -> date)
    active_days = sorted({a.created_at.date() for a in attempts}, reverse=True)
    
    # Текущий стрик: идём от today назад
    current = 0
    cursor = today
    for day in active_days:
        if day == cursor:
            current += 1
            cursor -= timedelta(days=1)
        else:
            break  # Стрик оборван
    
    # Самый длинный стрик: ищем самую длинную последовательность подряд идущих дней
    longest = 0
    if active_days:
        current_run = 1
        sorted_days = sorted(active_days)  # по возрастанию
        for i in range(1, len(sorted_days)):
            if (sorted_days[i] - sorted_days[i - 1]).days == 1:
                current_run += 1
                longest = max(longest, current_run)
            else:
                current_run = 1
        longest = max(longest, current_run)
    
    return current, longest, len(active_days)


def _activity_last_30_days(attempts: list[Attempt], now) -> list[ActivityDay]:
    """Активность по дням за последние 30 дней (для графика-календаря)."""
    today = now.date() if hasattr(now, "date") else date.today()
    start = today - timedelta(days=29)
    
    counter: Counter = Counter()
    for a in attempts:
        d = a.created_at.date()
        if d >= start:
            counter[d] += 1
    
    result = []
    cursor = start
    while cursor <= today:
        result.append(ActivityDay(date=cursor, attempts=counter.get(cursor, 0)))
        cursor += timedelta(days=1)
    return result

async def _level_progress(db: AsyncSession, user_id: int, level_id: int | None):
    """Прогресс основного уровня: начато X% / выучено Y% (Сценарий 2, п. 1.d)."""
    from app.schemas.stats import LevelProgressOut

    if level_id is None:
        return None
    level = await db.get(Level, level_id)
    if level is None:
        return None

    total = await db.scalar(
        select(func.count(Word.id)).where(
            Word.level_id == level_id,
            Word.status == "published",
        )
    ) or 0

    # «Начато» = есть запись прогресса (включая помеченные «знаю») — см. прим. 2 к п. 5.2 ТЗ
    started = await db.scalar(
        select(func.count(UserWordProgress.word_id))
        .select_from(UserWordProgress)
        .join(Word, Word.id == UserWordProgress.word_id)
        .where(UserWordProgress.user_id == user_id, Word.level_id == level_id)
    ) or 0

    learned = await db.scalar(
        select(func.count(UserWordProgress.word_id))
        .select_from(UserWordProgress)
        .join(Word, Word.id == UserWordProgress.word_id)
        .where(
            UserWordProgress.user_id == user_id,
            Word.level_id == level_id,
            UserWordProgress.stage == 9,
        )
    ) or 0

    started_percent = min(round(started / total * 100, 1), 100.0) if total else 0.0
    learned_percent = min(round(learned / total * 100, 1), 100.0) if total else 0.0

    return LevelProgressOut(
        level_code=level.code,
        total_words=total,
        started_count=started,
        learned_count=learned,
        started_percent=started_percent,
        learned_percent=learned_percent,
    )