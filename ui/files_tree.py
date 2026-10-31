# -*- coding: utf-8 -*-
"""
Дерево файлов для вкладки «Файлы».

Класс FilesTree: Frame + Treeview + скролл.
Знает только про explorer (core/files.py FileSystemExplorer).
Про gui, превью, меню — ничего не знает.

Связь с внешним миром — через callback-и:
- on_file_selected(full_path, rel_path) — клик по файлу
- on_folder_selected()                — клик по папке

Версия файла хранится в values (колонка «Версия»), rel_path —
в iid узла. Плейсхолдеры имеют iid с префиксом PLACEHOLDER.
"""

import os
import tkinter as tk
from tkinter import ttk

from core import version_store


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
        self._versions_data = {'program_version': '0.0.0', 'files': {}}

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#2c3e50')

        # --- Treeview ---
        self.tree = ttk.Treeview(
            self.frame,
            show='tree headings',
            columns=('version',),
            selectmode='browse',
        )
        self.tree.heading('#0', text='Файл')
        self.tree.heading('version', text='Версия')
        self.tree.column('#0', width=220, stretch=True)
        self.tree.column('version', width=90, stretch=False, anchor='center')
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

        try:
            versions_data = version_store.load_versions(
                version_store.get_versions_path(self._root_path)
            )
        except Exception:
            versions_data = {'program_version': '0.0.0', 'files': {}}

        self._versions_data = versions_data
        self._populate('', parent_item='', versions_data=versions_data)

    def apply_show_hidden(self, value):
        """Применить настройку «Показывать служебные папки» и перерисовать."""
        self._explorer.set_show_hidden(bool(value))
        self.refresh()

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

    def _populate(self, parent_rel, parent_item='', versions_data=None):
        """Заполнить один уровень. parent_rel — путь относительно корня."""
        if versions_data is None:
            versions_data = {'program_version': '0.0.0', 'files': {}}
        entries = self._explorer.list_dir(parent_rel)
        for e in entries:
            version = ''
            if not e.is_dir:
                version = version_store.get_file_version(
                    versions_data, e.rel_path
                )
            item = self.tree.insert(
                parent_item, 'end',
                iid=e.rel_path,
                text=e.name,
                values=(version,),
                open=False,
            )
            if e.is_dir:
                # Плейсхолдер, чтобы узел выглядел раскрываемым
                self.tree.insert(item, 'end', text='…',
                                 iid=f'{PLACEHOLDER}{e.rel_path}',
                                 values=('',))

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
            self._populate(rel, parent_item=item,
                           versions_data=self._versions_data)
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
        """Достать rel_path из узла Treeview.

        rel_path хранится в iid узла; values — только версия.
        Плейсхолдеры (iid с префиксом PLACEHOLDER) → PLACEHOLDER.
        """
        if not item:
            return ''
        if item.startswith(PLACEHOLDER):
            return PLACEHOLDER
        return item

    def _notify_selection_changed(self, rel_path, is_file):
        """Сообщить подписчику о смене выделения."""
        if self._on_selection_changed:
            try:
                self._on_selection_changed(rel_path, is_file)
            except Exception:
                pass