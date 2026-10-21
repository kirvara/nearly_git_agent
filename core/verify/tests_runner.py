# -*- coding: utf-8 -*-
"""L5: прогон тестов подпроцессом.

Запускает tests/run_tests.py и превращает результат в VerifyReport.
Сам по себе не решает, когда запускаться — это дело оркестратора
(run_verification) или ручной команды в Консоли.
"""

import os
import subprocess
import sys
from typing import Callable, Optional

from .base import VerifyIssue, VerifyReport, LEVEL_ERROR, LEVEL_WARNING

SUCCESS_MARKER = 'ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО!'
TAIL_LINES = 40


def _tail(text: str, n: int = TAIL_LINES) -> str:
    """Вернуть последние n строк текста (хвост лога)."""
    lines = text.splitlines()
    return '\n'.join(lines[-n:]) if lines else ''


def run_tests(
    project_root: str,
    timeout: int = 300,
    on_output: Optional[Callable[[str], None]] = None,
) -> VerifyReport:
    """Прогнать tests/run_tests.py и вернуть отчёт.

    on_output — необязательный колбэк для потокового вывода (Консоль).
    Возвращает VerifyReport: error при падении/таймауте, warning если нет раннера.
    """
    report = VerifyReport()
    runner = os.path.join(project_root, 'tests', 'run_tests.py')
    if not os.path.exists(runner):
        report.issues.append(VerifyIssue(
            LEVEL_WARNING, 'TESTS_NO_RUNNER', 'tests/run_tests.py', 'Файл run_tests.py не найден'))
        return report

    cmd = [sys.executable, runner]
    try:
        proc = subprocess.run(
            cmd,
            cwd=project_root,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        report.issues.append(VerifyIssue(
            LEVEL_ERROR, 'TESTS_TIMEOUT', 'tests/run_tests.py', f'Таймаут {timeout} с'))
        return report
    except OSError as e:
        report.issues.append(VerifyIssue(
            LEVEL_ERROR, 'TESTS_LAUNCH_ERROR', 'tests/run_tests.py', str(e)))
        return report

    out = (proc.stdout or '') + (proc.stderr or '')
    if on_output is not None:
        try:
            on_output(out)
        except Exception:
            pass

    if proc.returncode != 0 or SUCCESS_MARKER not in out:
        report.issues.append(VerifyIssue(
            LEVEL_ERROR, 'TESTS_FAILED', 'tests/run_tests.py',
            'Тесты не пройдены. Хвост вывода:\n' + _tail(out)))
    return report