"""
Git-операции слияния веток.

Содержит функции:
- check_working_tree_clean() — проверить чистоту рабочего дерева
- branch_exists() — проверить существование локальной ветки
- get_local_branches() — список локальных веток
- is_already_merged() — проверить, слита ли ветка в текущую
- get_merge_files() — список файлов, которых коснётся слияние
- git_merge() — выполнить слияние (--no-edit)
- get_conflict_files() — список конфликтных файлов после слияния
- git_merge_base() — хэш общего предка двух веток
"""

from core.git_ops._base import _git
from core.git_ops.status import git_status_porcelain

# Коды конфликтных состояний в git status --porcelain.
_CONFLICT_CODES = ('DD', 'AU', 'UD', 'UA', 'DU', 'AA', 'UU')


def _clean_path(path):
    """Нормализовать путь: снять кавычки и обратные слэши."""
    return path.strip().strip('"').replace('\\', '/')


def check_working_tree_clean(cwd=None):
    """Проверить, чисто ли рабочее дерево перед слиянием.

    Возвращает dict как git_status_porcelain() с дополнительным
    ключом 'clean': True — незакоммиченных изменений нет.
    """
    result = git_status_porcelain(cwd=cwd)
    if not result['success']:
        return result
    result['clean'] = not result['stdout'].strip()
    return result


def branch_exists(branch, cwd=None):
    """Проверить существование локальной ветки.

    Возвращает True, если refs/heads/<branch> разрешается.
    """
    result = _git(
        ['rev-parse', '--verify', '--quiet', f'refs/heads/{branch}'],
        cwd=cwd,
    )
    return result['returncode'] == 0


def get_local_branches(cwd=None):
    """Получить список локальных веток (без декораций).

    Возвращает dict с дополнительным ключом 'branches': list[str].
    """
    result = _git(['branch', '--format=%(refname:short)'], cwd=cwd)
    if not result['success']:
        return result
    branches = [
        line.strip()
        for line in result['stdout'].splitlines()
        if line.strip()
    ]
    result['branches'] = branches
    return result


def is_already_merged(branch, cwd=None):
    """Проверить, входит ли ветка уже в текущую (ничего сливать).

    Возвращает True, если branch — предок HEAD.
    """
    result = _git(
        ['merge-base', '--is-ancestor', branch, 'HEAD'],
        cwd=cwd,
    )
    return result['returncode'] == 0


def get_merge_files(branch, cwd=None):
    """Получить список файлов, которых коснётся слияние.

    Три точки: изменения ветки относительно точки слияния —
    ровно то, что принесёт merge, без правок текущей ветки.

    Возвращает dict с дополнительным ключом 'files': list[str].
    """
    result = _git(['diff', '--name-only', f'HEAD...{branch}'], cwd=cwd)
    if not result['success']:
        return result
    files = [
        _clean_path(line)
        for line in result['stdout'].splitlines()
        if line.strip()
    ]
    result['files'] = files
    return result


def git_merge(branch, cwd=None):
    """Выполнить слияние ветки в текущую (--no-edit: без редактора).

    При конфликте возвращает неуспех — конфликтный список
    отдельно достаёт get_conflict_files().
    """
    return _git(['merge', '--no-edit', branch], cwd=cwd)


def get_conflict_files(cwd=None):
    """Получить конфликтные файлы текущего незавершённого слияния.

    Возвращает dict с дополнительным ключом 'conflicts': список
    записей {'code': ..., 'path': ...}. Пустой список — конфликтов нет.
    """
    result = git_status_porcelain(cwd=cwd)
    if not result['success']:
        return result
    conflicts = []
    for line in result['stdout'].splitlines():
        if len(line) <= 3:
            continue
        code = line[:2]
        path = _clean_path(line[3:])
        if code in _CONFLICT_CODES:
            conflicts.append({'code': code, 'path': path})
    result['conflicts'] = conflicts
    return result


def git_merge_base(branch_a, branch_b, cwd=None):
    """
    Получить хэш ближайшего общего предка двух веток.

    Использует `git merge-base <branch_a> <branch_b>`.

    Возвращает:
    - строку-хэш — при успехе
    - None — если git недоступен, ветка не найдена или общего
      предка нет (несвязанные истории)
    """
    result = _git(['merge-base', branch_a, branch_b], cwd=cwd)
    if not result['success']:
        return None
    return result['stdout'].strip() or None
