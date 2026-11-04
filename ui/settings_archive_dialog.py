# -*- coding: utf-8 -*-
"""Диалог настроек архивации (перенесено из вкладки «Настройки»)."""

import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from core import settings as app_settings


JOURNAL_ENTRIES_CHOICES = [20, 10, 5, 0]


def open_archive_settings_dialog(gui):
    """Открыть окно настроек архивации."""
    dlg = tk.Toplevel(gui.root)
    dlg.title('Настройки: Архивация')
    dlg.geometry('650x600')
    dlg.transient(gui.root)
    dlg.resizable(False, False)
    dlg.configure(bg='#ecf0f1')

    # ==================== Переменные ====================
    # Архив
    archive_enabled_var = tk.BooleanVar(value=bool(gui.settings_data.get('archive_enabled', True)))
    interval_var = tk.IntVar(value=int(gui.settings_data.get('archive_interval_minutes', 60)))
    snooze_var = tk.IntVar(value=int(gui.settings_data.get('archive_snooze_minutes', 15)))
    on_close_var = tk.BooleanVar(value=bool(gui.settings_data.get('archive_on_close', True)))
    on_close_ask_var = tk.BooleanVar(value=bool(gui.settings_data.get('archive_on_close_ask', True)))
    prune_enabled_var = tk.BooleanVar(value=bool(gui.settings_data.get('archive_prune_enabled', False)))
    prune_keep_var = tk.IntVar(value=int(gui.settings_data.get('archive_prune_keep', 20)))
    
    # Облако
    cloud_enabled_var = tk.BooleanVar(value=bool(gui.settings_data.get('cloud_enabled', False)))
    cloud_dir_var = tk.StringVar(value=str(gui.settings_data.get('cloud_dir', '')))
    
    # Журнал
    journal_var = tk.StringVar(value=str(gui.settings_data.get('journal_max_entries', 20)))

    def _save():
        gui.settings_data['archive_enabled'] = archive_enabled_var.get()
        gui.settings_data['archive_interval_minutes'] = interval_var.get()
        gui.settings_data['archive_snooze_minutes'] = snooze_var.get()
        gui.settings_data['archive_on_close'] = on_close_var.get()
        gui.settings_data['archive_on_close_ask'] = on_close_ask_var.get()
        gui.settings_data['archive_prune_enabled'] = prune_enabled_var.get()
        gui.settings_data['archive_prune_keep'] = prune_keep_var.get()
        
        gui.settings_data['cloud_enabled'] = cloud_enabled_var.get()
        gui.settings_data['cloud_dir'] = cloud_dir_var.get().strip()
        
        try:
            gui.settings_data['journal_max_entries'] = int(journal_var.get())
        except ValueError:
            gui.settings_data['journal_max_entries'] = 20
            
        app_settings.save_settings(gui.settings_data)
        dlg.destroy()

    # ==================== UI ====================
    tk.Label(dlg, text='Настройки архивации', font=('Segoe UI', 14, 'bold'), bg='#ecf0f1').pack(pady=(15, 10), padx=20, anchor='w')

    # --- Блок: Архивация ---
    frame1 = tk.LabelFrame(dlg, text='Авто-архивация', bg='#ecf0f1', font=('Segoe UI', 10, 'bold'), padx=10, pady=10)
    frame1.pack(fill=tk.X, padx=20, pady=5)

    tk.Checkbutton(frame1, text='Включить авто-архивацию по таймеру', variable=archive_enabled_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w').pack(fill=tk.X)
    
    row = tk.Frame(frame1, bg='#ecf0f1')
    row.pack(fill=tk.X, pady=2)
    tk.Label(row, text='Интервал, мин:', bg='#ecf0f1', font=('Segoe UI', 10)).pack(side=tk.LEFT)
    tk.Spinbox(row, from_=15, to=120, increment=5, textvariable=interval_var, width=5, font=('Consolas', 10)).pack(side=tk.LEFT, padx=5)
    tk.Label(row, text='(15–120)', bg='#ecf0f1', fg='#7f8c8d', font=('Segoe UI', 9)).pack(side=tk.LEFT)

    row = tk.Frame(frame1, bg='#ecf0f1')
    row.pack(fill=tk.X, pady=2)
    tk.Label(row, text='Отложить, мин:', bg='#ecf0f1', font=('Segoe UI', 10)).pack(side=tk.LEFT)
    tk.Spinbox(row, from_=5, to=120, increment=5, textvariable=snooze_var, width=5, font=('Consolas', 10)).pack(side=tk.LEFT, padx=5)
    tk.Label(row, text='(5–120)', bg='#ecf0f1', fg='#7f8c8d', font=('Segoe UI', 9)).pack(side=tk.LEFT)

    # --- Блок: При закрытии ---
    frame2 = tk.LabelFrame(dlg, text='При закрытии', bg='#ecf0f1', font=('Segoe UI', 10, 'bold'), padx=10, pady=10)
    frame2.pack(fill=tk.X, padx=20, pady=5)

    tk.Checkbutton(frame2, text='Архивировать при закрытии', variable=on_close_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w').pack(fill=tk.X)
    tk.Checkbutton(frame2, text='    Спрашивать при закрытии', variable=on_close_ask_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w').pack(fill=tk.X)

    # --- Блок: Ротация ---
    frame3 = tk.LabelFrame(dlg, text='Ротация', bg='#ecf0f1', font=('Segoe UI', 10, 'bold'), padx=10, pady=10)
    frame3.pack(fill=tk.X, padx=20, pady=5)

    tk.Checkbutton(frame3, text='Удалять старые архивы', variable=prune_enabled_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w').pack(fill=tk.X)
    
    row = tk.Frame(frame3, bg='#ecf0f1')
    row.pack(fill=tk.X, pady=2)
    tk.Label(row, text='Хранить, шт:', bg='#ecf0f1', font=('Segoe UI', 10)).pack(side=tk.LEFT)
    tk.Spinbox(row, from_=1, to=1000, textvariable=prune_keep_var, width=5, font=('Consolas', 10)).pack(side=tk.LEFT, padx=5)

    # --- Блок: Облако ---
    frame4 = tk.LabelFrame(dlg, text='Облако', bg='#ecf0f1', font=('Segoe UI', 10, 'bold'), padx=10, pady=10)
    frame4.pack(fill=tk.X, padx=20, pady=5)

    tk.Checkbutton(frame4, text='Копировать в облако', variable=cloud_enabled_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w').pack(fill=tk.X)

    cloud_block = tk.Frame(frame4, bg='#ecf0f1')
    cloud_block.pack(fill=tk.X, pady=(5, 0))
    
    row = tk.Frame(cloud_block, bg='#ecf0f1')
    row.pack(fill=tk.X)
    
    tk.Label(row, text='Папка:', bg='#ecf0f1', font=('Segoe UI', 10)).pack(side=tk.LEFT)
    entry = tk.Entry(row, textvariable=cloud_dir_var, font=('Consolas', 10), width=40)
    entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
    
    tk.Button(row, text='Обзор…', command=lambda: _choose_dir(dlg, cloud_dir_var), bg='#3498db', fg='white', font=('Segoe UI', 9), bd=0, padx=10).pack(side=tk.LEFT, padx=2)
    
    status_lbl = tk.Label(cloud_block, text='', bg='#ecf0f1', font=('Segoe UI', 9), anchor='w')
    status_lbl.pack(fill=tk.X, pady=(2, 0))
    
    # Обновление видимости блока облака
    def _update_cloud_vis(*args):
        if cloud_enabled_var.get():
            cloud_block.pack(fill=tk.X, pady=(5, 0))
            _update_status()
        else:
            cloud_block.pack_forget()
            
    def _update_status(*args):
        path = cloud_dir_var.get().strip()
        if not path:
            status_lbl.config(text='')
        elif os.path.isdir(path):
            status_lbl.config(text='✓ Папка найдена', fg='#27ae60')
        else:
            status_lbl.config(text='✗ Папка не найдена', fg='#e74c3c')

    cloud_enabled_var.trace_add('write', _update_cloud_vis)
    cloud_dir_var.trace_add('write', _update_status)

    # --- Блок: Журнал ---
    frame5 = tk.Frame(dlg, bg='#ecf0f1')
    frame5.pack(fill=tk.X, padx=20, pady=(15, 5))
    
    tk.Label(frame5, text='Журнал неудач, записей:', bg='#ecf0f1', font=('Segoe UI', 10)).pack(side=tk.LEFT)
    combo = ttk.Combobox(frame5, textvariable=journal_var, values=[str(v) for v in JOURNAL_ENTRIES_CHOICES], state='readonly', width=5, font=('Consolas', 10))
    combo.pack(side=tk.LEFT, padx=5)
    tk.Label(frame5, text='(0 — выключить)', bg='#ecf0f1', fg='#7f8c8d', font=('Segoe UI', 9)).pack(side=tk.LEFT)

    # Кнопки
    btn_frame = tk.Frame(dlg, bg='#ecf0f1')
    btn_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=20, padx=20)
    
    tk.Button(btn_frame, text='Отмена', command=dlg.destroy, bg='#95a5a6', fg='white', font=('Segoe UI', 10), padx=15, bd=0, cursor='hand2').pack(side=tk.RIGHT, padx=5)
    tk.Button(btn_frame, text='Сохранить', command=_save, bg='#27ae60', fg='white', font=('Segoe UI', 10), padx=15, bd=0, cursor='hand2').pack(side=tk.RIGHT, padx=5)

    # Инициализация видимости
    _update_cloud_vis()

    dlg.grab_set()
    gui.root.wait_window(dlg)


def _choose_dir(parent, dir_var):
    current = dir_var.get().strip()
    initial = current if os.path.isdir(current) else os.path.expanduser('~')
    chosen = filedialog.askdirectory(title='Выберите папку облака', initialdir=initial, mustexist=False, parent=parent)
    if chosen:
        dir_var.set(chosen)