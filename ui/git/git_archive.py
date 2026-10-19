# -*- coding: utf-8 -*-
"""Логика архивации вкладки «Git».

Вынесено из ui/git_tab.py (рефакторинг 2026-10-17).
Добавлена кнопка «📦 Полный архив» (2026-10-17).

Что здесь:
- run_archive(gui)        — создать delta-архив;
- on_archive_result(...)  — показать результат delta;
- run_full_archive(gui)   — создать полный архив;
- on_full_archive_result  — показать результат full.

Логика архивации — в core.archive_flow (do_archive_once /
do_full_archive_once) и core.archive / core.archive_full.
"""

import tkinter as tk
from tkinter import messagebox


# ---------------------------------------------------------------------------
# Delta-архив
# ---------------------------------------------------------------------------

def run_archive(gui):
    """Создать delta-архив изменённых файлов (в фоне)."""
    from ui.spinner import start_spinner
    from ui.git.git_output import clear_git_output

    start_spinner(gui.git_status, 'Архив', color='#27ae60')
    clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Архивация изменённых файлов...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    import threading
    import os
    from core.archive import ArchiveReason
    from core.archive_flow import do_archive_once

    project_root = gui.agent.cwd or os.getcwd()
    settings_snapshot = dict(gui.settings_data)

    def worker():
        with gui.agent.busy_context('архив'):
            try:
                result = do_archive_once(
                    project_root,
                    settings_snapshot,
                    ArchiveReason.MANUAL,
                )
            except Exception as e:
                gui.root.after(0, on_archive_error, gui, f'flow: {e}', None)
                return

        if result.stage == 'empty':
            gui.root.after(0, on_archive_empty, gui)
            return

        gui.root.after(0, on_archive_result, gui, result)

    threading.Thread(target=worker, daemon=True).start()


def on_archive_empty(gui):
    """Изменений нет — архивировать нечего."""
    from ui.spinner import stop_spinner
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Изменений нет — архивировать нечего.\n', 'dim')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)
    stop_spinner(gui.git_status, text='Нечего архивировать', color='#95a5a6')


def on_archive_error(gui, message, result):
    """Ошибка архивации."""
    from ui.spinner import stop_spinner
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, f'Ошибка: {message}\n', 'fail')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)
    stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')


def on_archive_result(gui, result):
    """Показать результат delta-архивации."""
    from ui.spinner import stop_spinner
    out = gui.git_output
    out.config(state=tk.NORMAL)
    
    # Локальный путь
    if result.archive_path:
        out.insert(tk.END, 'Delta-архив создан.\n', 'ok')
        out.insert(tk.END, f'  {result.archive_path}\n', 'path')
    
    # Путь в облаке
    if result.cloud_path:
        out.insert(tk.END, 'Скопирован в облако.\n', 'ok')
        out.insert(tk.END, f'  {result.cloud_path}\n', 'path')

    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)
    
    stop_spinner(gui.git_status, text='Готов', color='#2ecc71')

    # Всплывающее окно (с возможностью копирования)
    _show_archive_result_dialog(gui, "Delta-архив", result.archive_path, result.cloud_path)


# ---------------------------------------------------------------------------
# Полный архив
# ---------------------------------------------------------------------------

def run_full_archive(gui):
    """Создать полный архив проекта (в фоне)."""
    from ui.spinner import start_spinner
    from ui.git.git_output import clear_git_output

    start_spinner(gui.git_status, 'Полный архив', color='#16a085')
    clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Создание полного архива проекта...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    import threading
    import os
    from core.archive_flow import do_full_archive_once

    project_root = gui.agent.cwd or os.getcwd()
    settings_snapshot = dict(gui.settings_data)

    def worker():
        with gui.agent.busy_context('архив'):
            try:
                result = do_full_archive_once(
                    project_root,
                    settings_snapshot,
                )
            except Exception as e:
                gui.root.after(0, on_archive_error, gui, f'flow: {e}', None)
                return

        gui.root.after(0, on_full_archive_result, gui, result)

    threading.Thread(target=worker, daemon=True).start()


def on_full_archive_result(gui, result):
    """Показать результат полного архива."""
    from ui.spinner import stop_spinner
    out = gui.git_output
    out.config(state=tk.NORMAL)
    
    # Локальный путь
    if result.archive_path:
        out.insert(tk.END, 'Полный архив создан.\n', 'ok')
        out.insert(tk.END, f'  {result.archive_path}\n', 'path')
    
    # Путь в облаке
    if result.cloud_path:
        out.insert(tk.END, 'Скопирован в облако.\n', 'ok')
        out.insert(tk.END, f'  {result.cloud_path}\n', 'path')

    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)
    
    stop_spinner(gui.git_status, text='Готов', color='#2ecc71')

    # Всплывающее окно (с возможностью копирования)
    _show_archive_result_dialog(gui, "Полный архив", result.archive_path, result.cloud_path)


def _show_archive_result_dialog(gui, title, local_path, cloud_path):
    """Показать кастомное окно с путями к архиву (с нативным копированием)."""
    from ui.text_helpers import attach_context_menu, attach_copy_select_bindings
    
    win = tk.Toplevel(gui.root)
    win.title(title)
    win.geometry("620x220")
    win.transient(gui.root)
    win.grab_set()
    win.configure(bg='#ecf0f1')

    def _make_path_widget(parent, label_text, path_str):
        tk.Label(
            parent, text=label_text, font=('Segoe UI', 10, 'bold'), 
            bg='#ecf0f1', fg='#2c3e50'
        ).pack(anchor='w', padx=10, pady=(10, 2))
        
        # Используем tk.Text (в одну строку) вместо tk.Entry
        text_box = tk.Text(
            parent, height=1, width=80, font=('Consolas', 10),
            bg='white', fg='#2c3e50', bd=1, relief=tk.SOLID, padx=5, pady=3,
            highlightthickness=0
        )
        text_box.insert('1.0', str(path_str) if path_str else '—')
        text_box.pack(padx=10, fill=tk.X)
        
        # Блокируем ввод, но разрешаем выделение мышкой
        text_box.bind('<Key>', lambda e: 'break')
        
        # Подключаем наши хелперы (контекстное меню и Ctrl+C/V/A)
        attach_copy_select_bindings(text_box, gui.root)
        attach_context_menu(text_box, gui.root)
        
        return text_box

    _make_path_widget(win, "Локальный архив:", local_path)
    if cloud_path:
        _make_path_widget(win, "Копия в облаке:", cloud_path)

    tk.Button(
        win, text="Закрыть", command=win.destroy, 
        bg='#3498db', fg='white', bd=0, padx=20, pady=5, cursor='hand2'
    ).pack(pady=20)
    
    # Автоматически копируем локальный путь в буфер при открытии
    try:
        gui.root.clipboard_clear()
        gui.root.clipboard_append(str(local_path))
    except Exception:
        pass