# -*- coding: utf-8 -*-
"""
Тесты для модуля core.shell_ops.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.shell_ops import run_command


class TestShellOps(unittest.TestCase):
    """Тесты запуска shell-команд."""

    def test_echo_success(self):
        """Команда echo выполняется успешно."""
        result = run_command('echo hello')
        self.assertTrue(result['success'])
        self.assertIn('hello', result['stdout'])
        self.assertEqual(result['returncode'], 0)

    def test_returncode_zero(self):
        """Успешная команда возвращает код 0."""
        result = run_command('echo test')
        self.assertEqual(result['returncode'], 0)

    def test_returncode_nonzero(self):
        """Неуспешная команда возвращает ненулевой код."""
        result = run_command('этой_команды_нет_12345')
        self.assertFalse(result['success'])
        self.assertNotEqual(result['returncode'], 0)

    def test_timeout(self):
        """Превышение таймаута возвращает returncode -1."""
        result = run_command('ping -n 10 127.0.0.1', timeout=1)
        self.assertEqual(result['returncode'], -1)
        self.assertIn('таймаут', result['stderr'].lower())

    def test_stderr_captured(self):
        """stderr захватывается."""
        result = run_command('этой_команды_нет_12345')
        self.assertNotEqual(result['stderr'], '')

    def test_stdout_captured(self):
        """stdout захватывается (ASCII)."""
        result = run_command('echo test_ascii_123')
        self.assertIn('test_ascii_123', result['stdout'])


if __name__ == '__main__':
    unittest.main()