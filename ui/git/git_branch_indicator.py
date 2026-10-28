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
    - cwd: рабочая директория репозитория. None — текущий репозиторий.
      Параметр нужен на будущее для вкладки «Репозитории».

    Читает ветку синхронно: git rev-parse — быстрое чтение .git/HEAD.
    Если лейбла ещё нет (вкладка не собрана) — тихо выходит.
    """
    label = getattr(gui, 'git_branch_label', None)
    if label is None:
        return
    branch = git_current_branch(cwd=cwd)
    label.config(text=f'Ветка: {branch}' if branch else 'Ветка: —')