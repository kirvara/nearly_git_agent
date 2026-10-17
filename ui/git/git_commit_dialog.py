# -*- coding: utf-8 -*-
"""Диалог выбора файлов для коммита.

Вынесено из ui/git_tab.py (рефакторинг 2026-10-17).

Что здесь:
- ask_files_for_commit(gui) — показать диалог со списком изменённых
  файлов и чек-боксами (раньше — _ask_files_for_commit).

Возвращает:
- list[str] — выбранные файлы;
- None — пользователь отменил;
- [] — ничего не выбрано.

Что НЕ здесь: сам коммит (git_commit), генерация (git_commit).
"""

import tkinter as tk
from tkinter import ttk, messagebox

from core import git_ops


def ask_files_for_commit(gui):
    """Диалог выбора файлов для коммита (раньше — _ask_files_for_commit)."""
    status_result = git_ops.run_command(
        ['git', 'status', '--porcelain'], cwd=gui.agent.cwd
    )
    if not status_result.get('success'):
        messagebox.showerror('Ошибка', 'Не удалось получить список файлов')
        return None

    raw = (status_result.get('stdout') or '')
    files = []
    for line in raw.splitlines():
        if len(line) > 3:
            path = line[3:].strip().strip('"')
            files.append(path)

    if not files:
        messagebox.showinfo('Информация', 'Нет изменений для коммита')
        return None

    dialog = tk.Toplevel(gui.root)
    dialog.title('Подтверждение коммита')
    dialog.geometry('600x400')
    dialog.transient(gui.root)
    dialog.grab_set()
    dialog.configure(bg='#ecf0f1')

    tk.Label(
        dialog,
        text='Выберите файлы для коммита:',
        font=('Segoe UI', 10, 'bold'),
        bg='#ecf0f1',
    ).pack(anchor='w', padx=10, pady=(10, 5))

    scroll_frame = tk.Frame(dialog, bg='#ecf0f1')
    scroll_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

    canvas = tk.Canvas(scroll_frame, bg='#ecf0f1', highlightthickness=0)
    scrollbar = ttk.Scrollbar(scroll_frame, orient=tk.VERTICAL, command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)

    inner = tk.Frame(canvas, bg='#ecf0f1')
    canvas.create_window((0, 0), window=inner, anchor='nw')

    inner.bind(
        '<Configure>',
        lambda e: canvas.configure(scrollregion=canvas.bbox('all'))
    )

    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    vars_list = []
    for path in files:
        row = tk.Frame(inner, bg='#ecf0f1')
        row.pack(fill=tk.X, anchor='w', pady=1)

        var = tk.BooleanVar(value=True)

        tk.Label(
            row,
            text=path,
            font=('Consolas', 10),
            bg='#ecf0f1',
            anchor='w',
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Checkbutton(
            row,
            variable=var,
            bg='#ecf0f1',
        ).pack(side=tk.RIGHT)

        vars_list.append((path, var))

    btn_frame = tk.Frame(dialog, bg='#ecf0f1')
    btn_frame.pack(fill=tk.X, padx=10, pady=10)

    result_holder = {'files': None}

    def on_commit():
        selected = [p for p, v in vars_list if v.get()]
        result_holder['files'] = selected
        dialog.destroy()

    def on_cancel():
        result_holder['files'] = None
        dialog.destroy()

    tk.Button(
        btn_frame,
        text='Отмена',
        command=on_cancel,
        bg='#95a5a6',
        fg='white',
        font=('Segoe UI', 10),
        padx=15,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.RIGHT, padx=5)

    tk.Button(
        btn_frame,
        text='Коммит',
        command=on_commit,
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.RIGHT, padx=5)

    def select_all():
        for _, v in vars_list:
            v.set(True)

    def select_none():
        for _, v in vars_list:
            v.set(False)

    tk.Button(
        btn_frame,
        text='Все',
        command=select_all,
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10),
        padx=15,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.LEFT, padx=5)

    tk.Button(
        btn_frame,
        text='Ничего',
        command=select_none,
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10),
        padx=15,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.LEFT, padx=5)

    dialog.wait_window()
    return result_holder['files']