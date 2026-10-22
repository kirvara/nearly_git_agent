"""Перезапуск процесса (os.execv с fallback на subprocess.Popen).

os.execv заменяет текущий процесс новым — на Windows с Tkinter иногда
это оставляет «висящие» хэндлы. Поэтому есть fallback restart_via_popen:
запустить новый процесс отдельно и выйти из старого.

Функции возвращают NoReturn (не возвращают управление).
"""

from __future__ import annotations

import os
import subprocess
import sys
from typing import NoReturn


def _build_argv(extra_args: list[str] | None) -> list[str]:
    """Собрать argv: [executable] + (extra_args или sys.argv)."""
    tail = list(extra_args) if extra_args is not None else list(sys.argv)
    return [sys.executable] + tail


def restart(extra_args: list[str] | None = None) -> NoReturn:
    """Перезапустить процесс через os.execv.

    extra_args — аргументы после executable; по умолчанию sys.argv.
    ВНИМАНИЕ: не возвращает управление — процесс заменяется.
    """
    argv = _build_argv(extra_args)
    os.execv(sys.executable, argv)
    # Если os.execv вернулся (не должен) — выходим с ошибкой.
    raise SystemExit("os.execv неожиданно вернул управление")


def restart_via_popen(extra_args: list[str] | None = None) -> NoReturn:
    """Fallback: запустить новый процесс и выйти из текущего."""
    argv = _build_argv(extra_args)
    subprocess.Popen(argv, close_fds=True)
    sys.exit(0)