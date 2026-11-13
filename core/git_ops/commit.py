# -*- coding: utf-8 -*-
"""
Git-операции создания коммита.

Содержит функцию:
- git_commit() — создать коммит (с add -A или выборочным add)
"""

from core.git_ops._base import _git


def git_commit(subject, body='', files=None, cwd=None):
    """
    Создать коммит.

    Параметры:
    - subject: заголовок коммита (первая строка, до 72 символов)
    - body: тело коммита (опционально, развёрнутое описание)
    - files: список файлов для выборочного коммита.
      Если None — коммитятся все изменения (git add -A).
      Если список — добавляются только указанные файлы (git add <файлы>).
    - cwd: рабочая директория

    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    # Добавляем изменения
    if files is None:
        add_result = _git(['add', '-A'], cwd=cwd)
        add_err = 'git add -A не удался: '
    else:
        if not files:
            return {
                'success': False,
                'stdout': '',
                'stderr': 'Список файлов пуст — нечего коммитить',
                'returncode': -1,
            }
        add_result = _git(['add', '--'] + list(files), cwd=cwd)
        add_err = 'git add не удался: '

    if not add_result['success']:
        return {
            'success': False,
            'stdout': add_result.get('stdout', ''),
            'stderr': add_err + add_result.get('stderr', ''),
            'returncode': add_result.get('returncode', -1),
        }

    # Коммит
    cmd = ['commit', '-m', subject]
    if body:
        cmd.extend(['-m', body])

    return _git(cmd, cwd=cwd)