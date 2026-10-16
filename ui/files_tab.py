# -*- coding: utf-8 -*-
"""Вкладка «Файлы» для NearlyGitAgent GUI.

Использование из ui/gui.py:

    from ui.files_tab import build_files_tab
    ...
    self.tab_files = tk.Frame(self.notebook, bg='#ecf0f1')
    self.notebook.add(self.tab_files, text='Файлы')
    build_files_tab(self)

Логика ФС — в core/files.py (FileSystemExplorer).
Дерево — в ui/files_tree.py (FilesTree).
Верхняя панель — в ui/files_toolbar.py (FilesToolbar).
Превью — в ui/editor/preview.py (PreviewPanel).

Вкладка только собирает: тулбар + дерево + превью + меню.

Поведение:
- клик по папке → очистить правую панель и показать подсказку,
- клик по файлу → показать содержимое справа,
- двойной клик по папке → раскрыть/свернуть,
- контекстное меню: Показать / Открыть в системе (серый) /
  Копировать путь / Обновить.

Кнопка [✎ Редактор] активна только при выделенном файле.
Клик по ней открывает выделенный файл во вкладке «Редактор».
"""

import os
import tkinter as tk
from tkinter import messagebox

from core.files import FileSystemExplorer

from ui.files_toolbar import FilesToolbar
from ui.files_tree import FilesTree
from ui.editor.preview import PreviewPanel


# ---------------------------------------------------------------------------
# Публичная функция
# ---------------------------------------------------------------------------

def build_files_tab(gui):
    """Построить вкладку «Файлы» внутри gui.tab_files."""
    tab = gui.tab_files

    # Корень проекта — из агента; fallback на текущую директорию процесса,
    # если агент создан без cwd (например, в тестах).
    project_root = gui.agent.cwd or os.getcwd()

    # Один Explorer на вкладку. Кэш внутри — по mtime директорий.
    explorer = FileSystemExplorer(project_root)

    # ==================== Верхняя панель (тулбар) ====================
    toolbar = FilesToolbar(
        tab, gui,
        on_refresh=lambda: files_tree.refresh(),
        on_show=lambda: _show_selected(gui),
        on_copy_path=lambda: _copy_selected_path(gui),
        on_editor_toggle=lambda: _open_in_editor(gui),
    )
    toolbar.frame.pack(fill=tk.X)

    # ==================== Панель дерево / превью ====================
    paned = tk.PanedWindow(tab, orient=tk.HORIZONTAL, bg='#ecf0f1',
                           sashwidth=4, sashrelief=tk.RAISED)
    paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

    # --- Правая часть: превью ---
    preview_panel = PreviewPanel(paned, root=gui.root)

    # --- Callback-и для дерева ---
    def _on_file_selected(full_path, rel_path):
        preview_panel.show_file(full_path, rel_path)

    def _on_folder_selected():
        preview_panel.set_text(
            'Выберите файл, чтобы увидеть содержимое.\n',
            tag='dim',
        )

    # --- Callback смены выделения: включает кнопку «Редактор» ---
    def _on_selection_changed(rel_path, is_file):
        toolbar.set_editor_enabled(is_file)

    # --- Левая часть: дерево ---
    files_tree = FilesTree(
        paned, explorer, project_root,
        on_file_selected=_on_file_selected,
        on_folder_selected=_on_folder_selected,
        on_selection_changed=_on_selection_changed,
    )

    # Порядок добавления в paned: дерево слева, превью справа.
    paned.add(files_tree.widget, minsize=200)
    paned.add(preview_panel.widget, minsize=200)

    # ==================== Сохраняем ссылки в gui ====================
    gui.files_explorer = explorer
    gui.files_toolbar = toolbar
    gui.files_tree_widget = files_tree
    gui.files_tree = files_tree.tree
    gui.files_preview = preview_panel.text
    gui.files_preview_panel = preview_panel

    # ==================== Первичное заполнение ====================
    files_tree.refresh()
    toolbar.set_editor_enabled(False)
    preview_panel.set_text(
        'Выберите файл слева, чтобы увидеть содержимое.\n',
        tag='dim',
    )

    # ==================== Горячие клавиши ====================
    files_tree.tree.bind('<F5>', lambda e: files_tree.refresh())

    # ==================== Контекстное меню ====================
    def _on_right_click(event):
        row = files_tree.identify_row(event.y)
        if row:
            files_tree.selection_set(row)
        _show_tree_menu(gui, event)

    files_tree.tree.bind('<Button-3>', _on_right_click)


# ---------------------------------------------------------------------------
# Кнопки и меню (используют gui.files_tree_widget)
# ---------------------------------------------------------------------------

def _show_selected(gui):
    """Кнопка «Показать» / пункт меню."""
    ft = gui.files_tree_widget
    rel = ft.get_selected_rel()
    if not rel:
        return
    full = ft.get_selected_full()
    if full and os.path.isfile(full):
        gui.files_preview_panel.show_file(full, rel)


def _copy_selected_path(gui):
    """Копировать относительный путь выделенного узла в буфер."""
    ft = gui.files_tree_widget
    rel = ft.get_selected_rel()
    if not rel:
        return
    try:
        gui.root.clipboard_clear()
        gui.root.clipboard_append(rel)
        gui.status_bar.config(text=f'Скопирован путь: {rel}')
    except tk.TclError:
        pass


def _open_in_editor(gui):
    """Открыть выделенный файл во вкладке «Редактор».

    Если файл не выделен или выделена папка — предупреждение.
    """
    ft = gui.files_tree_widget
    rel = ft.get_selected_rel()
    full = ft.get_selected_full()

    if not rel or not full or not os.path.isfile(full):
        messagebox.showwarning(
            'Редактор',
            'Сначала выберите файл в списке.',
            parent=gui.root,
        )
        return

    # Показать файл в панели редактора.
    gui.editor_panel.show_file(full, rel)

    # Переключить notebook на вкладку «Редактор».
    try:
        gui.notebook.select(gui.tab_editor)
    except Exception:
        pass

    # Статус-бар: показываем метаданные файла.
    gui.editor_status.show_editing(rel)


def _show_tree_menu(gui, event):
    menu = tk.Menu(gui.root, tearoff=0)
    menu.add_command(label='Показать',
                     command=lambda: _show_selected(gui))
    # Заглушка на будущее: сюда придёт InstructionManager
    menu.add_command(label='Открыть в системе', state=tk.DISABLED)
    menu.add_separator()
    menu.add_command(label='Копировать путь',
                     command=lambda: _copy_selected_path(gui))
    menu.add_separator()
    menu.add_command(label='Обновить',
                     command=lambda: gui.files_tree_widget.refresh())
    try:
        menu.tk_popup(event.x_root, event.y_root)
    finally:
        menu.grab_release()