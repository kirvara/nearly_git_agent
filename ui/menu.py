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


def run_archive_from_menu(gui):
    """Вызов создания дельта-архива из главного меню."""
    from ui.git.git_archive import run_archive
    run_archive(gui)


def run_full_archive_from_menu(gui):
    """Вызов создания полного архива из главного меню."""
    from ui.git.git_archive import run_full_archive
    run_full_archive(gui)