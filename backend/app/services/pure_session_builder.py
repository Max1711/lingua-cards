"""Чистая (без БД) логика композиции сессии обучения — ТЗ п. 5.2.

Модуль тестируется unit-тестами без обращения к базе данных;
асинхронная версия, работающая с SQLAlchemy, находится в session_builder.py.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class PureSessionComposition:
    word_ids: list[int]
    expansion_used: bool
    is_empty: bool


def expansion_pool_orders(level_order: int, policy: str, max_order: int = 4) -> list[int]:
    """Порядок уровней-пулов расширения по политике.

    next  — следующий уровень (если есть);
    prev  — предыдущий уровень (если есть);
    mixed — сначала следующий, затем предыдущий (ТЗ п. 5.2);
    stop  — без расширения.
    """
    next_order = level_order + 1 if level_order < max_order else None
    prev_order = level_order - 1 if level_order > 1 else None

    if policy == "next":
        return [next_order] if next_order else []
    if policy == "prev":
        return [prev_order] if prev_order else []
    if policy == "mixed":
        orders = []
        if next_order:
            orders.append(next_order)
        if prev_order:
            orders.append(prev_order)
        return orders
    return []  # stop / неизвестная политика


def compose_session(
    main_word_ids: list[int],
    expansion_pools: list[list[int]],
    size: int,
) -> PureSessionComposition:
    """Собирает слова сессии из главного пула и пулов расширения.

    main_word_ids — новые слова выбранного уровня (уже отфильтрованы по уровню/категории);
    expansion_pools — списки ID новых слов каждого уровня расширения в порядке добора.
    """
    picked: list[int] = list(main_word_ids[:size])
    expansion_used = False

    for pool in expansion_pools:
        if len(picked) >= size:
            break
        need = size - len(picked)
        taken = [wid for wid in pool[:need] if wid not in picked]
        if taken:
            expansion_used = True
        picked.extend(taken)

    return PureSessionComposition(
        word_ids=picked,
        expansion_used=expansion_used,
        is_empty=len(picked) == 0,
    )
