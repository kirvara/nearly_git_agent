"""L5: прогон тестов подпроцессом.

Запускает tests/run_tests.py и превращает результат в VerifyReport.
Сам по себе не решает, когда запускаться — это дело оркестратора
(run_verification), ручной команды в Консоли или умного барьера
перед коммитом. Каждый завершённый прогон пишет штамп в каталог
данных агента: свежий успешный штамп открывает барьер на 10 минут.
"""

import json
import os
import subprocess
import sys
import time
from collections.abc import Callable

from ..app_paths import stamps_path
from .base import LEVEL_ERROR, LEVEL_WARNING, VerifyIssue, VerifyReport

SUCCESS_MARKER = 'ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО!'
TAIL_LINES = 40
FRESH_WINDOW_SEC = 600  # окно умного барьера: 10 минут


def _tail(text: str, n: int = TAIL_LINES) -> str:
    """Вернуть последние n строк текста (хвост лога)."""
    lines = text.splitlines()
    return '\n'.join(lines[-n:]) if lines else ''


# --- Штампы прогонов (умный барьер перед коммитом) ---

def _project_key(project_root):
    return os.path.normcase(os.path.abspath(str(project_root)))


def _load_stamps(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_stamps(data, path):
    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
    except OSError:
        pass


def record_test_run(project_root, ok, path=None):
    """Записать штамп прогона тестов для проекта.

    ok=True — прогон успешен (открывает окно умного барьера),
    ok=False — прогон упал/оборван (барьер не открывает).
    path — путь к файлу штампов; для тестов. По умолчанию None:
    штампы в каталоге данных агента.
    """
    if path is None:
        path = stamps_path()
    stamps = _load_stamps(path)
    stamps[_project_key(project_root)] = {
        'ts': time.time(),
        'ok': bool(ok),
    }
    _save_stamps(stamps, path)


def last_pass_time(project_root, path=None):
    """Время последнего успешного прогона или None."""
    if path is None:
        path = stamps_path()
    entry = _load_stamps(path).get(_project_key(project_root))
    if not isinstance(entry, dict) or not entry.get('ok'):
        return None
    ts = entry.get('ts')
    return float(ts) if isinstance(ts, (int, float)) else None


def should_run_tests(project_root, max_age=FRESH_WINDOW_SEC, path=None):
    """True — тесты нужно запустить (нет свежего успешного прогона)."""
    t = last_pass_time(project_root, path)
    return t is None or (time.time() - t) > max_age


# --- Прогон ---

def run_tests(
    project_root: str,
    timeout: int = 300,
    on_output: Callable[[str], None] | None = None,
    path: str | None = None,
) -> VerifyReport:
    """Прогнать tests/run_tests.py и вернуть отчёт.

    on_output — необязательный колбэк для потокового вывода (Консоль).
    path — путь к файлу штампов; для тестов. По умолчанию None:
    штампы в каталоге данных агента. Боевое поведение не меняется.
    Возвращает VerifyReport: error при падении/таймауте, warning если
    нет раннера. По завершённому прогону пишет штамп (успех или
    падение); выходы по таймауту, ошибке запуска и отсутствию раннера
    штамп не пишут.
    """
    report = VerifyReport()
    runner = os.path.join(project_root, 'tests', 'run_tests.py')
    if not os.path.exists(runner):
        report.issues.append(VerifyIssue(
            LEVEL_WARNING,
            'TESTS_NO_RUNNER',
            'tests/run_tests.py',
            'Файл run_tests.py не найден'))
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
            LEVEL_ERROR,
            'TESTS_TIMEOUT',
            'tests/run_tests.py',
            f'Таймаут {timeout} с'))
        return report
    except OSError as e:
        report.issues.append(VerifyIssue(
            LEVEL_ERROR,
            'TESTS_LAUNCH_ERROR',
            'tests/run_tests.py',
            str(e)))
        return report

    out = (proc.stdout or '') + (proc.stderr or '')
    if on_output is not None:
        try:
            on_output(out)
        except Exception:
            pass

    ok = proc.returncode == 0 and SUCCESS_MARKER in out
    if not ok:
        report.issues.append(VerifyIssue(
            LEVEL_ERROR,
            'TESTS_FAILED',
            'tests/run_tests.py',
            'Тесты не пройдены. Хвост вывода:\n' + _tail(out)))
    record_test_run(project_root, ok, path=path)
    return report
