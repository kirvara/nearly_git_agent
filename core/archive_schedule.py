# -*- coding: utf-8 -*-
"""Расписание проверок архивации (back-off).

Идея: таймер архивации тикает раз в 60 секунд. Если git status пуст,
нет смысла дёргать git каждый тик. Считаем подряд идущие пустые
проверки (empty_ticks) и проверяем всё реже — раз в (empty_ticks + 1) тиков,
но не реже, чем раз в MAX_EMPTY_TICKS минут.

Модуль не зависит от tkinter и от git. Чистая логика — тестируется
без GUI и без реального репозитория.
"""

from __future__ import annotations


# Максимум подряд идущих пустых проверок. Дальше счётчик не растёт.
# 15 — значит, при длинном простое git дёргается раз в 15 минут.
MAX_EMPTY_TICKS = 15


def should_skip_tick(empty_ticks: int, ticks_since_check: int) -> bool:
    """Пропустить ли текущий тик проверки архивации?

    Параметры:
    - empty_ticks: сколько подряд предыдущих проверок дали пусто.
      0 — последняя проверка дала изменения (или проверок ещё не было).
    - ticks_since_check: сколько тиков прошло с последней реальной проверки.

    Возвращает:
    - True — пропустить тик (не дёргать git);
    - False — сделать проверку.
    """
    if empty_ticks <= 0:
        return False
    return ticks_since_check < empty_ticks


def next_empty_ticks(current: int, files_empty: bool) -> int:
    """Новое значение счётчика пустых проверок после проверки.

    Параметры:
    - current: текущее значение счётчика.
    - files_empty: True, если git status пуст (изменений нет).

    Возвращает:
    - current + 1, если пусто (но не выше MAX_EMPTY_TICKS);
    - 0, если изменения были.
    """
    if not files_empty:
        return 0
    return min(current + 1, MAX_EMPTY_TICKS)