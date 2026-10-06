# -*- coding: utf-8 -*-
"""
Модуль git-операций для NearlyGitAgent.

Предоставляет функции:
- has_commits() — проверить, есть ли коммиты в репозитории
- get_last_commit_message() — получить сообщение последнего коммита
- amend_commit_message() — изменить сообщение последнего коммита
- git_status() — получить git status
- git_log() — получить последние коммиты
- git_diff() — получить текущие изменения
"""

from core.shell_ops import run_command


def has_commits(cwd=None):
    """
    Проверить, есть ли хотя бы один коммит в репозитории.
    
    Возвращает:
    - True — если коммиты есть
    - False — если нет (или не git-репозиторий)
    """
    result = run_command(
        ['git', 'rev-parse', '--verify', 'HEAD'],
        cwd=cwd
    )
    return result['success']


def get_last_commit_message(cwd=None):
    """
    Получить сообщение последнего коммита.
    
    Возвращает:
    - строку с сообщением — при успехе
    - None — если коммитов нет или ошибка
    """
    if not has_commits(cwd=cwd):
        return None
    result = run_command(
        ['git', 'log', '-1', '--pretty=%B'],
        cwd=cwd
    )
    if result['success']:
        return result['stdout'].strip()
    return None


def amend_commit_message(new_message, cwd=None):
    """
    Изменить сообщение последнего коммита.
    
    Работает только с последним коммитом.
    Файлы коммита не меняются — только сообщение.
    
    Параметры:
    - new_message: новое сообщение (заголовок + тело)
    - cwd: рабочая директория
    
    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    if not has_commits(cwd=cwd):
        return {
            'success': False,
            'stdout': '',
            'stderr': 'Нет коммитов для изменения',
            'returncode': -1
        }

    # Разделяем на строки: первая — заголовок, остальные — тело
    lines = new_message.strip().split('\n')
    header = lines[0].strip() if lines else ''
    body = '\n'.join(lines[1:]).strip() if len(lines) > 1 else ''

    cmd = ['git', 'commit', '--amend', '-m', header]
    if body:
        cmd.extend(['-m', body])

    result = run_command(cmd, cwd=cwd)
    return result


def git_status(cwd=None):
    """
    Получить git status (краткий формат).
    
    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    return run_command(['git', 'status', '--short'], cwd=cwd)


def git_log(n=10, cwd=None):
    """
    Получить последние N коммитов.
    
    Параметры:
    - n: количество коммитов
    - cwd: рабочая директория
    
    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    return run_command(['git', 'log', f'-{n}', '--oneline'], cwd=cwd)


def git_diff(cwd=None):
    """
    Получить текущие изменения (git diff).
    
    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    return run_command(['git', 'diff'], cwd=cwd)