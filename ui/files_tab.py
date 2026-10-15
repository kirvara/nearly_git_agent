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
Превью — в ui/editor/preview.py (PreviewPanel).

Вкладка только собирает: кнопки + дерево + превью + меню.

Поведение:
- клик по папке → очистить правую панель и показать подсказку,
- клик по файлу → показать содержимое справа,
- двойной клик по папке → раскрыть/свернуть,
- контекстное меню: Показать содержимое / Открыть в системе (серый) /
  Копировать путь / Обновить.
"""

import os
import tkinter as tk

from core.files import FileSystemExplorer

from ui.layout import attach_layout_indicator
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

    # ==================== Верхняя панель ====================
    ctrl_frame = tk.Frame(tab, bg='#34495e', height=50)
    ctrl_frame.pack(fill=tk.X)
    ctrl_frame.pack_propagate(False)

    def _btn(parent, text, cmd, color):
        return tk.Button(
            parent, text=text, command=cmd,
            bg=color, fg='white',
            font=('Segoe UI', 10, 'bold'),
            padx=15, bd=0,
            activebackground=color, activeforeground='white',
            cursor='hand2',
        )

    # ==================== Панель дерево / превью ====================
    paned = tk.PanedWindow(tab, orient=tk.HORIZONTAL, bg='#ecf0f1',
                           sashwidth=4, sashrelief=tk.RAISED)
    paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

    # --- Правая часть: превью (создаём раньше, чтобы дерево могло на неё
    #     ссылаться через callback) ---
    preview_panel = PreviewPanel(paned, root=gui.root)

    # --- Callback-и для дерева ---
    def _on_file_selected(full_path, rel_path):
        preview_panel.show_file(full_path, rel_path)

    def _on_folder_selected():
        preview_panel.set_text(
            'Выберите файл, чтобы увидеть содержимое.\n',
            tag='dim',
        )

    # --- Левая часть: дерево (класс FilesTree) ---
    files_tree = FilesTree(
        paned, explorer, project_root,
        on_file_selected=_on_file_selected,
        on_folder_selected=_on_folder_selected,
    )

    # Порядок добавления в paned определяет расположение: дерево слева,
    # превью справа.
    paned.add(files_tree.widget, minsize=200)
    paned.add(preview_panel.widget, minsize=200)

    # ==================== Кнопки верхней панели ====================
    _btn(ctrl_frame, 'Обновить', files_tree.refresh,
         '#3498db').pack(side=tk.LEFT, padx=(10, 5), pady=8)
    _btn(ctrl_frame, 'Показать содержимое', lambda: _show_selected(gui),
         '#3498db').pack(side=tk.LEFT, padx=5, pady=8)
    _btn(ctrl_frame, 'Копировать путь', lambda: _copy_selected_path(gui),
         '#3498db').pack(side=tk.LEFT, padx=5, pady=8)

    # Индикатор раскладки (справа)
    attach_layout_indicator(ctrl_frame, gui, bg='#34495e')

    # ==================== Сохраняем ссылки в gui ====================
    gui.files_explorer = explorer
    gui.files_tree_widget = files_tree          # сам класс FilesTree
    gui.files_tree = files_tree.tree            # Treeview (совместимость)
    gui.files_preview = preview_panel.text      # Text (совместимость)
    gui.files_preview_panel = preview_panel

    # ==================== Первичное заполнение ====================
    files_tree.refresh()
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
    """Кнопка «Показать содержимое» / пункт меню."""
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


def _show_tree_menu(gui, event):
    menu = tk.Menu(gui.root, tearoff=0)
    menu.add_command(label='Показать содержимое',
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