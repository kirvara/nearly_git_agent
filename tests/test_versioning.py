# -*- coding: utf-8 -*-
"""Тесты умного версионирования (core.versioning).

Чистые функции, без git, без tkinter, без БД.
Пороги: Z при любом изменении > 0%, Y при >= 25%, X при >= 75%.
При инкременте старшего разряда младшие сбрасываются в 0.
"""

import unittest

from core.versioning import (
    THRESHOLD_X,
    THRESHOLD_Y,
    calculate_change_percent,
    compute_new_version,
    format_version,
    parse_version,
)


class TestParseFormatVersion(unittest.TestCase):
    def test_parse_valid(self):
        self.assertEqual(parse_version('1.2.3'), (1, 2, 3))

    def test_parse_empty_and_invalid(self):
        for v in ('', None, 'garbage', '1.2', '1.2.3.4', 'a.b.c'):
            self.assertEqual(parse_version(v), (0, 0, 0), f'version={v!r}')

    def test_format(self):
        self.assertEqual(format_version(1, 2, 3), '1.2.3')
        self.assertEqual(format_version(0, 0, 0), '0.0.0')


class TestCalculateChangePercent(unittest.TestCase):
    def test_identical(self):
        text = 'a\nb\nc\n'
        self.assertAlmostEqual(calculate_change_percent(text, text), 0.0)

    def test_both_empty(self):
        self.assertAlmostEqual(calculate_change_percent('', ''), 0.0)

    def test_one_empty(self):
        self.assertAlmostEqual(calculate_change_percent('', 'abc'), 1.0)
        self.assertAlmostEqual(calculate_change_percent('abc', ''), 1.0)

    def test_small_change(self):
        old = '\n'.join(f'line {i}' for i in range(100))
        new_lines = old.splitlines()
        new_lines[0] = 'CHANGED'
        new = '\n'.join(new_lines)
        pct = calculate_change_percent(old, new)
        self.assertGreater(pct, 0.0)
        self.assertLess(pct, 0.05)  # 1 строка из 100

    def test_total_change(self):
        old = 'a\nb\nc\n'
        new = 'x\ny\nz\n'
        self.assertAlmostEqual(calculate_change_percent(old, new), 1.0)


class TestComputeNewVersion(unittest.TestCase):
    """Границы порогов и монотонность."""

    def test_zero_change_keeps_version(self):
        self.assertEqual(compute_new_version('1.2.3', 0.0), '1.2.3')

    def test_tiny_change_raises_z(self):
        # Реальный минимум проекта — 0.2% (0.002): Z растёт.
        self.assertEqual(compute_new_version('1.2.3', 0.002), '1.2.4')

    def test_below_y_threshold_raises_z(self):
        self.assertEqual(compute_new_version('1.2.3', 0.24), '1.2.4')

    def test_y_threshold_resets_z(self):
        self.assertEqual(compute_new_version('1.2.3', 0.25), '1.3.0')

    def test_upper_y_band(self):
        self.assertEqual(compute_new_version('1.2.3', 0.74), '1.3.0')

    def test_x_threshold_resets_y_and_z(self):
        self.assertEqual(compute_new_version('1.2.3', 0.75), '2.0.0')

    def test_full_change(self):
        self.assertEqual(compute_new_version('1.2.3', 1.0), '2.0.0')

    def test_default_when_empty(self):
        self.assertEqual(compute_new_version('', 0.1), '0.0.1')
        self.assertEqual(compute_new_version(None, 0.5), '0.1.0')
        self.assertEqual(compute_new_version('', 1.0), '1.0.0')

    def test_monotonic_never_decreases_major(self):
        # 10% -> Z; 80% -> X; 10% -> Z. X не уменьшается.
        v = compute_new_version('1.0.0', 0.10)      # 1.0.1
        self.assertEqual(v, '1.0.1')
        v = compute_new_version(v, 0.80)            # 2.0.0
        self.assertEqual(v, '2.0.0')
        v = compute_new_version(v, 0.10)            # 2.0.1
        self.assertEqual(v, '2.0.1')

    def test_invalid_current_version_treated_as_zero(self):
        self.assertEqual(compute_new_version('garbage', 0.10), '0.0.1')


class TestThresholdConstants(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(THRESHOLD_Y, 0.25)
        self.assertEqual(THRESHOLD_X, 0.75)


if __name__ == '__main__':
    unittest.main()