# -*- coding: utf-8 -*-
"""Тонкая обёртка над ui/git/git_tab.py.

Рефакторинг 2026-10-17. Раньше здесь был весь код вкладки «Git»
(~1015 строк). Теперь он разобран по модулям в ui/git/:

    ui/git/
    ├── git_tab.py          — build_git_tab (сборка)
    ├── git_toolbar.py      — тулбар Статус/Лог/Диф/Архив/N
    ├── git_commit_panel.py — панель коммита
    ├── git_output.py       — область вывода
    ├── git_ops_actions.py  — git-операции
    ├── git_archive.py      — архивация
    ├── git_commit.py       — генерация + коммит + тесты
    └── git_commit_dialog.py — диалог выбора файлов

Этот файл сохранён, чтобы ui/gui.py не менялся:
    from ui.git_tab import build_git_tab
"""

from ui.git.git_tab import build_git_tab  # noqa: F401