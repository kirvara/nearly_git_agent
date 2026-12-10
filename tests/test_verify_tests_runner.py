"""Тесты L5: прогон тестов подпроцессом (core/verify/tests_runner.py).

Реальный полный прогон выполняет вкладка Тестов; здесь только
мок-подпроцесс. Штампы прогонов изолированы: каждый вызов run_tests
получает path — файл штампов во временном каталоге, боевой
stamps.json не затрагивается (исправление fix/stamps-test-isolation,
2026-12-10).
"""


import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.verify.base import LEVEL_ERROR
from core.verify.tests_runner import SUCCESS_MARKER, run_tests


def _make_runner(root):
    """Создать заглушку tests/run_tests.py."""
    d = os.path.join(root, 'tests')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'run_tests.py')
    with open(p, 'w', encoding='utf-8') as f:
        f.write('# stub\n')
    return p


class TestRunTests(unittest.TestCase):
    """Проверка run_tests на мок-подпроцессе."""

    def setUp(self):
        """Временный корень проекта с раннером и путь штампов в нём же."""
        self.root = tempfile.mkdtemp()
        _make_runner(self.root)
        self.stamp_path = os.path.join(self.root, 'stamps.json')

    def tearDown(self):
        """Удалить временный корень (вместе с файлом штампов)."""
        shutil.rmtree(self.root, ignore_errors=True)

    def test_no_runner_warning(self):
        """Нет run_tests.py — warning, ok=True."""
        empty = tempfile.mkdtemp()
        try:
            r = run_tests(empty, path=self.stamp_path)
            self.assertTrue(r.ok)
            self.assertTrue(any(i.code == 'TESTS_NO_RUNNER' for i in r.issues))
        finally:
            shutil.rmtree(empty, ignore_errors=True)

    @patch('core.verify.tests_runner.subprocess.run')
    def test_success(self, mrun):
        """Returncode 0 и маркер — отчёт пустой, штамп в временном файле."""
        mrun.return_value = MagicMock(returncode=0, stdout=SUCCESS_MARKER, stderr='')
        r = run_tests(self.root, path=self.stamp_path)
        self.assertTrue(r.ok)
        self.assertEqual(len(r.issues), 0)
        with open(self.stamp_path, encoding='utf-8') as f:
            stamps = json.load(f)
        self.assertEqual(len(stamps), 1)

    @patch('core.verify.tests_runner.subprocess.run')
    def test_failure(self, mrun):
        """Returncode 1 — error TESTS_FAILED, есть хвост."""
        mrun.return_value = MagicMock(returncode=1, stdout='FAILED test_x\n', stderr='')
        r = run_tests(self.root, path=self.stamp_path)
        self.assertFalse(r.ok)
        self.assertTrue(any(
            i.code == 'TESTS_FAILED' and i.level == LEVEL_ERROR
            for i in r.issues))


    @patch('core.verify.tests_runner.subprocess.run')
    def test_marker_missing(self, mrun):
        """Returncode 0, но маркера нет — тоже error."""
        mrun.return_value = MagicMock(returncode=0, stdout='Ran 10 tests', stderr='')
        r = run_tests(self.root, path=self.stamp_path)
        self.assertFalse(r.ok)

    @patch('core.verify.tests_runner.subprocess.run')
    def test_timeout(self, mrun):
        """Таймаут — TESTS_TIMEOUT."""
        from subprocess import TimeoutExpired
        mrun.side_effect = TimeoutExpired(cmd='x', timeout=1)
        r = run_tests(self.root, timeout=1, path=self.stamp_path)
        self.assertFalse(r.ok)
        self.assertTrue(any(i.code == 'TESTS_TIMEOUT' for i in r.issues))

    @patch('core.verify.tests_runner.subprocess.run')
    def test_on_output_called(self, mrun):
        """Колбэк on_output получает вывод."""
        mrun.return_value = MagicMock(returncode=0, stdout=SUCCESS_MARKER, stderr='')
        seen = []
        run_tests(self.root, on_output=seen.append, path=self.stamp_path)
        self.assertEqual(len(seen), 1)
        self.assertIn(SUCCESS_MARKER, seen[0])


if __name__ == '__main__':
    unittest.main()