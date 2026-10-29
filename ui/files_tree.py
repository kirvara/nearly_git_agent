"""
Дерево файлов для вкладки «Файлы».

Класс FilesTree: Frame + Treeview + скролл.
Знает только про explorer (core/files.py FileSystemExplorer).
Про gui, превью, меню — ничего не знает.

Связь с внешним миром — через callback-и:
- on_file_selected(full_path, rel_path) — клик по файлу
- on_folder_selected()                — клик по папке
"""

import os
import tkinter as tk
from tkinter import ttk


PLACEHOLDER = '__placeholder__'      # маркер неразвёрнутого узла


class FilesTree:
    """Виджет дерева файлов.

    Использование:
        ft = FilesTree(parent, explorer,
                       on_file_selected=...,
                       on_folder_selected=...)
        paned.add(ft.widget, minsize=200)
        ft.refresh()
    """
    def __init__(self, parent, explorer, root_path,
                 on_file_selected=None, on_folder_selected=None,
                 on_selection_changed=None):
        self._explorer = explorer
        self._root_path = root_path
        self._on_file_selected = on_file_selected
        self._on_folder_selected = on_folder_selected
        self._on_selection_changed = on_selection_changed
    
        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#2c3e50')

        # --- Treeview ---
        self.tree = ttk.Treeview(self.frame, show='tree',
                                 selectmode='browse')
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # --- Скролл ---
        self.scroll_y = ttk.Scrollbar(self.frame, orient=tk.VERTICAL,
                                      command=self.tree.yview)
        self.scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.config(yscrollcommand=self.scroll_y.set)

        # --- Связывания ---
        self.tree.bind('<<TreeviewSelect>>', self._on_select)
        self.tree.bind('<Double-1>', self._on_double_click)

    # ------------------------------------------------------------------
    # Публичный интерфейс
    # ------------------------------------------------------------------

    @property
    def widget(self):
        """Frame для упаковки в paned."""
        return self.frame

    def refresh(self):
        """Полностью перечитать корень."""
        self._explorer.invalidate()

        for item in self.tree.get_children(''):
            self.tree.delete(item)

        self._populate('', parent_item='')

    def get_selected_rel(self):
        """rel_path текущего выделения. Пустая строка — если ничего нет."""
        sel = self.tree.selection()
        if not sel:
            return ''
        rel = self._item_rel(sel[0])
        if rel == PLACEHOLDER:
            return ''
        return rel

    def get_selected_full(self):
        """Полный путь текущего выделения. None — если ничего нет."""
        rel = self.get_selected_rel()
        if not rel:
            return None
        return os.path.join(self._root_path, rel)

    def selection_set(self, item):
        """Программно выделить узел."""
        self.tree.selection_set(item)

    def identify_row(self, y):
        """Обёртка над tree.identify_row — для контекстного меню."""
        return self.tree.identify_row(y)

    # ------------------------------------------------------------------
    # Заполнение
    # ------------------------------------------------------------------

    def _populate(self, parent_rel, parent_item=''):
        """Заполнить один уровень. parent_rel — путь относительно корня."""
        entries = self._explorer.list_dir(parent_rel)
        for e in entries:
            item = self.tree.insert(
                parent_item, 'end',
                text=e.name,
                values=(e.rel_path,),
                open=False,
            )
            if e.is_dir:
                # Плейсхолдер, чтобы узел выглядел раскрываемым
                self.tree.insert(item, 'end', text='…',
                                 values=(PLACEHOLDER,))

    # ------------------------------------------------------------------
    # Обработчики
    # ------------------------------------------------------------------

    def _on_double_click(self, event):
        """Двойной клик: раскрыть/свернуть папку."""
        sel = self.tree.selection()
        if not sel:
            return
        item = sel[0]
        rel = self._item_rel(item)
        if rel == PLACEHOLDER:
            return
        if not rel:
            return
        children = self.tree.get_children(item)
        if children and self._item_rel(children[0]) == PLACEHOLDER:
            # неразвёрнутая папка — раскрываем впервые
            self.tree.delete(children[0])
            self._populate(rel, parent_item=item)
            self.tree.item(item, open=True)
        else:
            # уже развёрнутая папка или файл — переключаем open
            self.tree.item(item, open=not self.tree.item(item, 'open'))
        # Отключаем встроенное поведение Tk (иначе двойное переключение
        # open: наше + встроенное → визуально ничего не меняется).
        return 'break'

    def _on_select(self, event):
        """Клик по узлу: файл → callback, папка → callback.

        Также уведомляет on_selection_changed(rel_path, is_file):
        используется вкладкой «Файлы» для активации кнопки «Редактор».
        """
        sel = self.tree.selection()
        if not sel:
            self._notify_selection_changed('', False)
            return
        item = sel[0]
        rel = self._item_rel(item)
        if not rel or rel == PLACEHOLDER:
            self._notify_selection_changed('', False)
            return

        full = os.path.join(self._root_path, rel)
        is_file = os.path.isfile(full)

        self._notify_selection_changed(rel, is_file)

        if os.path.isdir(full):
            if self._on_folder_selected:
                self._on_folder_selected()
            return

        if self._on_file_selected:
            self._on_file_selected(full, rel)

    # ------------------------------------------------------------------
    # Вспомогательное
    # ------------------------------------------------------------------

    def _item_rel(self, item):
        """Достать rel_path из узла Treeview."""
        try:
            values = self.tree.item(item, 'values')
        except tk.TclError:
            return ''
        if not values:
            return ''
        return values[0] if values else ''

    def _notify_selection_changed(self, rel_path, is_file):
        """Сообщить подписчику о смене выделения."""
        if self._on_selection_changed:
            try:
                self._on_selection_changed(rel_path, is_file)
            except Exception:
                pass