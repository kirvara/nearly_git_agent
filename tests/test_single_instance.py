# -*- coding: utf-8 -*-
"""Тесты для core.single_instance."""

import os
import sys
import tempfile
import shutil
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.single_instance import (
    get_lock_path,
    acquire_lock,
    _read_pid,
    _remove_lock,
    _is_process_alive,
    LOCK_FILENAME,
)


class TestSingleInstance(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='nga_lock_')
        self.lock_path = os.path.join(self.tmp, LOCK_FILENAME)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- get_lock_path ----

    def test_get_lock_path(self):
        """Путь к lock-файлу — в корне проекта."""
        path = get_lock_path(self.tmp)
        self.assertEqual(path, self.lock_path)
        self.assertTrue(path.endswith(LOCK_FILENAME))

    # ---- acquire_lock: чистая среда ----

    def test_acquire_creates_lock(self):
        """Нет lock-файла — создаётся, возвращается True."""
        result = acquire_lock(self.tmp)
        self.assertTrue(result)
        self.assertTrue(os.path.exists(self.lock_path))

    def test_acquire_writes_own_pid(self):
        """В lock-файл записан PID текущего процесса."""
        acquire_lock(self.tmp)
        pid = _read_pid(self.lock_path)
        self.assertEqual(pid, os.getpid())

    # ---- acquire_lock: чужой живой процесс ----

    def test_acquire_denies_when_alive(self):
        """Lock с живым PID → False."""
        with open(self.lock_path, 'w') as f:
            f.write('1')  # PID 1 — точно жив (или системный)

        with patch('core.single_instance._is_process_alive', return_value=True):
            result = acquire_lock(self.tmp)
        self.assertFalse(result)

    def test_acquire_takes_over_dead_process(self):
        """Lock с мёртвым PID → True, старый lock удаляется."""
        with open(self.lock_path, 'w') as f:
            f.write('99999')  # заведомо мёртвый PID

        with patch('core.single_instance._is_process_alive', return_value=False):
            result = acquire_lock(self.tmp)
        self.assertTrue(result)
        # В lock теперь наш PID
        self.assertEqual(_read_pid(self.lock_path), os.getpid())

    # ---- acquire_lock: битый lock ----

    def test_acquire_handles_broken_lock(self):
        """Битый lock (не число) → считается мёртвым, забираем."""
        with open(self.lock_path, 'w') as f:
            f.write('not-a-number')

        result = acquire_lock(self.tmp)
        self.assertTrue(result)
        self.assertEqual(_read_pid(self.lock_path), os.getpid())

    # ---- вспомогательные ----

    def test_read_pid_missing_file(self):
        """Нет файла → None."""
        self.assertIsNone(_read_pid(self.lock_path))

    def test_read_pid_valid(self):
        """Валидный PID читается."""
        with open(self.lock_path, 'w') as f:
            f.write('12345')
        self.assertEqual(_read_pid(self.lock_path), 12345)

    def test_read_pid_broken(self):
        """Битый файл → None."""
        with open(self.lock_path, 'w') as f:
            f.write('abc')
        self.assertIsNone(_read_pid(self.lock_path))

    def test_remove_lock(self):
        """_remove_lock удаляет файл."""
        with open(self.lock_path, 'w') as f:
            f.write('1')
        _remove_lock(self.lock_path)
        self.assertFalse(os.path.exists(self.lock_path))

    def test_remove_lock_missing_ok(self):
        """_remove_lock не падает, если файла нет."""
        _remove_lock(self.lock_path)  # не должно быть исключения

    def test_is_process_alive_current(self):
        """Свой процесс — живой."""
        self.assertTrue(_is_process_alive(os.getpid()))

    def test_is_process_alive_invalid_pid(self):
        """PID <= 0 → False."""
        self.assertFalse(_is_process_alive(0))
        self.assertFalse(_is_process_alive(-1))


if __name__ == '__main__':
    unittest.main()