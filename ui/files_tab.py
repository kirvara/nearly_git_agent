# -*- coding: utf-8 -*-
"""Вкладка «Файлы» для NearlyGitAgent GUI.

Использование из ui/gui.py:

    from ui.files_tab import build_files_tab
    ...
    self.tab_files = tk.Frame(self.notebook, bg='#ecf0f1')
    self.notebook.add(self.tab_files, text='Файлы')
    build_files_tab(self)

Логика ФС — в core/files.py (FileSystemExplorer).
Вкладка только отображает: дерево + просмотр содержимого.

Поведение:
- клик по папке → очистить правую панель и показать подсказку,
- клик по файлу → показать содержимое справа,
- двойной клик по папке → раскрыть/свернуть,
- контекстное меню: Показать содержимое / Открыть в системе (серый) /
  Копировать путь / Обновить.
"""

import os
import tkinter as tk
from tkinter import ttk

from core.files import FileSystemExplorer

from ui.text_helpers import attach_copy_select_bindings
from ui.layout import attach_layout_indicator
from ui.editor.preview import PreviewPanel


# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------

PLACEHOLDER = '__placeholder__'      # маркер неразвёрнутого узла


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

    _btn(ctrl_frame, 'Обновить', lambda: _refresh_tree(gui, explorer),
         '#3498db').pack(side=tk.LEFT, padx=(10, 5), pady=8)
    _btn(ctrl_frame, 'Показать содержимое', lambda: _show_selected(gui),
         '#3498db').pack(side=tk.LEFT, padx=5, pady=8)
    _btn(ctrl_frame, 'Копировать путь', lambda: _copy_selected_path(gui),
         '#3498db').pack(side=tk.LEFT, padx=5, pady=8)

    # Индикатор раскладки (справа)
    attach_layout_indicator(ctrl_frame, gui, bg='#34495e')

    # ==================== Панель дерево / превью ====================
    paned = tk.PanedWindow(tab, orient=tk.HORIZONTAL, bg='#ecf0f1',
                           sashwidth=4, sashrelief=tk.RAISED)
    paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

    # --- Левая часть: дерево ---
    tree_frame = tk.Frame(paned, bg='#2c3e50')
    paned.add(tree_frame, minsize=200)

    tree = ttk.Treeview(tree_frame, show='tree', selectmode='browse')
    tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    tree_scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL,
                                command=tree.yview)
    tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)
    tree.config(yscrollcommand=tree_scroll.set)

    # --- Правая часть: превью (класс PreviewPanel) ---
    preview_panel = PreviewPanel(paned, root=gui.root)
    paned.add(preview_panel.widget, minsize=200)

    # ==================== Сохраняем ссылки в gui ДО первичного заполнения ===
    gui.files_explorer = explorer
    gui.files_tree = tree
    gui.files_preview = preview_panel.text
    gui.files_preview_panel = preview_panel

    # ==================== Первичное заполнение ====================
    _refresh_tree(gui, explorer)

    # ==================== Связывания ====================
    tree.bind('<<TreeviewSelect>>', lambda e: _on_select(gui, tree, explorer))
    tree.bind('<Double-1>', lambda e: _on_double_click(gui, tree))

    # Контекстное меню
    def _on_right_click(event):
        row = tree.identify_row(event.y)
        if row:
            tree.selection_set(row)
        _show_tree_menu(gui, tree, explorer, event)

    tree.bind('<Button-3>', _on_right_click)

    # Горячие клавиши в дереве (англ. раскладка)
    tree.bind('<F5>', lambda e: _refresh_tree(gui, explorer))


# ---------------------------------------------------------------------------
# Работа с деревом
# ---------------------------------------------------------------------------

def _refresh_tree(gui, explorer):
    """Полностью перечитать корень."""
    tree = gui.files_tree
    explorer.invalidate()

    for item in tree.get_children(''):
        tree.delete(item)

    _populate(tree, '', explorer)
    gui.files_preview_panel.set_text(
        'Выберите файл слева, чтобы увидеть содержимое.\n',
        tag='dim',
    )


def _populate(tree, parent_rel, explorer, parent_item=''):
    """Заполнить один уровень. parent_rel — путь относительно корня."""
    entries = explorer.list_dir(parent_rel)
    for e in entries:
        item = tree.insert(
            parent_item, 'end',
            text=e.name,
            values=(e.rel_path,),
            open=False,
        )
        if e.is_dir:
            # Плейсхолдер, чтобы узел выглядел раскрываемым
            tree.insert(item, 'end', text='…', values=(PLACEHOLDER,))


def _on_double_click(gui, tree):
    """Двойной клик: раскрыть/свернуть папку. Файл — просто показать."""
    sel = tree.selection()
    if not sel:
        return
    item = sel[0]
    rel = _item_rel(tree, item)
    if rel == PLACEHOLDER:
        return
    if not rel:
        return
    children = tree.get_children(item)
    if children and _item_rel(tree, children[0]) == PLACEHOLDER:
        # это неразвёрнутая папка — раскрываем впервые
        tree.delete(children[0])
        _populate(tree, rel, gui.files_explorer, parent_item=item)
        tree.item(item, open=True)
    else:
        # уже развёрнутая папка или файл — переключаем open
        tree.item(item, open=not tree.item(item, 'open'))


def _on_select(gui, tree, explorer):
    """Клик по узлу: файл → превью, папка → очищаем + подсказка."""
    sel = tree.selection()
    if not sel:
        return
    item = sel[0]
    rel = _item_rel(tree, item)
    if not rel or rel == PLACEHOLDER:
        return

    full = os.path.join(gui.agent.cwd or os.getcwd(), rel)
    if os.path.isdir(full):
        gui.files_preview_panel.set_text(
            'Выберите файл, чтобы увидеть содержимое.\n',
            tag='dim',
        )
        return

    gui.files_preview_panel.show_file(full, rel)


def _show_selected(gui):
    """Кнопка «Показать содержимое» для текущего выделения."""
    tree = gui.files_tree
    sel = tree.selection()
    if not sel:
        return
    item = sel[0]
    rel = _item_rel(tree, item)
    if not rel or rel == PLACEHOLDER:
        return
    full = os.path.join(gui.agent.cwd or os.getcwd(), rel)
    if os.path.isfile(full):
        gui.files_preview_panel.show_file(full, rel)


def _copy_selected_path(gui):
    """Копировать относительный путь выделенного узла в буфер."""
    tree = gui.files_tree
    sel = tree.selection()
    if not sel:
        return
    rel = _item_rel(tree, sel[0])
    if not rel or rel == PLACEHOLDER:
        return
    try:
        gui.root.clipboard_clear()
        gui.root.clipboard_append(rel)
        gui.status_bar.config(text=f'Скопирован путь: {rel}')
    except tk.TclError:
        pass


# ---------------------------------------------------------------------------
# Контекстное меню
# ---------------------------------------------------------------------------

def _show_tree_menu(gui, tree, explorer, event):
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
                     command=lambda: _refresh_tree(gui, explorer))
    try:
        menu.tk_popup(event.x_root, event.y_root)
    finally:
        menu.grab_release()


# ---------------------------------------------------------------------------
# Вспомогательное
# ---------------------------------------------------------------------------

def _item_rel(tree, item):
    """Достать rel_path из узла Treeview."""
    try:
        values = tree.item(item, 'values')
    except tk.TclError:
        return ''
    if not values:
        return ''
    return values[0] if values else ''