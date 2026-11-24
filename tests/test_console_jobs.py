"""Тесты фонового запуска процессов (core/console/jobs.py)."""

import os
import sys
import threading
import time
import unittest

from core.console import jobs


class BuildEnvTests(unittest.TestCase):
    """Проверки окружения дочернего процесса."""

    def test_build_env_sets_utf8(self):
        """_build_env выставляет UTF-8 переменные."""
        env = jobs._build_env()
        self.assertEqual(env.get('PYTHONIOENCODING'), 'utf-8')
        self.assertEqual(env.get('PYTHONUTF8'), '1')

    def test_build_env_does_not_mutate_os_environ(self):
        """_build_env не меняет os.environ."""
        before = dict(os.environ)
        jobs._build_env()
        after = dict(os.environ)
        self.assertEqual(before, after)


class RunProcessSuccessTests(unittest.TestCase):
    """Успешный запуск процесса."""

    def test_stdout_lines_and_rc_zero(self):
        """Строки выводятся по одной, on_done получает 0."""
        lines = []
        done = threading.Event()
        codes = []

        argv = [
            sys.executable, '-c',
            'import sys; print("alpha"); print("beta")',
        ]

        handle = jobs.run_process(
            root=os.getcwd(),
            argv=argv,
            on_line=lines.append,
            on_done=lambda rc: (codes.append(rc), done.set()),
        )

        self.assertTrue(done.wait(timeout=30), 'on_done не вызван')
        self.assertEqual(codes, [0])
        self.assertIn('alpha', lines)
        self.assertIn('beta', lines)
        self.assertFalse(handle.is_alive())

    def test_stderr_merged_into_on_line(self):
        """stderr попадает в on_line (stderr=STDOUT)."""
        lines = []
        done = threading.Event()

        argv = [
            sys.executable, '-c',
            'import sys; print("out"); sys.stderr.write("err\\n")',
        ]

        jobs.run_process(
            root=os.getcwd(),
            argv=argv,
            on_line=lines.append,
            on_done=lambda rc: done.set(),
        )

        self.assertTrue(done.wait(timeout=30))
        self.assertIn('out', lines)
        self.assertIn('err', lines)


class RunProcessFailureTests(unittest.TestCase):
    """Ошибочные сценарии."""

    def test_nonzero_rc(self):
        """on_done получает реальный код возврата."""
        done = threading.Event()
        codes = []

        argv = [sys.executable, '-c', 'import sys; sys.exit(3)']

        jobs.run_process(
            root=os.getcwd(),
            argv=argv,
            on_line=lambda s: None,
            on_done=lambda rc: (codes.append(rc), done.set()),
        )

        self.assertTrue(done.wait(timeout=30))
        self.assertEqual(codes, [3])

    def test_missing_executable(self):
        """Несуществующий исполняемый файл: ошибка + rc = -1."""
        lines = []
        done = threading.Event()
        codes = []

        jobs.run_process(
            root=os.getcwd(),
            argv=['__no_such_executable_xyz__'],
            on_line=lines.append,
            on_done=lambda rc: (codes.append(rc), done.set()),
        )

        self.assertTrue(done.wait(timeout=30))
        self.assertEqual(codes, [-1])
        joined = '\n'.join(lines)
        self.assertIn('ОШИБКА ЗАПУСКА', joined)


class RunProcessAsyncTests(unittest.TestCase):
    """Асинхронность и отмена."""

    def test_does_not_block_caller(self):
        """run_process возвращается до завершения процесса."""
        done = threading.Event()

        argv = [
            sys.executable, '-c',
            'import time; time.sleep(1.5); print("done")',
        ]

        t0 = time.monotonic()
        handle = jobs.run_process(
            root=os.getcwd(),
            argv=argv,
            on_line=lambda s: None,
            on_done=lambda rc: done.set(),
        )
        elapsed = time.monotonic() - t0

        self.assertLess(elapsed, 1.0, 'run_process заблокировал вызывающий поток')
        self.assertTrue(handle.is_alive())
        self.assertTrue(done.wait(timeout=30))
        self.assertFalse(handle.is_alive())

    def test_cancel_terminates_process(self):
        """cancel() завершает долгий процесс, on_done вызывается."""
        done = threading.Event()
        codes = []

        argv = [
            sys.executable, '-c',
            'import time; time.sleep(30)',
        ]

        handle = jobs.run_process(
            root=os.getcwd(),
            argv=argv,
            on_line=lambda s: None,
            on_done=lambda rc: (codes.append(rc), done.set()),
        )

        self.assertTrue(handle.is_alive())
        handle.cancel()
        self.assertTrue(done.wait(timeout=15), 'on_done не вызван после cancel')
        self.assertFalse(handle.is_alive())
        self.assertEqual(len(codes), 1)


if __name__ == '__main__':
    unittest.main()