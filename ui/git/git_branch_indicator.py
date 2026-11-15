# -*- coding: utf-8 -*-
"""Индикатор текущей ветки в тулбаре вкладки «Git».

Вынесено отдельно, чтобы индикатор могли обновлять разные места:
- сборка вкладки «Git» (build_toolbar);
- будущая вкладка «Ветки» — после create/switch;
- будущая вкладка «Репозитории» — при смене активного репо.

Не путать с будущим ui/git/git_branches.py (диалоги create/switch)
и с будущей вкладкой «Ветки» (граф веток).
"""

from core.git_ops import git_current_branch


def refresh_branch_label(gui, cwd=None):
    """Обновить лейбл текущей ветки в тулбаре.

    Параметры:
    - gui: объект приложения (нужен gui.git_branch_label);
    - cwd: рабочая директория репозитория. Если None — берётся
      текущий проект (gui.agent.cwd / gui.project_root), а НЕ
      os.getcwd() процесса: NGA может быть запущен из своей папки,
      и тогда ветка бралась бы из NGA, а не из проекта.

    Читает ветку синхронно: git rev-parse — быстрое чтение .git/HEAD.
    Если лейбла ещё нет (вкладка не собрана) — тихо выходит.
    """
    label = getattr(gui, 'git_branch_label', None)
    if label is None:
        return

    if cwd is None:
        # Единый источник правды — активный проект NGA.
        # gui.project_root выставляется в gui.py как Path(agent.cwd) или Path.cwd().
        # Приоритет: agent.cwd (строка) -> project_root (Path) -> None.
        agent = getattr(gui, 'agent', None)
        agent_cwd = getattr(agent, 'cwd', None) if agent else None
        project_root = getattr(gui, 'project_root', None)
        cwd = agent_cwd or (str(project_root) if project_root else None)

    branch = git_current_branch(cwd=cwd)
    label.config(text=f'Ветка: {branch}' if branch else 'Ветка: —')