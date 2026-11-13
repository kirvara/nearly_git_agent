# -*- coding: utf-8 -*-
"""
Git-операции работы с ветками.

Содержит функции:
- git_current_branch() — имя текущей ветки
- git_branch_list() — список локальных веток
- git_branch_create() — создать ветку
- git_branch_switch() — переключиться на ветку
"""

from core.git_ops._base import _git


def git_current_branch(cwd=None):
    """
    Получить имя текущей ветки.

    Использует `git rev-parse --abbrev-ref HEAD`.

    Возвращает:
    - строку с именем ветки — при успехе
    - None — если git недоступен, не репозиторий или detached HEAD
      (в detached HEAD git отдаёт "HEAD")
    """
    result = _git(
        ['rev-parse', '--abbrev-ref', 'HEAD'],
        cwd=cwd
    )
    if not result['success']:
        return None
    branch = result['stdout'].strip()
    if not branch or branch == 'HEAD':
        return None
    return branch


def git_branch_list(cwd=None):
    """
    Получить список локальных веток.

    Использует `git branch --format=%(refname:short)|%(HEAD)`.

    Возвращает:
    - list[dict] с ключами 'name' и 'is_current' — при успехе
    - [] — если git недоступен, не репозиторий или ошибка
    """
    result = _git(
        ['branch', '--format=%(refname:short)|%(HEAD)'],
        cwd=cwd
    )
    if not result['success']:
        return []
    branches = []
    for line in result['stdout'].splitlines():
        line = line.strip()
        if not line:
            continue
        name, _, head = line.partition('|')
        branches.append({
            'name': name,
            'is_current': head == '*',
        })
    return branches


def git_branch_create(name, cwd=None):
    """
    Создать новую локальную ветку (без переключения на неё).

    Использует `git branch <name>`.

    Параметры:
    - name: имя новой ветки
    - cwd: рабочая директория

    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    return _git(['branch', name], cwd=cwd)


def git_branch_switch(name, cwd=None):
    """
    Переключиться на существующую локальную ветку.

    Использует `git checkout <name>`.

    Параметры:
    - name: имя ветки для переключения
    - cwd: рабочая директория

    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    return _git(['checkout', name], cwd=cwd)