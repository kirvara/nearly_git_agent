"""
Git-операции чтения состояния рабочего дерева.

Содержит функции:
- has_commits() — проверить, есть ли коммиты в репозитории
- git_status() — получить git status (краткий формат)
- git_status_porcelain() — git status --porcelain (для парсинга путей)
- git_diff() — получить текущие изменения
- detect_scope() — определить область коммита по изменённым файлам

- changed_files_between() — файлы, изменившиеся между двумя ревизиями
- touches_program_sources() — затронуты ли исходники программы
"""

from core.git_ops._base import _git


def has_commits(cwd=None):
    """
    Проверить, есть ли хотя бы один коммит в репозитории.

    Возвращает:
    - True — если коммиты есть
    - False — если нет (или не git-репозиторий)
    """
    result = _git(
        ['rev-parse', '--verify', 'HEAD'],
        cwd=cwd
    )
    return result['success']


def git_status(cwd=None):
    """
    Получить git status (краткий формат).

    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    return _git(['status', '--short'], cwd=cwd)


def git_status_porcelain(cwd=None):
    """git status --porcelain с отключённым quotepath.

    Используется там, где пути парсятся вручную (диалог выбора
    файлов). При core.quotepath=false кириллица приходит как есть,
    без \\320\\277...
    """
    return _git(['status', '--porcelain'], cwd=cwd)


def git_diff(cwd=None):
    """
    Получить текущие изменения (git diff).

    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    return _git(['diff'], cwd=cwd)


def detect_scope(cwd=None):
    """
    Определить область коммита по изменённым файлам.
    Правила (первое совпадение по списку изменённых путей):
    - ui/*           → gui
    - core/agent.py  → agent
    - core/git_ops/ → git
    - core/file_ops.py → files
    - core/shell_ops.py → shell
    - core/*         → core
    - tests/*        → tests
    - *.bat          → bat
    - *.md           → docs

    Возвращает:
    - строку с областью или '' (пусто), если определить не удалось
    """
    result = _git(['status', '--porcelain'], cwd=cwd)
    if not result['success']:
        return ''

    paths = []
    for line in result['stdout'].splitlines():
        # Формат: ' M path' или '?? path' и т.п.
        if len(line) > 3:
            path = line[3:].strip()
            # Убираем кавычки, если путь в кавычках (git так делает для не-ASCII)
            path = path.strip('"')
            paths.append(path.replace('\\', '/'))

    if not paths:
        return ''

    rules = [
        ('ui/', 'gui'),
        ('core/agent.py', 'agent'),
        ('core/git_ops/', 'git'),      # было: ('core/git_ops.py', 'git')
        ('core/file_ops.py', 'files'),
        ('core/shell_ops.py', 'shell'),
        ('core/', 'core'),
        ('tests/', 'tests'),
        ('.bat', 'bat'),
        ('.md', 'docs'),
    ]

    for prefix, scope in rules:
        for p in paths:
            if prefix.endswith('/'):
                if p.startswith(prefix):
                    return scope
            elif prefix.startswith('.'):
                if p.endswith(prefix):
                    return scope
            else:
                if p == prefix:
                    return scope

    return ''


def changed_files_between(rev_from, rev_to, cwd=None):
    """
    Список файлов, изменившихся между двумя ревизиями.

    git diff --name-only rev_from rev_to — результат операции
    (merge, pull, switch), а не грязь рабочей копии.

    Возвращает:
    - list[str] относительных путей (через '/'), [] при ошибке
    """
    result = _git(['diff', '--name-only', rev_from, rev_to], cwd=cwd)
    if not result['success']:
        return []
    files = []
    for line in (result['stdout'] or '').splitlines():
        path = line.strip().strip('"').replace('\\', '/')
        if path:
            files.append(path)
    return files


def touches_program_sources(paths):
    """
    Затрагивает ли список путей исходники самой программы.

    Исходники: ui/*, core/*, main.py. Их изменения требуют
    перезапуска приложения.

    Возвращает:
    - True/False
    """
    return any(
        p.startswith('ui/') or p.startswith('core/') or p == 'main.py'
        for p in paths
    )
