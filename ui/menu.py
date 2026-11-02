# -*- coding: utf-8 -*-
"""Главное меню NearlyGitAgent GUI.

Вынесено из ui/gui.py (рефакторинг 2026-10-23).

- create_menu(gui) — построить menubar (Файл/Правка/Архивация/Помощь);
- run_archive_from_menu(gui) — создать дельта-архив;
- run_full_archive_from_menu(gui) — создать полный архив.
"""

import tkinter as tk


def create_menu(gui):
    """Создать главное меню в gui.root."""
    menubar = tk.Menu(gui.root)
    gui.root.config(menu=menubar)

    file_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label='Файл', menu=file_menu)
    file_menu.add_command(label='Выход', command=gui.on_closing)
    file_menu.add_separator()
    file_menu.add_command(
        label='Перезапуск программы',
        command=gui._on_restart,
        accelerator='Ctrl+F5',
    )

    edit_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label='Правка', menu=edit_menu)
    edit_menu.add_command(label='Вырезать', command=gui.edit_cut, accelerator='Ctrl+X')
    edit_menu.add_command(label='Копировать', command=gui.edit_copy, accelerator='Ctrl+C')
    edit_menu.add_command(label='Вставить', command=gui.edit_paste, accelerator='Ctrl+V')
    edit_menu.add_separator()
    edit_menu.add_command(label='Выделить всё', command=gui.edit_select_all, accelerator='Ctrl+A')
    edit_menu.add_separator()
    edit_menu.add_command(label='Найти в выводе', command=gui.show_find_panel, accelerator='Ctrl+F')
    edit_menu.add_command(label='Найти далее', command=gui.find_next, accelerator='F3')
    edit_menu.add_command(label='Найти ранее', command=gui.find_prev, accelerator='Shift+F3')

    # --- Корзина проектов (для вкладки «Проекты») ---
    edit_menu.add_separator()
    edit_menu.add_separator()  # Два разделителя подряд дают толстый отступ
    edit_menu.add_command(label='Корзина: восстановить…',
                          command=lambda: _call_repos(gui, 'restore_from_trash'))
    edit_menu.add_command(label='Корзина: удалить окончательно…',
                          command=lambda: _call_repos(gui, 'purge_from_trash'))
    edit_menu.add_command(label='Корзина: очистить мусор (нет папок)…',
                          command=lambda: _call_repos(gui, 'purge_missing_folders'))
    # Обновление доступности при открытии меню
    edit_menu.configure(postcommand=lambda: _update_trash_items_state(gui, edit_menu))

    archive_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label='Архивация', menu=archive_menu)
    archive_menu.add_command(
        label='Создать дельта-архив',
        command=lambda: run_archive_from_menu(gui),
    )
    archive_menu.add_command(
        label='Создать полный архив',
        command=lambda: run_full_archive_from_menu(gui),
    )

    help_menu = tk.Menu(menubar, tearoff=0)
    menubar.add_cascade(label='Помощь', menu=help_menu)
    help_menu.add_command(label='О программе', command=gui.show_about)


def _get_repos_tab(gui):
    """Найти объект ReposTab в gui по классу, независимо от имени атрибута."""
    # 1. Пробуем известные имена (быстро)
    for name in ('repos_ui', 'repos_tab'):
        tab = getattr(gui, name, None)
        if tab is not None:
            return tab
            
    # 2. Если вдруг переименуют — ищем по классу
    try:
        from ui.repos_tab import ReposTab
        for attr_name in dir(gui):
            try:
                attr = getattr(gui, attr_name)
                if isinstance(attr, ReposTab):
                    return attr
            except Exception:
                pass
    except Exception:
        pass
    return None


def _repos_tab_active(gui) -> bool:
    """Активна ли сейчас вкладка «Проекты»."""
    try:
        # gui.notebook — это ttk.Notebook
        current_tab = gui.notebook.nametowidget(gui.notebook.select())
        # Сравниваем с фреймом вкладки «Проекты»
        return current_tab == gui.tab_repos
    except Exception:
        return False


def _call_repos(gui, method_name: str):
    """Вызвать метод у ReposTab."""
    if not _repos_tab_active(gui):
        return
    tab = _get_repos_tab(gui)
    if tab is None:
        return
    method = getattr(tab, method_name, None)
    if method is not None:
        method()


def _update_trash_items_state(gui, edit_menu):
    """Серые/активные пункты корзины в зависимости от вкладки и наличия записей."""
    tab = _get_repos_tab(gui)
    enabled = _repos_tab_active(gui) and tab is not None

    if not enabled:
        edit_menu.entryconfigure('Корзина: восстановить…', state=tk.DISABLED)
        edit_menu.entryconfigure('Корзина: удалить окончательно…', state=tk.DISABLED)
        edit_menu.entryconfigure('Корзина: очистить мусор (нет папок)…', state=tk.DISABLED)
        return

    try:
        has_trash = tab.has_trash()
    except Exception:
        has_trash = False

    state = tk.NORMAL if has_trash else tk.DISABLED
    edit_menu.entryconfigure('Корзина: восстановить…', state=state)
    edit_menu.entryconfigure('Корзина: удалить окончательно…', state=state)
    edit_menu.entryconfigure('Корзина: очистить мусор (нет папок)…', state=state)


def run_archive_from_menu(gui):
    """Вызов создания дельта-архива из главного меню."""
    from ui.git.git_archive import run_archive
    run_archive(gui)


def run_full_archive_from_menu(gui):
    """Вызов создания полного архива из главного меню."""
    from ui.git.git_archive import run_full_archive
    run_full_archive(gui)