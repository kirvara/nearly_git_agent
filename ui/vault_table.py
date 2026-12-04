"""Таблица хранилища (vault) для вкладки «Файлы».

Отображает плоский список файлов из core.vault.VaultManager.
Использует ttk.Treeview в режиме headings (таблица).

Поддерживает два режима отображения:
- Обычный: список файлов хранилища (vault)
- Корзина: файлы, помеченные на удаление (VaultTrash)
"""

import os
import tkinter as tk
from tkinter import messagebox, ttk

from core.vault import VaultManager
from core.vault_trash import VaultTrash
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
                 on_file_selected=None, on_selection_changed=None,
                 on_edit_selected=None, on_show_selected=None):
        self._project_root = project_root
        self._on_file_selected = on_file_selected
        self._on_selection_changed = on_selection_changed
        self._on_edit_selected = on_edit_selected
        self._on_show_selected = on_show_selected

        # Менеджер vault
        self._vm = VaultManager(project_root)

        # Корзина: пометки в <корень проекта>/.nga/vault_trash.json
        self._trash = VaultTrash(os.path.join(project_root, '.nga'))
        self._mode = 'normal'  # 'normal' | 'trash'

        # Сортировка: колонка + направление
        self._sort_col = 'id'
        self._sort_reverse = False
        self._col_titles_normal = {
            'id': 'ID',
            'title': 'Название',
            'type': 'Тип',
            'source': 'Источник',
            'modified': 'Изменено',
        }
        self._col_titles_trash = {
            'id': '',
            'title': 'Файл',
            'type': 'Статус',
            'source': 'Размер',
            'modified': 'Помечен',
        }
        self._col_titles = self._col_titles_normal

        # --- Внешний Frame (как у FilesTree) ---
        self.frame = tk.Frame(parent, bg='#2c3e50')

        self._build_top_panel()
        self._build_tree()

        self.tree.bind('<<TreeviewSelect>>', self._on_select)
        self.tree.bind('<Double-1>', self._on_double_click)
        self.tree.bind('<Button-3>', self._on_right_click)

    # ------------------------------------------------------------------
    # Построение интерфейса
    # ------------------------------------------------------------------

    def _build_top_panel(self):
        """Верхняя панель: фильтры, поиск, кнопки обновления и корзины."""
        top_panel = tk.Frame(self.frame, bg='#2c3e50')
        top_panel.pack(side=tk.TOP, fill=tk.X, pady=(0, 5))

        lbl_type = tk.Label(top_panel, text='Тип:', bg='#2c3e50', fg='white')
        lbl_type.pack(side=tk.LEFT, padx=(0, 5))

        self._type_var = tk.StringVar(value='Все')
        self._type_combo = ttk.Combobox(
            top_panel,
            textvariable=self._type_var,
            width=15,
            state='readonly',
        )
        self._type_combo.pack(side=tk.LEFT, padx=(0, 15))
        self._type_combo.bind('<<ComboboxSelected>>', lambda e: self.refresh())

        lbl_search = tk.Label(top_panel, text='Поиск:', bg='#2c3e50', fg='white')
        lbl_search.pack(side=tk.LEFT, padx=(0, 5))

        self._search_var = tk.StringVar()
        self._search_entry = ttk.Entry(
            top_panel,
            textvariable=self._search_var,
            width=20,
        )
        self._search_entry.pack(side=tk.LEFT, padx=(0, 10))
        self._search_entry.bind('<KeyRelease>', lambda e: self.refresh())

        entry_top = self._search_entry.winfo_toplevel()
        attach_entry_context_menu(self._search_entry, entry_top)
        attach_entry_copy_bindings(self._search_entry, entry_top)

        btn_refresh = ttk.Button(
            top_panel, text='🔄', width=3, command=self.refresh
        )
        btn_refresh.pack(side=tk.RIGHT)

        self._btn_trash = ttk.Button(
            top_panel, text='🗑', width=3, command=self._on_trash_button
        )
        self._btn_trash.pack(side=tk.RIGHT, padx=(0, 5))

    def _build_tree(self):
        """Таблица (Treeview) с сортировкой по клику и скроллом."""
        columns = ('id', 'title', 'type', 'source', 'modified')
        self.tree = ttk.Treeview(
            self.frame,
            columns=columns,
            show='headings',
            selectmode='browse',
        )

        for c in self._col_titles:
            self.tree.heading(
                c,
                text=self._col_titles[c],
                command=lambda cc=c: self._sort_by(cc),
            )
        self._update_headings()

        self.tree.column('id', width=70, stretch=False)
        self.tree.column('title', width=250, stretch=True)
        self.tree.column('type', width=80, stretch=False)
        self.tree.column('source', width=80, stretch=False)
        self.tree.column('modified', width=110, stretch=False)

        scroll_y = ttk.Scrollbar(
            self.frame, orient=tk.VERTICAL, command=self.tree.yview
        )
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.config(yscrollcommand=scroll_y.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    # ------------------------------------------------------------------
    # Публичный интерфейс
    # ------------------------------------------------------------------

    @property
    def widget(self):
        """Frame для упаковки в paned."""
        return self.frame

    def _marked_paths(self):
        """Множество путей (нормализованных), помеченных на удаление."""
        return {
            os.path.normpath(entry['path'])
            for entry in self._trash.list_deleted()
        }

    def _to_project_rel(self, rel):
        """Путь относительно корня проекта (так хранит VaultTrash)."""
        full = os.path.join(self._vm.vault_root, rel)
        return os.path.normpath(os.path.relpath(full, self._project_root))

    def refresh(self):
        """Перечитать источник данных и обновить таблицу."""
        if self._mode == 'trash':
            self._refresh_trash()
            return

        current_type = self._type_var.get()
        types = self._vm.get_types()
        self._type_combo['values'] = ['Все', *types]
        if current_type not in self._type_combo['values']:
            self._type_var.set('Все')

        prev_iid = self._remember_selection()
        self._clear_table()

        search = self._search_var.get().strip()
        c_type = self._type_var.get()
        items = self._vm.list_items(search=search, content_type=c_type)

        # Скрываем файлы, помеченные на удаление
        marked = self._marked_paths()
        items = [
            it for it in items
            if self._to_project_rel(it.rel_path) not in marked
        ]

        try:
            items = sorted(
                items,
                key=self._sort_key(self._sort_col),
                reverse=self._sort_reverse,
            )
        except Exception:
            pass

        for item in items:
            # rel_path храним в iid, в values — только видимые колонки
            self.tree.insert('', tk.END, iid=item.rel_path, values=(
                item.id,
                item.title,
                item.type,
                item.source,
                item.modified.replace('T', ' '),
            ))

        self._restore_selection(prev_iid)

    def get_selected_rel(self):
        """Вернуть rel_path выделенного элемента."""
        sel = self.tree.selection()
        return sel[0] if sel else ''

    def get_selected_full(self):
        """Вернуть полный путь выделенного элемента."""
        rel = self.get_selected_rel()
        if not rel:
            return None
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
            if c == self._sort_col and title:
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
    # Режим Корзины
    # ------------------------------------------------------------------

    def _on_trash_button(self):
        """Кнопка корзины: пометить выделенное / вернуться из корзины."""
        if self._mode == 'trash':
            self._toggle_trash_mode()
            return
        rel = self.get_selected_rel()
        if not rel:
            messagebox.showinfo(
                'Корзина',
                'Сначала выделите файл в списке, потом нажмите кнопку.',
            )
            return
        self._mark_deleted(rel)
        self._toggle_trash_mode()

    def _toggle_trash_mode(self):
        """Переключить отображение: хранилище <-> корзина."""
        self._mode = 'trash' if self._mode == 'normal' else 'normal'
        self._col_titles = (
            self._col_titles_trash if self._mode == 'trash'
            else self._col_titles_normal
        )
        self._btn_trash.config(text='📂' if self._mode == 'trash' else '🗑')
        self._update_headings()
        self.refresh()

    def _refresh_trash(self):
        """Заполнить таблицу файлами, помеченными на удаление."""
        prev_iid = self._remember_selection()
        self._clear_table()

        for entry in self._trash.list_deleted():
            path = entry['path']
            changed = self._trash.changed_since_mark(path)
            status = '⚠ Изменён' if changed else 'Помечен'
            size = entry.get('size', 0)
            marked = entry.get('marked_at', '').replace('T', ' ')
            self.tree.insert('', tk.END, iid=path, values=(
                '',
                path,
                status,
                f'{size} Б',
                marked,
            ))

        self._restore_selection(prev_iid)

    def _remember_selection(self):
        """Запомнить текущее выделение (iid = rel_path)."""
        sel = self.tree.selection()
        return sel[0] if sel else ''

    def _clear_table(self):
        """Удалить все строки таблицы."""
        for item in self.tree.get_children():
            self.tree.delete(item)

    def _restore_selection(self, prev_iid):
        """Восстановить выделение, если строка ещё существует."""
        if prev_iid and self.tree.exists(prev_iid):
            self.tree.selection_set(prev_iid)

    # ------------------------------------------------------------------
    # Операции корзины
    # ------------------------------------------------------------------

    def _mark_deleted(self, rel):
        """Пометить файл на удаление (скрыть из хранилища)."""
        target = self._to_project_rel(rel)
        if not self._trash.mark_deleted(target):
            messagebox.showerror(
                'Ошибка',
                f'Файл не найден или уже помечен:\n{target}',
            )
            return
        self.refresh()

    def _restore(self, rel):
        """Вернуть файл из корзины в хранилище."""
        if not self._trash.restore(rel):
            messagebox.showwarning('Внимание', 'Запись не найдена.')
            return
        self.refresh()

    def _delete_permanently(self, rel):
        """Удалить файл окончательно после подтверждения."""
        if self._trash.changed_since_mark(rel):
            msg = (
                'Файл был изменён после пометки на удаление.\n'
                'Изменения могут быть потеряны.\n\n'
                'Удалить окончательно?'
            )
        else:
            msg = 'Удалить файл окончательно?\n(Действие нельзя отменить.)'
        if not messagebox.askyesno('Подтверждение удаления', msg):
            return
        if not self._trash.permanent_delete(rel):
            messagebox.showerror('Ошибка', 'Не удалось удалить файл.')
            return
        self.refresh()

    # ------------------------------------------------------------------
    # Обработчики
    # ------------------------------------------------------------------

    def _on_right_click(self, event):
        """Правая кнопка: контекстное меню в зависимости от режима."""
        iid = self.tree.identify_row(event.y)
        if not iid:
            return None
        self.tree.selection_set(iid)

        menu = tk.Menu(self.frame, tearoff=0)
        if self._mode == 'normal':
            menu.add_command(
                label='📖 Показать',
                command=lambda: self._show_file(iid),
            )
            menu.add_command(
                label='✏ Редактировать',
                command=lambda: self._open_editor(iid),
            )
            menu.add_separator()
            menu.add_command(
                label='🗑 Пометить на удаление',
                command=lambda: self._mark_deleted(iid),
            )
        else:
            menu.add_command(
                label='✅ Вернуть в хранилище',
                command=lambda: self._restore(iid),
            )
            menu.add_separator()
            menu.add_command(
                label='❌ Удалить окончательно',
                command=lambda: self._delete_permanently(iid),
            )
        menu.post(event.x_root, event.y_root)
        return 'break'

    def _show_file(self, rel):
        """Показать файл: Читалка для md, превью для остального."""
        full = os.path.join(self._vm.vault_root, rel)
        if self._on_show_selected:
            self._on_show_selected(full, rel)
        elif self._on_file_selected:
            self._on_file_selected(full, rel)

    def _open_editor(self, rel):
        """Передать файл в Редактор (через колбэк files_tab)."""
        full = os.path.join(self._vm.vault_root, rel)
        if self._on_edit_selected:
            self._on_edit_selected(full, rel)
        else:
            messagebox.showinfo('Редактор', 'Редактирование не подключено.')

    def _on_double_click(self, event):
        """Двойной клик: открыть файл в Редакторе."""
        if self._mode == 'trash':
            return 'break'
        sel = self.tree.selection()
        if not sel:
            return None
        rel = sel[0]
        full_path = self.get_selected_full()
        if not full_path:
            return 'break'
        if self._on_edit_selected:
            self._on_edit_selected(full_path, rel)
        elif self._on_file_selected:
            self._on_file_selected(full_path, rel)
        return 'break'  # отключаем встроенное поведение

    def _on_select(self, event):
        """Одиночный клик: превью файла и активация кнопки редактора."""
        sel = self.tree.selection()
        if not sel:
            if self._on_selection_changed:
                self._on_selection_changed('', False)
            return
        if self._mode == 'trash':
            # В корзине редактор не активируем (путь не файл хранилища)
            if self._on_selection_changed:
                self._on_selection_changed(sel[0], False)
            return
        if self._on_selection_changed:
            self._on_selection_changed(sel[0], True)
        full_path = self.get_selected_full()
        if full_path and self._on_file_selected:
            self._on_file_selected(full_path, sel[0])
