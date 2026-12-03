"""Коммиты ветки: получение списка и разбор сообщений по CC.

- get_commits_in_branch() — коммиты ветки относительно базовой
  (master..branch), с разбором type/scope из subject;
- parse_commit_subject() — разбор строки subject на type/scope.

Сообщения без валидного префикса Conventional Commits не ломают
парсер: type и scope возвращаются как None.
"""

import re

from core.git_ops.branch import _git

# Типы из регламента коммитов проекта (Conventional Commits).
_KNOWN_TYPES = frozenset((
    'feat', 'fix', 'docs', 'chore', 'refactor', 'test',
    'style', 'perf', 'build', 'ci', 'revert', 'merge',
))

_CC_RE = re.compile(r'^(\w+)(?:\(([^)]*)\))?:\s')


def parse_commit_subject(subject):
    """Разобрать subject по Conventional Commits.

    Возвращает кортеж (type, scope): type — только из известного
    набора, scope — содержимое скобок или None. Неидеальное
    сообщение (нет префикса, неизвестный тип) даёт (None, None).
    """
    match = _CC_RE.match(subject or '')
    if not match:
        return None, None
    ctype = match.group(1).lower()
    if ctype not in _KNOWN_TYPES:
        return None, None
    return ctype, match.group(2) or None


def get_commits_in_branch(branch, cwd=None, base='master'):
    """Коммиты ветки, которых нет в базовой (master..branch).

    Возвращает список словарей от новых к старым:
    {'hash', 'subject', 'type', 'scope'}. type/scope разобраны
    по Conventional Commits; для сообщений без префикса — None.
    При недоступности git или ветки возвращает пустой список.
    """
    if not _git(
        ['rev-parse', '--verify', '--quiet', branch], cwd=cwd
    )['success']:
        return []
    res = _git(['log', '--format=%H%x1f%s', base + '..' + branch], cwd=cwd)
    if not res['success']:
        return []
    commits = []
    for line in res['stdout'].splitlines():
        if not line.strip():
            continue
        parts = line.split('\x1f', 1)
        if len(parts) != 2:
            continue
        hash_, subject = parts
        ctype, scope = parse_commit_subject(subject)
        commits.append({
            'hash': hash_,
            'subject': subject,
            'type': ctype,
            'scope': scope,
        })
    return commits

def get_files_in_branch(branch, cwd=None, base='master'):
    """Изменённые файлы ветки относительно точки ответвления.

    Точка ответвления — merge-base с базовой веткой (по умолчанию
    master). Возвращает список путей: diff --name-only от
    merge-base к вершине ветки. При недоступности git, ветки или
    базовой ветки возвращает пустой список.
    """
    if not _git(
        ['rev-parse', '--verify', '--quiet', branch], cwd=cwd
    )['success']:
        return []
    res = _git(['diff', '--name-only', base + '...' + branch], cwd=cwd)
    if not res['success']:
        return []
    return [line for line in res['stdout'].splitlines() if line.strip()]
