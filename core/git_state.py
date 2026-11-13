# -*- coding: utf-8 -*-
"""
Состояние git-репозитория для диагностики перед коммитом.

Модуль отвечает на вопросы о состоянии репозитория, которые нужны
для предупреждений в панели Git (Вариант B):
- есть ли изменения для коммита (has_changes);
- находится ли HEAD в detached-состоянии (is_detached_head);
- идёт ли сейчас merge/rebase/cherry-pick/revert/am/bisect
  (in_progress_operation);
- есть ли конфликтные файлы (conflicted_files).

Функции возвращают простые значения (bool, str | None, list[str]),
а не dict от run_command: это не «выполнить git», а «ответить
на вопрос о состоянии». Внутри используется run_command из
core.shell_ops — как в core.git_ops.

Не принимает решений «блокировать/предупредить» — это дело
вызывающего кода (панель Git, commit_helper).
"""
import os

from core.shell_ops import run_command


# Служебные пути, которые не считаем «изменениями» для коммита.
# Сейчас пусто: фильтрация служебных NGA — отдельная задача
# (nga.lock, vault/ в игнорах дерева), сюда не тащим.
_NOISE_PATHS = frozenset()


def _git(args, cwd=None):
    """Запустить git с аргументами. Возвращает dict от run_command."""
    return run_command(['git'] + list(args), cwd=cwd)


def is_detached_head(cwd=None):
    """True, если HEAD отсоединён (detached HEAD).

    `git symbolic-ref -q HEAD` успешен только когда HEAD указывает
    на ветку. Ненулевой код → detached (или не репозиторий).
    Отличить «не репозиторий» от detached можно через has_commits,
    если нужно; сама функция отвечает только за detached.
    """
    result = _git(['symbolic-ref', '-q', 'HEAD'], cwd=cwd)
    return not result.get('success')

def in_progress_operation(cwd=None):
    """Название незавершённой git-операции или None.

    Возвращает одно из: 'merge', 'rebase', 'cherry-pick',
    'revert', 'am', 'bisect' — или None, если ничего не идёт.

    Определяется по маркерам в .git/. `git rev-parse --git-path <file>`
    даёт корректный путь (в т.ч. для worktree), поэтому используем его,
    а не ручную склейку .git/<file>. Существование проверяем через
    os.path.exists — Windows-независимо и без cmd /c.
    """
    markers = [
        ('MERGE_HEAD', 'merge'),
        ('rebase-merge', 'rebase'),
        ('rebase-apply', 'rebase'),
        ('CHERRY_PICK_HEAD', 'cherry-pick'),
        ('REVERT_HEAD', 'revert'),
        ('BISECT_LOG', 'bisect'),
    ]
    base = cwd or os.getcwd()
    for marker, name in markers:
        path_result = _git(['rev-parse', '--git-path', marker], cwd=cwd)
        if not path_result.get('success'):
            continue
        path = (path_result.get('stdout') or '').strip()
        if not path:
            continue
        # --git-path отдаёт путь либо абсолютный, либо относительно cwd.
        full = path if os.path.isabs(path) else os.path.join(base, path)
        if os.path.exists(full):
            return name
    return None


def conflicted_files(cwd=None):
    """Список путей с конфликтами слияния.

    `git ls-files -u` печатает по строке на каждую стадию
    (1=base, 2=ours, 3=theirs). Берём уникальные пути.
    Возвращает list[str] (через '/'), [] — если конфликтов нет
    или не репозиторий.
    """
    result = _git(['ls-files', '-u'], cwd=cwd)
    if not result.get('success'):
        return []
    paths = []
    seen = set()
    for line in (result.get('stdout') or '').splitlines():
        # Формат: '<mode> <sha> <stage>\t<path>'
        if '\t' not in line:
            continue
        path = line.split('\t', 1)[1].strip().strip('"')
        path = path.replace('\\', '/')
        if path and path not in seen:
            seen.add(path)
            paths.append(path)
    return paths


def has_changes(cwd=None):
    """True, если есть что коммитить.

    Считаем изменениями: modified/staged/untracked, кроме путей
    из _NOISE_PATHS. `git status --porcelain` в коротком формате.
    """
    result = _git(['status', '--porcelain'], cwd=cwd)
    if not result.get('success'):
        return False
    for line in (result.get('stdout') or '').splitlines():
        if len(line) < 4:
            continue
        path = line[3:].strip().strip('"').replace('\\', '/')
        if path and path not in _NOISE_PATHS:
            return True
    return False