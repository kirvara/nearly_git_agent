"""Тесты форматирования списка ошибок для диалогов (кроссплатформенно)."""

import tempfile
import unittest
from pathlib import Path

from ui.widgets.error_list_format import format_issues_for_dialog


class _Issue:
    def __init__(self, rel_path, message):
        self.rel_path = rel_path
        self.message = message


class FormatIssuesForDialogTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_relative_paths(self):
        issues = [
            _Issue('tests/_bad.py', 'msg1'),
            _Issue('core/x.py', 'msg2'),
        ]
        lines = format_issues_for_dialog(issues, self.root)
        self.assertEqual(lines, [
            '• tests/_bad.py — msg1',
            '• core/x.py — msg2',
        ])

    def test_absolute_path_inside_root(self):
        # Реальный абсолютный путь внутри корня (кроссплатформенно)
        abs_path = self.root / 'tests' / '_bad.py'
        issues = [_Issue(str(abs_path), 'msg')]
        lines = format_issues_for_dialog(issues, self.root)
        self.assertEqual(len(lines), 1)
        # Путь приведён к относительному от корня, через '/'
        self.assertIn('tests/_bad.py', lines[0])
        self.assertNotIn(str(self.root), lines[0])

    def test_absolute_path_outside_root(self):
        # Другой временный корень — вне project_root
        with tempfile.TemporaryDirectory() as other:
            abs_path = Path(other) / 'place.py'
            issues = [_Issue(str(abs_path), 'msg')]
            lines = format_issues_for_dialog(issues, self.root)
            self.assertEqual(len(lines), 1)
            # Вне корня — путь остаётся абсолютным
            self.assertIn(str(abs_path), lines[0])

    def test_empty_issues(self):
        self.assertEqual(format_issues_for_dialog([], self.root), [])


if __name__ == '__main__':
    unittest.main()