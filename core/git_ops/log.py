# -*- coding: utf-8 -*-
"""
Git-операции чтения истории и ревизий.

Содержит функции:
- get_last_commit_message() — сообщение последнего коммита
- amend_commit_message() — изменить сообщение последнего коммита
- git_log() — последние N коммитов
- git_head_hash() — хеш HEAD
- git_ls_files() — список трекаемых файлов
- git_show_file() — содержимое файла в ревизии
- git_commit_files() — файлы, изменённые в коммите
"""

from core.git_ops._base import _git
from core.git_ops.status import has_commits


def get_last_commit_message(cwd=None):
    """
    Получить сообщение последнего коммита.

    Возвращает:
    - строку с сообщением — при успехе
    - None — если коммитов нет или ошибка
    """
    if not has_commits(cwd=cwd):
        return None
    result = _git(
        ['log', '-1', '--pretty=%B'],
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

    cmd = ['commit', '--amend', '-m', header]
    if body:
        cmd.extend(['-m', body])

    result = _git(cmd, cwd=cwd)
    return result


def git_log(n=10, cwd=None):
    """
    Получить последние N коммитов.

    Параметры:
    - n: количество коммитов
    - cwd: рабочая директория

    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    return _git(['log', f'-{n}', '--oneline'], cwd=cwd)


def git_head_hash(cwd=None):
    """Хеш HEAD (полный SHA-1). None при ошибке/пустом репозитории."""
    result = _git(['rev-parse', 'HEAD'], cwd=cwd)
    if not result.get('success'):
        return None
    out = (result.get('stdout') or '').strip()
    return out or None


def git_ls_files(cwd=None):
    """Список трекаемых git файлов (git ls-files).

    Возвращает list[str] относительных путей (через '/'),
    [] при ошибке или пустом репозитории.
    """
    result = _git(['ls-files'], cwd=cwd)
    if not result.get('success'):
        return []
    out = result.get('stdout') or ''
    files = []
    for line in out.splitlines():
        path = line.strip().strip('"').replace('\\', '/')
        if path:
            files.append(path)
    return files


def git_show_file(rev, path, cwd=None):
    """Содержимое файла path в ревизии rev.

    git show <rev>:<path>.
    Возвращает dict от run_command с дополнительным ключом
    'content': str | None — декодированный текст (None при ошибке
    или бинарном файле).
    """
    result = _git(['show', f'{rev}:{path}'], cwd=cwd)
    if result.get('success'):
        result['content'] = result.get('stdout')
    else:
        result['content'] = None
    return result


def git_commit_files(rev, cwd=None):
    """Список файлов, изменённых в коммите rev.

    git show --name-only --pretty=format:<rev>.
    Возвращает list[str] относительных путей (через '/'),
    [] при ошибке или пустом коммите.
    """
    result = _git(
        ['show', '--name-only', '--pretty=format:', rev],
        cwd=cwd,
    )
    if not result.get('success'):
        return []
    out = result.get('stdout') or ''
    files = []
    for line in out.splitlines():
        path = line.strip().strip('"').replace('\\', '/')
        if path:
            files.append(path)
    return files