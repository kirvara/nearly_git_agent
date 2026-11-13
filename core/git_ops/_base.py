# -*- coding: utf-8 -*-
"""
Базовая инфраструктура git-операций для NearlyGitAgent.

Содержит общий префикс git-вызовов и функцию _git(), которая
используется всеми модулями пакета (status, log, branch, commit).

Модуль приватный (подчёркивание в имени): не входит в публичный
API пакета и не реэкспортируется через core/git_ops/__init__.py.
"""

from core.shell_ops import run_command


# Общий префикс для всех git-вызовов: отключаем экранирование
# не-ASCII путей (кириллица приходит как есть, без \320\277...).
GIT_PREFIX = ['git', '-c', 'core.quotepath=false']


def _git(args, cwd=None):
    """git с отключённым экранированием не-ASCII путей.

    core.quotepath=false → status/ls-files/show отдают кириллицу
    как есть, без \\320\\277... Это нужно и для чтения (парсинг
    status в диалоге файлов, ls-files, commit_files), и для записи
    (git add <путь> с кириллицей).
    """
    return run_command(GIT_PREFIX + list(args), cwd=cwd)


def run_git_args(args_list, cwd=None):
    """Запустить git с готовым списком аргументов (через run_command)."""
    return _git(args_list, cwd=cwd)