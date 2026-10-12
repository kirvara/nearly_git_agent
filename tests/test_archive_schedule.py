# -*- coding: utf-8 -*-
"""Тесты для core.archive_schedule."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.archive_schedule import (
    MAX_EMPTY_TICKS,
    should_skip_tick,
    next_empty_ticks,
)


class TestShouldSkipTick(unittest.TestCase):

    def test_no_empty_ticks_does_not_skip(self):
        """empty_ticks=0 — проверять каждый тик."""
        self.assertFalse(should_skip_tick(0, 0))
        self.assertFalse(should_skip_tick(0, 5))
        self.assertFalse(should_skip_tick(0, 100))

    def test_negative_empty_ticks_does_not_skip(self):
        """Отрицательное значение — не пропускать (защита от порчи)."""
        self.assertFalse(should_skip_tick(-1, 0))

    def test_empty_one(self):
        """K=1: пропуск на тике 1, проверка на тике 2."""
        self.assertTrue(should_skip_tick(1, 0))
        self.assertFalse(should_skip_tick(1, 1))

    def test_empty_three(self):
        """K=3: пропуск 3 тика, проверка на 4-м."""
        self.assertTrue(should_skip_tick(3, 0))
        self.assertTrue(should_skip_tick(3, 1))
        self.assertTrue(should_skip_tick(3, 2))
        self.assertFalse(should_skip_tick(3, 3))

    def test_empty_max(self):
        """K=MAX: пропуск MAX тиков."""
        for i in range(MAX_EMPTY_TICKS):
            self.assertTrue(
                should_skip_tick(MAX_EMPTY_TICKS, i),
                msg=f'тик {i} должен быть пропущен',
            )
        self.assertFalse(should_skip_tick(MAX_EMPTY_TICKS, MAX_EMPTY_TICKS))


class TestNextEmptyTicks(unittest.TestCase):

    def test_changes_reset_to_zero(self):
        """Есть изменения — счётчик сбрасывается в 0."""
        self.assertEqual(next_empty_ticks(0, False), 0)
        self.assertEqual(next_empty_ticks(5, False), 0)
        self.assertEqual(next_empty_ticks(MAX_EMPTY_TICKS, False), 0)

    def test_empty_increments(self):
        """Пусто — счётчик растёт на 1."""
        self.assertEqual(next_empty_ticks(0, True), 1)
        self.assertEqual(next_empty_ticks(1, True), 2)
        self.assertEqual(next_empty_ticks(5, True), 6)

    def test_empty_caps_at_max(self):
        """Пусто — счётчик не растёт выше MAX."""
        self.assertEqual(next_empty_ticks(MAX_EMPTY_TICKS, True), MAX_EMPTY_TICKS)
        self.assertEqual(next_empty_ticks(MAX_EMPTY_TICKS - 1, True), MAX_EMPTY_TICKS)

    def test_monotonic_growth(self):
        """Последовательность пустых проверок: 1, 2, 3, ..., MAX, MAX."""
        current = 0
        for expected in range(1, MAX_EMPTY_TICKS + 1):
            current = next_empty_ticks(current, True)
            self.assertEqual(current, expected)
        current = next_empty_ticks(current, True)
        self.assertEqual(current, MAX_EMPTY_TICKS)
        current = next_empty_ticks(current, True)
        self.assertEqual(current, MAX_EMPTY_TICKS)

    def test_reset_after_growth(self):
        """После роста — сброс при появлении изменений."""
        current = 5
        current = next_empty_ticks(current, True)
        self.assertEqual(current, 6)
        current = next_empty_ticks(current, False)
        self.assertEqual(current, 0)


class TestBackoffScenario(unittest.TestCase):
    """Полный сценарий: прогон тиков с разными состояниями git."""

    def _run_ticks(self, changes_at, total_ticks):
        """Прогнать total_ticks тиков.

        changes_at — множество номеров тиков (0-based), на которых
        проверка даст изменения. На остальных проверках — пусто.
        Возвращает список номеров тиков, на которых реально
        выполнялась проверка (не была пропущена).
        """
        empty_ticks = 0
        ticks_since_check = 0
        checks = []

        for tick in range(total_ticks):
            if should_skip_tick(empty_ticks, ticks_since_check):
                ticks_since_check += 1
                continue

            checks.append(tick)
            ticks_since_check = 0
            files_empty = tick not in changes_at
            empty_ticks = next_empty_ticks(empty_ticks, files_empty)

        return checks

    def test_all_empty(self):
        """Все проверки пусты: реже и реже, до потолка."""
        checks = self._run_ticks(changes_at=set(), total_ticks=100)

        self.assertEqual(checks[0], 0)
        for i in range(1, len(checks)):
            self.assertGreater(checks[i], checks[i - 1])

    def test_change_resets_backoff(self):
        """Изменения на каждом тике — back-off не включается."""
        checks = self._run_ticks(
            changes_at={2, 3, 4, 5, 6, 7, 8, 9},
            total_ticks=10,
        )

        self.assertEqual(checks[0], 0)
        self.assertEqual(checks[1], 2)
        for tick in [3, 4, 5, 6, 7, 8, 9]:
            self.assertIn(tick, checks, msg=f'тик {tick} должен быть проверкой')

    def test_backoff_restarts_after_change_then_empty(self):
        """После изменения и снова пустоты — back-off включается заново."""
        checks = self._run_ticks(changes_at={2}, total_ticks=10)

        self.assertEqual(checks, [0, 2, 3, 5, 8])


if __name__ == '__main__':
    unittest.main()