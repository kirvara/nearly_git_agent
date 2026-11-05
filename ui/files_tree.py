# -*- coding: utf-8 -*-
"""
Дерево файлов для вкладки «Файлы».

Класс FilesTree: Frame + Treeview + скролл.
Знает только про explorer (core/files.py FileSystemExplorer).
Про gui, превью, меню — ничего не знает.

Связь с внешним миром — через callback-и:
- on_file_selected(full_path, rel_path) — клик по файлу
- on_folder_selected()                — клик по папке
- on_search_result(list_of_names)     — результаты поиска для статус-бара

Версия файла хранится в values (колонка «Версия»), rel_path —
в iid узла. Плейсхолдеры имеют iid с префиксом PLACEHOLDER.

Сортировка:
- по умолчанию — по имени (как отдаёт explorer);
- клик по заголовку «Версия» — файлы по версии (возрастание),
  папки сверху (по имени), файлы без версии (0.0.0) — в конце;
- клик по заголовку «Файл» — возврат к сортировке по имени.
Сортируется уровень (дочерние элементы раскрытой папки), не рекурсивно.

Иконки папок: resources/folder_closed.png, resources/folder_open.png.
Если файлов нет — дерево работает без иконок (не падаем).
Тема clam стандартные иконки ttk.Treeview не рисует, поэтому свои.
"""

import os
import tkinter as tk
from tkinter import ttk

from core import version_store


PLACEHOLDER = '__placeholder__'      # маркер неразвёрнутого узла

# Путь к ресурсам относительно корня проекта (не хардкод D:\...).
_RESOURCES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)
    )),
    'resources',
)


def _version_key(ver):
    """Ключ сортировки для версии 'X.Y.Z'. '0.0.0' и пусто — в конец.

    Возвращает (is_zero, x, y, z): is_zero=True для '0.0.0'/''.
    """
    if not ver:
        return (1, 0, 0, 0)
    parts = ver.split('.')
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return (1, 0, 0, 0)
    while len(nums) < 3:
        nums.append(0)
    x, y, z = nums[0], nums[1], nums[2]
    is_zero = (x == 0 and y == 0 and z == 0)
    return (1 if is_zero else 0, x, y, z)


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
                 on_selection_changed=None, on_search_result=None):
        self._explorer = explorer
        self._root_path = root_path
        self._on_file_selected = on_file_selected
        self._on_folder_selected = on_folder_selected
        self._on_selection_changed = on_selection_changed
        self._on_search_result = on_search_result
        self._versions_data = {'program_version': '0.0.0', 'files': {}}

        # 'name' — по имени (по умолчанию), 'version' — по версии.
        self._sort_mode = 'name'
        
        # Текущий поисковый запрос и результаты
        self._search_query = ""
        self._last_search_results = []

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#2c3e50')

        # --- Иконки папок ---
        # Ссылки держим на self, иначе Python соберёт PhotoImage
        # и иконки исчезнут.
        self._icon_closed = None
        self._icon_open = None
        self._load_folder_icons()

        # --- Treeview ---
        self.tree = ttk.Treeview(
            self.frame,
            show='tree headings',
            columns=('version',),
            selectmode='browse',
        )
        self.tree.heading('#0', text='Файл',
                          command=lambda: self._set_sort('name'))
        self.tree.heading('version', text='Версия',
                          command=lambda: self._set_sort('version'))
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
        self.tree.bind('<<TreeviewOpen>>', self._on_tree_open)
        self.tree.bind('<<TreeviewClose>>', self._on_tree_close)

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
        
        # Если есть поисковый запрос — строим отфильтрованное дерево
        if self._search_query:
            self._apply_filter('', '', versions_data)
        else:
            self._populate('', parent_item='', versions_data=versions_data)
            self._last_search_results = []
            if self._on_search_result:
                self._on_search_result([])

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

    def apply_show_hidden(self, value):
        """Применить настройку «Показывать служебные папки» и перерисовать."""
        self._explorer.set_show_hidden(bool(value))
        self.refresh()

    # ------------------------------------------------------------------
    # Поиск (фильтрация)
    # ------------------------------------------------------------------

    def set_search_query(self, query: str):
        """Установить поисковый запрос и обновить видимость узлов."""
        self._search_query = query.strip().lower()
        self.refresh()

    def _apply_filter(self, parent_rel='', parent_item='', versions_data=None, results=None):
        """Рекурсивно построить отфильтрованное дерево."""
        if versions_data is None:
            versions_data = self._versions_data
        if results is None:
            results = []

        entries = self._explorer.list_dir(parent_rel)
        entries = self._sort_entries(entries, versions_data)

        for e in entries:
            version = ''
            if not e.is_dir:
                version = version_store.get_file_version(versions_data, e.rel_path)

            # Проверяем совпадение текущего элемента
            is_match = self._search_query in e.name.lower()
            
            # Если это папка, проверяем, есть ли совпадения внутри неё
            has_match_inside = False
            if e.is_dir:
                has_match_inside = self._dir_has_match(e.rel_path)

            # Показываем, если имя совпало или внутри папки есть совпадения
            if is_match or has_match_inside:
                kwargs = {}
                if e.is_dir and self._icon_closed is not None:
                    kwargs['image'] = self._icon_closed

                item = self.tree.insert(
                    parent_item, 'end',
                    iid=e.rel_path,
                    text=e.name,
                    values=(version,),
                    open=False,
                    **kwargs
                )

                if e.is_dir:
                    # Если папка подходит (сама или внутри), рекурсивно заполняем её
                    self._apply_filter(e.rel_path, item, versions_data, results)
                    self.tree.item(item, open=True) # Раскрываем папки с результатами
                else:
                    results.append(e.name) # Сохраняем имя найденного файла

        # Если это корневой вызов, сохраняем и возвращаем результат
        if parent_rel == '' and parent_item == '':
            self._last_search_results = results
            if self._on_search_result:
                self._on_search_result(results)

    def _dir_has_match(self, dir_rel):
        """Рекурсивно проверяет, есть ли файлы/папки с совпадением внутри директории."""
        entries = self._explorer.list_dir(dir_rel)
        for e in entries:
            if self._search_query in e.name.lower():
                return True
            if e.is_dir and self._dir_has_match(e.rel_path):
                return True
        return False

    # ------------------------------------------------------------------
    # Иконки
    # ------------------------------------------------------------------

    def _load_folder_icons(self):
        """Загрузить иконки папок из resources/. Тихо, если нет файлов."""
        closed = os.path.join(_RESOURCES_DIR, 'folder_closed.png')
        opened = os.path.join(_RESOURCES_DIR, 'folder_open.png')
        try:
            if os.path.isfile(closed):
                self._icon_closed = tk.PhotoImage(file=closed)
        except tk.TclError:
            self._icon_closed = None
        try:
            if os.path.isfile(opened):
                self._icon_open = tk.PhotoImage(file=opened)
        except tk.TclError:
            self._icon_open = None

    def _on_tree_open(self, event):
        """Папка раскрыта — поставить «открытую» иконку."""
        item = self.tree.focus()
        if not item or self._icon_open is None:
            return
        if self._item_rel(item) == PLACEHOLDER:
            return
        try:
            self.tree.item(item, image=self._icon_open)
        except tk.TclError:
            pass

    def _on_tree_close(self, event):
        """Папка свёрнута — вернуть «закрытую» иконку."""
        item = self.tree.focus()
        if not item or self._icon_closed is None:
            return
        if self._item_rel(item) == PLACEHOLDER:
            return
        try:
            self.tree.item(item, image=self._icon_closed)
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # Заполнение
    # ------------------------------------------------------------------

    def _set_sort(self, mode):
        """Переключить режим сортировки и перерисовать дерево."""
        if mode == self._sort_mode:
            return
        self._sort_mode = mode
        self.refresh()

    def _sort_entries(self, entries, versions_data):
        """Отсортировать записи уровня согласно self._sort_mode.

        Папки всегда сверху (по имени). Файлы:
        - 'name'    — по имени;
        - 'version' — по версии (возрастание), 0.0.0 — в конце.
        """
        dirs = [e for e in entries if e.is_dir]
        files = [e for e in entries if not e.is_dir]
        dirs.sort(key=lambda e: e.name.casefold())

        if self._sort_mode == 'version':
            def file_key(e):
                ver = version_store.get_file_version(
                    versions_data, e.rel_path
                )
                return (_version_key(ver), e.name.casefold())
            files.sort(key=file_key)
        else:
            files.sort(key=lambda e: e.name.casefold())

        return dirs + files

    def _populate(self, parent_rel, parent_item='', versions_data=None):
        """Заполнить один уровень. parent_rel — путь относительно корня."""
        if versions_data is None:
            versions_data = {'program_version': '0.0.0', 'files': {}}
        entries = self._explorer.list_dir(parent_rel)
        entries = self._sort_entries(entries, versions_data)

        for e in entries:
            version = ''
            if not e.is_dir:
                version = version_store.get_file_version(
                    versions_data, e.rel_path
                )
            kwargs = {}
            if e.is_dir and self._icon_closed is not None:
                kwargs['image'] = self._icon_closed
            item = self.tree.insert(
                parent_item, 'end',
                iid=e.rel_path,
                text=e.name,
                values=(version,),
                open=False,
                **kwargs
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