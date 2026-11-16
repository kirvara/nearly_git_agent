# -*- coding: utf-8 -*-
"""Тесты базовых типов версификации (core/verify/base.py)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.verify.base import (
    LEVEL_ERROR,
    LEVEL_INFO,
    LEVEL_WARNING,
    VerifyIssue,
    VerifyReport,
)


class TestVerifyIssue(unittest.TestCase):
    """Проверка VerifyIssue."""

    def test_str_with_line(self):
        """Строка с номером строки содержит path:line."""
        i = VerifyIssue(LEVEL_ERROR, 'X', 'a.py', 'msg', 10)
        self.assertIn('a.py:10', str(i))

    def test_str_without_line(self):
        """Строка без номера строки содержит только path."""
        i = VerifyIssue(LEVEL_WARNING, 'X', 'a.py', 'msg')
        self.assertIn('a.py:', str(i))

    def test_invalid_level_raises(self):
        """Недопустимый уровень — ValueError."""
        with self.assertRaises(ValueError):
            VerifyIssue('bad', 'X', 'a.py', 'msg')


class TestVerifyReport(unittest.TestCase):
    """Проверка VerifyReport."""

    def test_empty_ok(self):
        """Пустой отчёт — ok."""
        self.assertTrue(VerifyReport().ok)

    def test_error_not_ok(self):
        """Отчёт с error — не ok."""
        r = VerifyReport([VerifyIssue(LEVEL_ERROR, 'X', 'a.py', 'm')])
        self.assertFalse(r.ok)

    def test_warning_ok(self):
        """Отчёт только с warning — ok."""
        r = VerifyReport([VerifyIssue(LEVEL_WARNING, 'X', 'a.py', 'm')])
        self.assertTrue(r.ok)

    def test_count_by_level(self):
        """Подсчёт по уровням."""
        r = VerifyReport([
            VerifyIssue(LEVEL_ERROR, 'X', 'a.py', 'm'),
            VerifyIssue(LEVEL_WARNING, 'X', 'a.py', 'm'),
            VerifyIssue(LEVEL_INFO, 'X', 'a.py', 'm'),
            VerifyIssue(LEVEL_ERROR, 'X', 'a.py', 'm'),
        ])
        c = r.count_by_level()
        self.assertEqual(c[LEVEL_ERROR], 2)
        self.assertEqual(c[LEVEL_WARNING], 1)
        self.assertEqual(c[LEVEL_INFO], 1)


if __name__ == '__main__':
    unittest.main()