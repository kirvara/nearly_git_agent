"""Вкладка «Git»: сборка из модулей пакета ui/git/.

Рефакторинг 2026-10-17. Раньше весь файл был ~1015 строк,
теперь — тонкая сборка:

- git_toolbar.build_toolbar       — тулбар Статус/Лог/Диф/Архив/N;
- git_commit_panel.build_commit_panel — панель коммита;
- git_output.build_output_area    — область вывода.

Использование из ui/gui.py:

    from ui.git_tab import build_git_tab
    ...
    self.tab_git = tk.Frame(self.notebook, bg='#ecf0f1')
    self.notebook.add(self.tab_git, text='Git')
    build_git_tab(self)
"""


from ui.git.git_branch_indicator import start_branch_watcher
from ui.git.git_commit_panel import build_commit_panel
from ui.git.git_output import build_output_area, clear_git_output
from ui.git.git_toolbar import build_toolbar
from ui.text_helpers import attach_context_menu, attach_copy_select_bindings


def build_git_tab(gui):
    """Построить вкладку «Git» внутри gui.tab_git.

    Порядок сборка:
    1. Тулбар (Статус/Лог/Диф/Архив + статус).
    2. Панель коммита (Тип/Область/Заголовок/Тело + тесты).
    3. Область вывода + контекстное меню.
    4. Фоновая сверка ветки с реальностью.
    """
    build_toolbar(gui)
    build_commit_panel(gui)
    build_output_area(gui)

    attach_context_menu(
        gui.git_output,
        gui.root,
        clear_callback=lambda: clear_git_output(gui)
    )
    attach_copy_select_bindings(gui.git_output, gui.root)

    # Фоновая сверка ветки с реальностью: догоняет внешние
    # изменения (PowerShell и т. п.), внутренние события
    # обновляют лейбл сами, без таймера.
    start_branch_watcher(gui)
