"""Вкладка «Файлы» для NearlyGitAgent GUI."""

import os
import tkinter as tk
from tkinter import messagebox

from core.files import FileSystemExplorer
from core.vault import VaultManager
from ui.editor.preview import PreviewPanel
from ui.files_toolbar import FilesToolbar
from ui.files_trash_dialog import open_trash_dialog
from ui.files_tree import FilesTree
from ui.help_window import HelpWindow
from ui.text_helpers import (
    attach_entry_context_menu,
    attach_entry_copy_bindings,
)
from ui.vault_table import VaultTable

# ---------------------------------------------------------------------------
# Публичная функция
# ---------------------------------------------------------------------------

def build_files_tab(gui):
    """Построить вкладку «Файлы» внутри gui.tab_files."""
    tab = gui.tab_files
    project_root = gui.agent.cwd or os.getcwd()

    explorer = FileSystemExplorer(
        project_root,
        show_hidden=gui.settings_data.get('files_show_hidden', False),
    )
    vault_mgr = VaultManager(project_root)
    state = {'mode': 'project'}

    # ==================== Верхняя панель (тулбар) ====================
    toolbar = FilesToolbar(
        tab, gui,
        on_refresh=lambda: _refresh_current(),
        on_show=lambda: _show_selected(gui),
        on_copy_path=lambda: _copy_selected_path(gui),
        on_editor_toggle=lambda: _open_in_editor(gui),
        on_mode_switch=lambda m: _switch_mode(m),
        on_new=lambda: (
            _create_new_vault_file(gui, vault_mgr, vault_table)
            if state['mode'] == 'vault'
            else _create_new_project_file(gui, explorer, gui.files_tree_widget)
        ),
        on_search=lambda q: _on_search_changed(q),
    )
    toolbar.frame.pack(fill=tk.X)

    # ==================== Панель поиска ====================
    search_frame = tk.Frame(tab, bg='#2c3e50')
    search_frame.pack(fill=tk.X, padx=10, pady=(5, 0))

    tk.Label(
        search_frame, text='Поиск:', bg='#2c3e50', fg='white',
    ).pack(side=tk.LEFT, padx=(0, 5))

    search_var = tk.StringVar()
    search_entry = tk.Entry(search_frame, textvariable=search_var, width=30)
    search_entry.pack(side=tk.LEFT, padx=(0, 10), pady=5)

    attach_entry_context_menu(search_entry, gui.root)
    attach_entry_copy_bindings(search_entry, gui.root)

    # ==================== Панель дерево / превью ====================
    paned = tk.PanedWindow(tab, orient=tk.HORIZONTAL, bg='#ecf0f1',
                           sashwidth=4, sashrelief=tk.RAISED)
    paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

    preview_panel = PreviewPanel(paned, root=gui.root)

    # ==================== Коллбэки (используют toolbar) ====================
    def _on_selection_changed(rel_path, is_file):
        if state['mode'] == 'project':
            toolbar.set_editor_enabled(is_file)

    def _on_vault_selection_changed(rel_path, is_file):
        if state['mode'] == 'vault':
            toolbar.set_editor_enabled(is_file)

    def _on_file_selected(full_path, rel_path):
        preview_panel.show_file(full_path, rel_path)

    def _on_vault_file_selected(full_path, rel_path):
        preview_panel.show_file(full_path, rel_path)

    def _on_vault_show_selected(full_path, rel_path):
        # md — через Читалку (как кнопка «Просмотр» в редакторе),
        # остальное — в панель превью
        if str(full_path).lower().endswith('.md'):
            HelpWindow.open_path(gui.root, full_path)
        else:
            preview_panel.show_file(full_path, rel_path)

    def _on_vault_edit_selected(full_path, rel_path):
        gui.editor_controller.enter(full_path, rel_path)
        try:
            gui.notebook.select(gui.tab_editor)
        except tk.TclError as e:
            print(f"Не удалось переключить вкладку: {e}")

    def _on_folder_selected():
        preview_panel.set_text('Выберите файл, чтобы увидеть содержимое.\n',
                               tag='dim')

    def _on_tree_search_result(results):
        # Обновляем статус-бар только если мы на вкладке "Файлы"
        current_tab = gui.notebook.nametowidget(gui.notebook.select())
        if current_tab == tab:
            if not results:
                if files_tree._search_query:
                    gui.status_bar.config(text='Не найдено')
                else:
                    gui.status_bar.config(text='Готов')
            elif len(results) == 1:
                gui.status_bar.config(text=f'Найден: {results[0]}')
            else:
                gui.status_bar.config(
                    text=f'Найдено совпадений: {len(results)}',
                )

    # ==================== Создаем виджеты ====================
    files_tree = FilesTree(
        paned, explorer, project_root,
        on_file_selected=_on_file_selected,
        on_folder_selected=_on_folder_selected,
        on_selection_changed=_on_selection_changed,
        on_search_result=_on_tree_search_result,
    )

    vault_table = VaultTable(
        paned, project_root,
        on_file_selected=_on_vault_file_selected,
        on_selection_changed=_on_vault_selection_changed,
        on_edit_selected=_on_vault_edit_selected,
        on_show_selected=_on_vault_show_selected,
    )

    # ==================== Логика режимов ====================
    def _switch_mode(new_mode):
        if new_mode == state['mode']:
            return

        if (hasattr(gui, 'editor_controller')
                and not gui.editor_controller.try_close_for_mode_switch()):
            toolbar.set_mode(state['mode'])
            return

        if new_mode == 'project':
            search_frame.pack(fill=tk.X, padx=10, pady=(5, 0), before=paned)
            paned.forget(vault_table.widget)
            paned.add(files_tree.widget, minsize=200,
                      before=preview_panel.widget)
            toolbar.set_mode('project')
        else:
            search_frame.pack_forget()
            paned.forget(files_tree.widget)
            paned.add(vault_table.widget, minsize=200,
                      before=preview_panel.widget)
            toolbar.set_mode('vault')

        state['mode'] = new_mode
        toolbar.set_editor_enabled(False)
        mode_name = 'Проект' if new_mode == 'project' else 'Vault'
        preview_panel.set_text(
            f'Режим: {mode_name}. Выберите файл.\n',
            tag='dim',
        )

        # Сброс поиска при смене режима
        search_var.set('')
        if new_mode == 'project':
            files_tree.set_search_query('')

    def _refresh_current():
        if state['mode'] == 'project':
            files_tree.refresh()
        else:
            vault_table.refresh()

    def _refresh_all():
        """Обновить и дерево Проекта, и таблицу Хранилища разом."""
        files_tree.refresh()
        vault_table.refresh()

    def _on_search_changed(query):
        if state['mode'] == 'project':
            files_tree.set_search_query(query)
        # В Vault поиск работает внутри таблицы (свой), здесь ничего не делаем

    # Привязка события к полю ввода
    search_entry.bind('<KeyRelease>', lambda e: _on_search_changed(
        search_var.get(),
    ))

    # ==================== Сборка paned ====================
    paned.add(files_tree.widget, minsize=200)
    paned.add(preview_panel.widget, minsize=200)
    vault_table.refresh()

    # ==================== Сохраняем ссылки ====================
    gui.files_explorer = explorer
    gui.files_toolbar = toolbar
    gui.files_tree_widget = files_tree
    gui.files_tree = files_tree.tree
    gui.vault_table = vault_table
    gui.files_preview = preview_panel.text
    gui.files_preview_panel = preview_panel
    gui.files_refresh_all = _refresh_all

    # ==================== Первичное заполнение ====================
    files_tree.refresh()
    toolbar.set_editor_enabled(False)
    preview_panel.set_text(
        'Выберите файл слева, для показа содержимого.\n',
        tag='dim',
    )

    # ==================== Горячие клавиши и меню ====================
    files_tree.tree.bind('<F5>', lambda e: _refresh_current())

    def _on_right_click(event, mode):
        if mode == 'project':
            row = files_tree.identify_row(event.y)
            if row:
                files_tree.selection_set(row)
        else:
            row = vault_table.tree.identify_row(event.y)
            if row:
                vault_table.tree.selection_set(row)
        _show_tree_menu(gui, event, mode)

    files_tree.tree.bind(
        '<Button-3>',
        lambda e: _on_right_click(e, 'project'),
    )
    vault_table.tree.bind(
        '<Button-3>',
        lambda e: _on_right_click(e, 'vault'),
    )


# ---------------------------------------------------------------------------
# Вспомогательные функции для кнопок тулбара
# ---------------------------------------------------------------------------

def _ask_new_filename(parent, title, prompt):
    """Toplevel + tk.Entry с контекстным меню (attach_entry_context_menu)."""
    dlg = tk.Toplevel(parent)
    dlg.title(title)
    dlg.transient(parent)
    dlg.resizable(False, False)

    tk.Label(dlg, text=prompt).grid(row=0, column=0, sticky="w",
                                    padx=10, pady=(10, 0))
    entry = tk.Entry(dlg, width=48)
    entry.grid(row=1, column=0, padx=10, pady=6)
    attach_entry_context_menu(entry, dlg)
    attach_entry_copy_bindings(entry, dlg)
    entry.focus_set()

    result = {"value": None}

    def ok(_=None):
        result["value"] = entry.get().strip() or None
        dlg.destroy()

    def cancel(_=None):
        dlg.destroy()

    btns = tk.Frame(dlg)
    btns.grid(row=2, column=0, pady=(4, 10))
    tk.Button(btns, text="OK", command=ok).pack(side="left", padx=4)
    tk.Button(btns, text="Отмена", command=cancel).pack(side="left", padx=4)

    dlg.bind("<Return>", ok)
    dlg.bind("<Escape>", cancel)
    dlg.grab_set()
    parent.wait_window(dlg)
    return result["value"]


def _create_new_vault_file(gui, vault_mgr, vault_table):
    """Диалог создания нового файла в Vault."""
    # 1. Спрашиваем название — свой диалог с контекстным меню в поле
    title = _ask_new_filename(
        gui.root,
        "Новый файл",
        "Введите название (оно же станет именем файла):",
    )
    if not title:
        return  # Отмена или пустое имя

    # 2. Категория по умолчанию — plans; сменить можно в редакторе (Combobox)
    category = 'plans'

    # 3. Создаем файл
    try:
        item = vault_mgr.create_empty(category=category, title=title)
    except (OSError, ValueError) as e:
        messagebox.showerror(
            "Ошибка",
            f"Не удалось создать файл:\n{e}",
            parent=gui.root,
        )
        return

    # 4. Обновляем таблицу и сразу открываем в редакторе
    vault_table.refresh()
    gui.editor_controller.enter(item.full_path, item.rel_path)
    try:
        gui.notebook.select(gui.tab_editor)
    except tk.TclError as e:
        print(f"Не удалось переключить вкладку: {e}")


def _create_new_project_file(gui, explorer, files_tree):
    """Диалог создания нового пустого файла в проекте.

    Создаёт в выбранной папке (папка → в неё, файл → в его папке,
    ничего не выбрано → корень проекта), обновляет дерево
    и открывает файл в редакторе.
    """
    # 1. Запоминаем «адрес»: куда создавать
    sel_rel = files_tree.get_selected_rel()
    sel_full = files_tree.get_selected_full()

    if sel_rel and sel_full:
        if os.path.isdir(sel_full):
            base_rel = sel_rel                      # выбрана папка — в неё
        elif os.path.isfile(sel_full):
            base_rel = os.path.dirname(sel_rel)     # выбран файл — в его папке
        else:
            base_rel = ''
    else:
        base_rel = ''                               # ничего — в корень

    # 2. Спрашиваем имя
    name = _ask_new_filename(
        gui.root,
        "Новый файл",
        "Имя файла (например, notes.md или script.py):",
    )
    if not name:
        return  # Отмена или пустое имя

    # 3. Валидация имени: только имя файла, без пути
    if name in ('.', '..') or '/' in name or '\\' in name:
        messagebox.showerror(
            "Ошибка",
            "Имя файла не должно содержать путь ('/', '\\', '..').",
            parent=gui.root,
        )
        return

    # 4. Склеиваем rel_path с «адресом»
    rel_path = f"{base_rel}/{name}" if base_rel else name
    root = explorer.root
    full_path = root / rel_path

    # 5. Не перезаписываем существующий файл
    if full_path.exists():
        messagebox.showerror(
            "Ошибка",
            f"Файл уже существует:\n{rel_path}",
            parent=gui.root,
        )
        return

    # 6. Создаём пустой файл
    try:
        full_path.parent.mkdir(parents=True, exist_ok=True)
        with open(full_path, 'x', encoding='utf-8'):
            pass
    except OSError as e:
        messagebox.showerror(
            "Ошибка",
            f"Не удалось создать файл:\n{e}",
            parent=gui.root,
        )
        return

    # 7. Обновляем дерево (refresh сам сбрасывает кэш explorer)
    files_tree.refresh()

    # 8. Переходим в Редактор и открываем созданный файл
    gui.editor_controller.enter(str(full_path), rel_path)
    try:
        gui.notebook.select(gui.tab_editor)
    except tk.TclError as e:
        print(f"Не удалось переключить на вкладку Редактор: {e}")


def _get_active_tree(gui):
    """Возвращает активный виджет (дерево или таблицу)."""
    if hasattr(gui, 'vault_table') and gui.vault_table.tree.winfo_ismapped():
        return gui.vault_table
    return gui.files_tree_widget


def _show_selected(gui):
    tree_widget = _get_active_tree(gui)
    rel = tree_widget.get_selected_rel()
    if not rel:
        return
    full = tree_widget.get_selected_full()
    if not full or not os.path.isfile(full):
        return
    # md — через Читалку (как кнопка «Просмотр» в редакторе),
    # остальное — в панель превью
    if str(full).lower().endswith('.md'):
        HelpWindow.open_path(gui.root, full)
    else:
        gui.files_preview_panel.show_file(full, rel)


def _copy_selected_path(gui):
    tree_widget = _get_active_tree(gui)
    rel = tree_widget.get_selected_rel()
    if not rel:
        return
    try:
        gui.root.clipboard_clear()
        gui.root.clipboard_append(rel)
        gui.status_bar.config(text=f'Скопирован путь: {rel}')
    except tk.TclError as e:
        print(f"Не удалось скопировать путь: {e}")


def _open_in_editor(gui):
    tree_widget = _get_active_tree(gui)
    rel = tree_widget.get_selected_rel()
    full = tree_widget.get_selected_full()

    if not rel or not full or not os.path.isfile(full):
        messagebox.showwarning(
            'Редактор',
            'Сначала выберите файл в списке.',
            parent=gui.root,
        )
        return

    gui.editor_controller.enter(full, rel)
    try:
        gui.notebook.select(gui.tab_editor)
    except tk.TclError as e:
        print(f"Не удалось переключить вкладку: {e}")


def _show_tree_menu(gui, event, mode):
    """Контекстное меню дерева/таблицы с учётом текущего режима."""
    menu = tk.Menu(gui.root, tearoff=0)
    menu.add_command(label='Показать', command=lambda: _show_selected(gui))
    menu.add_command(label='Открыть в системе', state=tk.DISABLED)
    menu.add_separator()
    menu.add_command(label='Копировать путь',
                     command=lambda: _copy_selected_path(gui))
    menu.add_separator()
    menu.add_command(label='Обновить',
                     command=lambda: gui.files_refresh_all())
    # Пункт корзины уместен только в режиме Хранилища
    if mode == 'vault':
        menu.add_separator()
        menu.add_command(
            label='Корзина Хранилища…',
            command=lambda: open_trash_dialog(
                gui.root,
                gui.agent.cwd or os.getcwd(),
                on_changed=gui.files_refresh_all,
            ),
        )
    try:
        menu.tk_popup(event.x_root, event.y_root)
    finally:
        menu.grab_release()
