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
    """Показать окно с путями к архиву (с возможностью копирования)."""
    win = tk.Toplevel(gui.root)
    win.title(title)
    win.geometry("600x200")
    win.transient(gui.root)
    win.grab_set()

    tk.Label(win, text="Локальный архив:", font=('Segoe UI', 10, 'bold')).pack(anchor='w', padx=10, pady=(10, 2))
    entry_local = tk.Entry(win, width=80)
    entry_local.insert(0, str(local_path) if local_path else '—')
    entry_local.config(state='readonly')
    entry_local.pack(padx=10, fill=tk.X)

    if cloud_path:
        tk.Label(win, text="Копия в облаке:", font=('Segoe UI', 10, 'bold')).pack(anchor='w', padx=10, pady=(10, 2))
        entry_cloud = tk.Entry(win, width=80)
        entry_cloud.insert(0, str(cloud_path))
        entry_cloud.config(state='readonly')
        entry_cloud.pack(padx=10, fill=tk.X)

    tk.Button(win, text="Закрыть", command=win.destroy, bg='#3498db', fg='white', bd=0, padx=20, pady=5).pack(pady=15)
    
    # Автоматически копируем локальный путь в буфер при открытии
    try:
        gui.root.clipboard_clear()
        gui.root.clipboard_append(str(local_path))
    except Exception:
        pass