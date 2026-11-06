# -*- coding: utf-8 -*-
"""
Модуль git-операций для NearlyGitAgent.

Предоставляет функции:
- has_commits() — проверить, есть ли коммиты в репозитории
- get_last_commit_message() — получить сообщение последнего коммита
- amend_commit_message() — изменить сообщение последнего коммита
- git_status() — получить git status
- git_status_porcelain() — git status --porcelain (для парсинга путей)
- git_log() — получить последние коммиты
- git_diff() — получить текущие изменения
- git_commit() — создать коммит
- detect_scope() — определить область коммита по изменённым файлам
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


def git_diff(cwd=None):
    """
    Получить текущие изменения (git diff).
    
    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    return _git(['diff'], cwd=cwd)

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

def git_head_hash(cwd=None):
    """Хеш HEAD (полный SHA-1). None при ошибке/пустом репозитории."""
    result = _git(['rev-parse', 'HEAD'], cwd=cwd)
    if not result.get('success'):
        return None
    out = (result.get('stdout') or '').strip()
    return out or None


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


def detect_scope(cwd=None):
    """
    Определить область коммита по изменённым файлам.

    Правила (первое совпадение по списку изменённых путей):
    - ui/*           → gui
    - core/agent.py  → agent
    - core/git_ops.py→ git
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
        ('core/git_ops.py', 'git'),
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


def run_git_args(args_list, cwd=None):
    """Запустить git с готовым списком аргументов (через run_command)."""
    return _git(args_list, cwd=cwd)