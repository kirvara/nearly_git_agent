# -*- coding: utf-8 -*-
"""Диалог настроек интерфейса (Файлы, Редактор, Уведомления)."""

import tkinter as tk
from tkinter import ttk

from core import settings as app_settings


def open_interface_settings_dialog(gui):
    """Открыть окно настроек интерфейса."""
    dlg = tk.Toplevel(gui.root)
    dlg.title('Настройки: Интерфейс')
    dlg.geometry('550x500')
    dlg.transient(gui.root)
    dlg.resizable(False, False)
    dlg.configure(bg='#ecf0f1')

    # ==================== Переменные ====================
    # Файлы
    files_show_hidden_var = tk.BooleanVar(value=bool(gui.settings_data.get('files_show_hidden', False)))
    files_expand_level_var = tk.IntVar(value=int(gui.settings_data.get('files_expand_level', 1)))
    
    # Редактор
    editor_read_only_var = tk.BooleanVar(value=bool(gui.settings_data.get('editor_read_only', False)))
    console_clear_var = tk.BooleanVar(value=bool(gui.settings_data.get('console_clear_before_show', True)))
    
    # Уведомления
    notify_statusbar_var = tk.BooleanVar(value=bool(gui.settings_data.get('notify_statusbar', True)))
    notify_messagebox_var = tk.BooleanVar(value=bool(gui.settings_data.get('notify_messagebox', True)))

    def _save():
        gui.settings_data['files_show_hidden'] = files_show_hidden_var.get()
        gui.settings_data['files_expand_level'] = files_expand_level_var.get()
        gui.settings_data['editor_read_only'] = editor_read_only_var.get()
        gui.settings_data['console_clear_before_show'] = console_clear_var.get()
        gui.settings_data['notify_statusbar'] = notify_statusbar_var.get()
        gui.settings_data['notify_messagebox'] = notify_messagebox_var.get()
        
        app_settings.save_settings(gui.settings_data)
        
        # Мгновенное применение настройки «Показывать служебные папки»
        if hasattr(gui, 'files_tree_widget'):
            try:
                gui.files_tree_widget.apply_show_hidden(files_show_hidden_var.get())
            except Exception:
                pass
                
        dlg.destroy()

    # ==================== UI ====================
    tk.Label(dlg, text='Настройки интерфейса', font=('Segoe UI', 14, 'bold'), bg='#ecf0f1').pack(pady=(15, 10), padx=20, anchor='w')

    # --- Блок: Файлы ---
    frame1 = tk.LabelFrame(dlg, text='Файлы', bg='#ecf0f1', font=('Segoe UI', 10, 'bold'), padx=10, pady=10)
    frame1.pack(fill=tk.X, padx=20, pady=5)

    tk.Checkbutton(frame1, text='Показывать служебные папки', variable=files_show_hidden_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w').pack(fill=tk.X)
    
    row = tk.Frame(frame1, bg='#ecf0f1')
    row.pack(fill=tk.X, pady=2)
    tk.Label(row, text='Разворачивать на, ур:', bg='#ecf0f1', font=('Segoe UI', 10)).pack(side=tk.LEFT)
    tk.Spinbox(row, from_=0, to=5, textvariable=files_expand_level_var, width=5, font=('Consolas', 10)).pack(side=tk.LEFT, padx=5)
    tk.Label(row, text='(0–5)', bg='#ecf0f1', fg='#7f8c8d', font=('Segoe UI', 9)).pack(side=tk.LEFT)

    # --- Блок: Редактор ---
    frame2 = tk.LabelFrame(dlg, text='Редактор', bg='#ecf0f1', font=('Segoe UI', 10, 'bold'), padx=10, pady=10)
    frame2.pack(fill=tk.X, padx=20, pady=5)

    tk.Checkbutton(frame2, text='Только чтение', variable=editor_read_only_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w').pack(fill=tk.X)
    tk.Checkbutton(frame2, text='Очищать консоль перед выводом листинга', variable=console_clear_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w').pack(fill=tk.X)

    # --- Блок: Уведомления ---
    frame3 = tk.LabelFrame(dlg, text='Уведомления', bg='#ecf0f1', font=('Segoe UI', 10, 'bold'), padx=10, pady=10)
    frame3.pack(fill=tk.X, padx=20, pady=5)

    tk.Checkbutton(frame3, text='Статус-бар', variable=notify_statusbar_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w').pack(fill=tk.X)
    tk.Checkbutton(frame3, text='Всплывающее окно', variable=notify_messagebox_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w').pack(fill=tk.X)

    # Кнопки
    btn_frame = tk.Frame(dlg, bg='#ecf0f1')
    btn_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=20, padx=20)
    
    tk.Button(
        btn_frame, text='Отмена', command=dlg.destroy, 
        bg='#95a5a6', fg='white', font=('Segoe UI', 10), padx=15, bd=0, cursor='hand2'
    ).pack(side=tk.RIGHT, padx=5)
    
    tk.Button(
        btn_frame, text='Сохранить', command=_save, 
        bg='#27ae60', fg='white', font=('Segoe UI', 10), padx=15, bd=0, cursor='hand2'
    ).pack(side=tk.RIGHT, padx=5)

    dlg.grab_set()
    gui.root.wait_window(dlg)