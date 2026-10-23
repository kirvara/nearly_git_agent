# -*- coding: utf-8 -*-
"""Защита от одновременного запуска нескольких экземпляров NearlyGitAgent.

Механизм: lock-файл (nga.lock) в корне проекта с PID текущего процесса.

При старте:
- если lock-файла нет — создаём, пишем свой PID, работаем;
- если есть — читаем PID, проверяем, жив ли процесс;
  - жив → отказываем в запуске (return False);
  - мёртв → удаляем старый lock, создаём свой (return True).

Lock снимается автоматически при выходе (atexit).

Модуль не зависит от tkinter.
"""

import os
import atexit
import ctypes
import sys


LOCK_FILENAME = 'nga.lock'

# Константы для OpenProcess (Windows)
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def get_lock_path(project_root):
    """Путь к lock-файлу в корне проекта."""
    return os.path.join(project_root, LOCK_FILENAME)


def _is_process_alive(pid):
    """Проверить, жив ли процесс с данным PID.

    Windows: OpenProcess + CloseHandle.
    Linux/macOS: os.kill(pid, 0).

    Возвращает:
    - True, если процесс существует;
    - False, если процесса нет или нет прав на проверку.
    """
    if pid <= 0:
        return False

    if sys.platform == 'win32':
        try:
            handle = ctypes.windll.kernel32.OpenProcess(
                PROCESS_QUERY_LIMITED_INFORMATION, False, pid
            )
            if handle:
                ctypes.windll.kernel32.CloseHandle(handle)
                return True
            return False
        except Exception:
            return False
    else:
        try:
            os.kill(pid, 0)
            return True
        except (OSError, ProcessLookupError):
            return False


def _read_pid(lock_path):
    """Прочитать PID из lock-файла. None, если не удалось."""
    try:
        with open(lock_path, 'r', encoding='utf-8') as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def _remove_lock(lock_path):
    """Удалить lock-файл (без ошибок, если нет)."""
    try:
        os.remove(lock_path)
    except OSError:
        pass


def acquire_lock(project_root):
    """Попытаться получить блокировку.

    Возвращает:
    - True — блокировка получена, можно работать;
    - False — уже запущен другой экземпляр.
    """
    lock_path = get_lock_path(project_root)

    if os.path.exists(lock_path):
        pid = _read_pid(lock_path)
        if pid is not None and _is_process_alive(pid):
            return False
        # Старый lock от мёртвого процесса — удаляем
        _remove_lock(lock_path)

    # Создаём lock со своим PID
    try:
        with open(lock_path, 'w', encoding='utf-8') as f:
            f.write(str(os.getpid()))
    except OSError:
        # Не смогли создать lock — работаем без защиты
        return True

    atexit.register(_remove_lock, lock_path)
    return True
def release_lock(project_root):
    """Удалить lock-файл (если есть).

    Вызывается перед мягкой перезагрузкой (os.execv), чтобы новый
    образ процесса мог взять lock заново (PID при execv не меняется,
    и старый lock блокировал бы сам себя).
    """
    _remove_lock(get_lock_path(project_root))