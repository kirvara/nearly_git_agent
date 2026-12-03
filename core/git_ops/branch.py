"""
Git-операции работы с ветками.

Содержит функции:
- git_current_branch() — имя текущей ветки
- git_branch_list() — список локальных веток
- git_branch_create() — создать ветку и переключиться на неё
- git_branch_switch() — переключиться на ветку
- git_branch_origin() — точка ветвления текущей ветки на базовой
- get_all_branches() — полный список веток репозитория
- get_branch_origin() — родительская ветка по минимальной дистанции
"""

from core.git_ops._base import _git
from core.git_ops.merge import git_merge_base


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
    Создать новую локальную ветку и сразу переключиться на неё.

    Использует `git switch -c <name>`: ветка не только создаётся,
    но и становится текущей. Диалог создания (ask_branch_name)
    после успеха уже вызывает refresh_branch_label — и теперь
    индикатор сразу показывает новое имя ветки.

    Параметры:
    - name: имя новой ветки
    - cwd: рабочая директория

    Возвращает:
    - dict с ключами: 'success', 'stdout', 'stderr', 'returncode'
    """
    return _git(['switch', '-c', name], cwd=cwd)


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

def git_branch_origin(cwd=None, candidates=('master', 'main', 'develop')):
    """
    Найти точку ветвления текущей ветки на базовой.

    Базовая ветка ищется среди локальных по списку кандидатов
    в порядке приоритета: первый присутствующий кандидат, не
    равный текущей ветке, для которого существует общий предок,
    и считается базой.

    Параметы:
    - cwd: рабочая директория
    - candidates: имена веток-кандидатов в порядке приоритета

    Возвращает:
    - dict с ключами 'base' и 'hash' — при успехе
    - None — если не репозиторий, detached HEAD, подходящих
      кандидатов нет или общего предка нет
    """
    current = git_current_branch(cwd=cwd)
    if not current:
        return None
    local = {b['name'] for b in git_branch_list(cwd=cwd)}
    for base in candidates:
        if base == current or base not in local:
            continue
        base_hash = git_merge_base(base, current, cwd=cwd)
        if base_hash:
            return {'base': base, 'hash': base_hash}
    return None

def get_all_branches(cwd=None):
    """
    Получить полный список веток репозитория по пути проекта.

    Использует `git branch -a --format=%(refname)|%(HEAD)`:
    включает локальные ветки (refs/heads/...) и ветки удалённых
    репозиториев (refs/remotes/..., например origin/master).
    Служебный указатель вида origin/HEAD в список не попадает.

    Возвращает:
    - list[dict] с ключами 'name', 'is_current', 'is_remote'
      — при успехе
    - [] — если git недоступен, не репозиторий или ошибка
    """
    result = _git(
        ['branch', '-a', '--format=%(refname)|%(HEAD)'],
        cwd=cwd
    )
    if not result['success']:
        return []
    branches = []
    for line in result['stdout'].splitlines():
        line = line.strip()
        if not line:
            continue
        ref, _, head = line.partition('|')
        if ref.startswith('refs/heads/'):
            name = ref[len('refs/heads/'):]
            is_remote = False
        elif ref.startswith('refs/remotes/'):
            name = ref[len('refs/remotes/'):]
            is_remote = True
        else:
            continue
        if name.endswith('/HEAD'):
            continue
        branches.append({
            'name': name,
            'is_current': head == '*',
            'is_remote': is_remote,
        })
    return branches

def get_branch_origin(branch, cwd=None, fallback='master'):
    """
    Определить родительскую ветку по минимальной дистанции merge-base.

    Перебирает локальные ветки (кроме самой branch) и среди предков
    branch (merge-base совпадает с вершиной кандидата) выбирает
    ближайший — точку, от которой branch ответвилась последней.
    Дистанция считается через `git rev-list --count base..branch`.

    Параметры:
    - branch: имя ветки, для которой ищется родитель
    - cwd: рабочая директория
    - fallback: имя, возвращаемое, если предков-кандидатов нет

    Возвращает:
    - имя родительской ветки — при успехе
    - fallback — если ветка существует, но предков-кандидатов нет
    - None — если branch не существует или git недоступен
    """
    result = _git(['rev-parse', '--verify', '--quiet', branch], cwd=cwd)
    if not result['success']:
        return None
    candidates = sorted(
        b['name'] for b in get_all_branches(cwd=cwd)
        if not b['is_remote'] and b['name'] != branch
    )
    best_name = None
    best_dist = None
    for cand in candidates:
        base = git_merge_base(branch, cand, cwd=cwd)
        if not base:
            continue
        cand_res = _git(
            ['rev-parse', '--verify', '--quiet', cand], cwd=cwd
        )
        if not cand_res['success']:
            continue
        if cand_res['stdout'].strip() != base:
            # Кандидат не предок branch — родителем быть не может.
            continue
        dist_out = _git(
            ['rev-list', '--count', base + '..' + branch], cwd=cwd
        )
        if not dist_out['success']:
            continue
        dist = int(dist_out['stdout'].strip())
        if best_dist is None or dist < best_dist:
            best_name, best_dist = cand, dist
    if best_name is not None:
        return best_name
    return fallback
