"""Индикатор текущей ветки в тулбаре вкладки «Git».

Почему таймер, а не только события. Обновление «по событию»
(после create/switch в диалогах) покрывает только внутренние
действия NGA. Ветку меняют и снаружи — PowerShell, другие
инструменты, — и каждый такой сценарий обнаруживал очередную
дыру событийного подхода (см. fde1638, bugfix/git-status-bar).
Периодическая сверка смотрит на факт: git rev-parse раз в
несколько секунд, имя не менялось — лейбл не трогаем вовсе.

Что здесь:
- refresh_branch_label — явное обновление (диалоги, смена проекта);
- start_branch_watcher — фоновый цикл after(), догоняющий внешние
  изменения. Один на приложение, без диалогов и логов при ошибках:
  не репозиторий / git недоступен — тихо показывает «Ветка: —».
"""

from core.git_ops import git_current_branch

# Последнее показанное состояние: имя ветки и репозиторий.
# cwd храним, чтобы при смене проекта обновить лейбл даже если
# имя ветки в новом репозитории совпало со старым.
_shown = {'branch': None, 'cwd': None}

# Интервал фоновой сверки, мс. rev-parse читает .git/HEAD —
# это дёшево, но чаще, чем раз в 3 секунды, незачем.
WATCH_INTERVAL_MS = 3000


def _resolve_cwd(gui):
    """Рабочая директория активного проекта (не os.getcwd() процесса).

    Приоритет: agent.cwd (строка) -> project_root (Path) -> None.
    """
    agent = getattr(gui, 'agent', None)
    agent_cwd = getattr(agent, 'cwd', None) if agent else None
    project_root = getattr(gui, 'project_root', None)
    return agent_cwd or (str(project_root) if project_root else None)


def _apply_label(gui, branch):
    """Показать ветку и запомнить показанное состояние."""
    label = getattr(gui, 'git_branch_label', None)
    if label is not None:
        label.config(text=f'Ветка: {branch}' if branch else 'Ветка: —')
    _shown['branch'] = branch
    _shown['cwd'] = _resolve_cwd(gui)


def refresh_branch_label(gui, cwd=None):
    """Обновить лейбл текущей ветки (явный вызов).

    Параметры:
    - gui: объект приложения;
    - cwd: рабочая директория репозитория. None — активный проект.

    Если лейбла ещё нет (вкладка не собрана) — тихо выходит.
    """
    label = getattr(gui, 'git_branch_label', None)
    if label is None:
        return
    if cwd is None:
        cwd = _resolve_cwd(gui)
    _apply_label(gui, git_current_branch(cwd=cwd))


def start_branch_watcher(gui, interval_ms=WATCH_INTERVAL_MS):
    """Запустить фоновую сверку ветки с реальностью.

    Один цикл на всё приложение: раз в interval_ms читает текущую
    ветку активного проекта и обновляет лейбл, только если имя
    ветки или репозиторий изменились с прошлого показа. Вызвать
    один раз после сборки тулбара Git. При уничтожении окна цикл
    умирает вместе с Tk-интерпретатором — отдельной отмены не нужно.
    """

    def tick():
        cwd = _resolve_cwd(gui)
        branch = git_current_branch(cwd=cwd)
        if branch != _shown['branch'] or cwd != _shown['cwd']:
            _apply_label(gui, branch)
        gui.root.after(interval_ms, tick)

    gui.root.after(interval_ms, tick)
