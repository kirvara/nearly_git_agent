# -*- coding: utf-8 -*-
"""Таблица хранилища (vault) для вкладки «Файлы».

Отображает плоский список файлов из core.vault.VaultManager.
Использует ttk.Treeview в режиме headings (таблица).
"""

import tkinter as tk
from tkinter import ttk

# Импорт менеджера хранилища
from core.vault import VaultManager
from ui.text_helpers import (
    attach_entry_context_menu,
    attach_entry_copy_bindings,
)


class VaultTable:
    """Виджет таблицы для vault/.

    Использование:
        vt = VaultTable(parent, project_root, on_file_selected=...)
        paned.add(vt.widget)
        vt.refresh()
    """

    def __init__(self, parent, project_root,
                 on_file_selected=None, on_selection_changed=None):
        self._project_root = project_root
        self._on_file_selected = on_file_selected
        self._on_selection_changed = on_selection_changed

        # Менеджер vault
        self._vm = VaultManager(project_root)

        # Сортировка: колонка + направление
        self._sort_col = 'id'
        self._sort_reverse = False
        self._col_titles = {
            'id': 'ID',
            'title': 'Название',
            'type': 'Тип',
            'source': 'Источник',
            'modified': 'Изменено',
        }

        # --- Внешний Frame (как у FilesTree) ---
        self.frame = tk.Frame(parent, bg='#2c3e50')

        # ==================== Верхняя панель (фильтры) ====================
        top_panel = tk.Frame(self.frame, bg='#2c3e50')
        top_panel.pack(side=tk.TOP, fill=tk.X, pady=(0, 5))

        tk.Label(top_panel, text='Тип:', bg='#2c3e50', fg='white').pack(side=tk.LEFT, padx=(0, 5))

        self._type_var = tk.StringVar(value='Все')
        self._type_combo = ttk.Combobox(
            top_panel, textvariable=self._type_var, width=15, state='readonly'
        )
        self._type_combo.pack(side=tk.LEFT, padx=(0, 15))
        self._type_combo.bind('<<ComboboxSelected>>', lambda e: self.refresh())

        tk.Label(top_panel, text='Поиск:', bg='#2c3e50', fg='white').pack(side=tk.LEFT, padx=(0, 5))

        self._search_var = tk.StringVar()
        self._search_entry = ttk.Entry(top_panel, textvariable=self._search_var, width=20)
        self._search_entry.pack(side=tk.LEFT, padx=(0, 10))
        self._search_entry.bind('<KeyRelease>', lambda e: self.refresh())

        attach_entry_context_menu(self._search_entry, self._search_entry.winfo_toplevel())
        attach_entry_copy_bindings(self._search_entry, self._search_entry.winfo_toplevel())

        btn_refresh = ttk.Button(top_panel, text='🔄', width=3, command=self.refresh)
        btn_refresh.pack(side=tk.RIGHT)

        # ==================== Таблица (Treeview) ====================
        columns = ('id', 'title', 'type', 'source', 'modified')
        self.tree = ttk.Treeview(
            self.frame, columns=columns, show='headings', selectmode='browse'
        )

        # Заголовки с сортировкой по клику
        for c in self._col_titles:
            self.tree.heading(c, text=self._col_titles[c],
                              command=lambda cc=c: self._sort_by(cc))
        self._update_headings()

        self.tree.column('id', width=70, stretch=False)
        self.tree.column('title', width=250, stretch=True)
        self.tree.column('type', width=80, stretch=False)
        self.tree.column('source', width=80, stretch=False)
        self.tree.column('modified', width=110, stretch=False)

        # Скролл
        scroll_y = ttk.Scrollbar(self.frame, orient=tk.VERTICAL, command=self.tree.yview)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.config(yscrollcommand=scroll_y.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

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
        """Перечитать vault/ и обновить таблицу."""
        # Обновляем список типов в комбобоксе
        current_type = self._type_var.get()
        types = self._vm.get_types()
        self._type_combo['values'] = ['Все'] + types
        if current_type not in self._type_combo['values']:
            self._type_var.set('Все')

        # Запомнить текущее выделение (iid = rel_path)
        prev_sel = self.tree.selection()
        prev_iid = prev_sel[0] if prev_sel else ''

        # Очищаем таблицу
        for item in self.tree.get_children():
            self.tree.delete(item)

        # Загружаем данные с фильтрами
        search = self._search_var.get().strip()
        c_type = self._type_var.get()

        items = self._vm.list_items(search=search, content_type=c_type)

        # Сортировка по текущей колонке/направлению
        try:
            items = sorted(items,
                           key=self._sort_key(self._sort_col),
                           reverse=self._sort_reverse)
        except Exception:
            pass

        for item in items:
            # Сохраняем rel_path в скрытый тег (в values только видимые колонки)
            self.tree.insert('', tk.END, iid=item.rel_path, values=(
                item.id,
                item.title,
                item.type,
                item.source,
                item.modified.replace('T', ' ')
            ))

        # Восстановить выделение
        if prev_iid and self.tree.exists(prev_iid):
            self.tree.selection_set(prev_iid)

    def get_selected_rel(self):
        """Вернуть rel_path выделенного элемента."""
        sel = self.tree.selection()
        return sel[0] if sel else ''

    def get_selected_full(self):
        """Вернуть полный путь выделенного элемента."""
        rel = self.get_selected_rel()
        if not rel:
            return None
        import os
        return os.path.join(self._vm.vault_root, rel)

    # ------------------------------------------------------------------
    # Сортировка
    # ------------------------------------------------------------------

    def _sort_by(self, col):
        """Клик по заголовку: переключить направление или сменить колонку."""
        if col == self._sort_col:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_col = col
            self._sort_reverse = False
        self._update_headings()
        self.refresh()

    def _update_headings(self):
        """Обновить тексты заголовков с индикатором ▲/▼."""
        for c, title in self._col_titles.items():
            if c == self._sort_col:
                arrow = ' ▼' if self._sort_reverse else ' ▲'
                self.tree.heading(c, text=title + arrow)
            else:
                self.tree.heading(c, text=title)

    def _sort_key(self, col):
        """Ключ сортировки для колонки."""
        if col == 'id':
            return lambda it: (it.id or '').lower()
        if col == 'title':
            return lambda it: (it.title or '').casefold()
        if col == 'type':
            # группировка по категории, внутри — по названию
            return lambda it: ((it.type or '').casefold(),
                               (it.title or '').casefold())
        if col == 'source':
            return lambda it: (it.source or '').casefold()
        if col == 'modified':
            return lambda it: it.modified or ''
        return lambda it: ''

    # ------------------------------------------------------------------
    # Обработчики
    # ------------------------------------------------------------------

    def _on_double_click(self, event):
        """Двойной клик: открыть файл в редакторе."""
        sel = self.tree.selection()
        if not sel:
            return
        rel = sel[0]
        full_path = self.get_selected_full()

        if self._on_file_selected and full_path:
            self._on_file_selected(full_path, rel)

        return 'break'  # отключаем встроенное поведение

    def _on_select(self, event):
        """Одиночный клик: уведомить об изменении выделения."""
        sel = self.tree.selection()
        if not sel:
            if self._on_selection_changed:
                self._on_selection_changed('', False)
            return

        rel = sel[0]
        if self._on_selection_changed:
            self._on_selection_changed(rel, True)