# ui/settings_commit_dialog.py
"""Диалог настроек коммита (перенесено из вкладки «Настройки»)."""

import tkinter as tk
from tkinter import ttk

from core import settings as app_settings


def open_commit_settings_dialog(gui):
    """Открыть окно настроек коммита."""
    dlg = tk.Toplevel(gui.root)
    dlg.title('Настройки: Коммит')
    dlg.geometry('600x380')
    dlg.transient(gui.root)
    dlg.resizable(False, False)
    dlg.configure(bg='#ecf0f1')

    # Переменные
    confirm_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('confirm_before_commit', False))
    )
    validate_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('validate_commit_form', True))
    )
    body_required_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('commit_body_required', True))
    )
    syntax_mode_var = tk.StringVar(
        value=str(gui.settings_data.get('syntax_check_mode', 'full'))
    )
    tests_before_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('tests_before_commit', False))
    )

    def _save():
        gui.settings_data['confirm_before_commit'] = confirm_var.get()
        gui.settings_data['validate_commit_form'] = validate_var.get()
        gui.settings_data['commit_body_required'] = body_required_var.get()
        gui.settings_data['syntax_check_mode'] = syntax_mode_var.get()
        gui.settings_data['tests_before_commit'] = tests_before_var.get()
        gui.settings_data['suggest_commit_after_tests'] = suggest_var.get()
        app_settings.save_settings(gui.settings_data)
        dlg.destroy()

    # --- UI ---
    tk.Label(
        dlg, text='Настройки коммита', 
        font=('Segoe UI', 14, 'bold'), bg='#ecf0f1'
    ).pack(pady=(15, 15), padx=20, anchor='w')

    # Чекбоксы
    tk.Checkbutton(
        dlg, text='Подтверждать перед коммитом', 
        variable=confirm_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w'
    ).pack(fill=tk.X, padx=20, pady=4)
    
    tk.Checkbutton(
        dlg, text='Проверять заполнение полей формы коммита', 
        variable=validate_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w'
    ).pack(fill=tk.X, padx=20, pady=4)
    
    tk.Checkbutton(
        dlg, text='Требовать тело коммита',
        variable=body_required_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w'
    ).pack(fill=tk.X, padx=20, pady=4)

    tk.Checkbutton(
        dlg, text='Прогонять тесты перед коммитом', 
        variable=tests_before_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w'
    ).pack(fill=tk.X, padx=20, pady=4)

    suggest_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('suggest_commit_after_tests', True))
    )
    
    tk.Checkbutton(
        dlg, text='Предлагать коммит после успешных тестов', 
        variable=suggest_var, bg='#ecf0f1', font=('Segoe UI', 10), anchor='w'
    ).pack(fill=tk.X, padx=20, pady=2)

    # Блок синтаксиса
    syntax_frame = tk.Frame(dlg, bg='#ecf0f1')
    syntax_frame.pack(fill=tk.X, padx=20, pady=(15, 0))

    # Верхняя строка блока: надпись + комбобокс
    row1 = tk.Frame(syntax_frame, bg='#ecf0f1')
    row1.pack(fill=tk.X)
    
    tk.Label(
        row1, text='Проверка синтаксиса:', 
        bg='#ecf0f1', font=('Segoe UI', 10)
    ).pack(side=tk.LEFT)
    
    combo = ttk.Combobox(
        row1, textvariable=syntax_mode_var, 
        values=['full', 'dynamic'], state='readonly', width=10, font=('Consolas', 10)
    )
    combo.pack(side=tk.LEFT, padx=5)

    # Динамическая подсказка
    desc_label = tk.Label(
        syntax_frame, text='', 
        bg='#ecf0f1', fg='#7f8c8d', font=('Segoe UI', 9), anchor='w'
    )
    desc_label.pack(fill=tk.X, padx=(115, 0), pady=(2, 0))

    def _update_desc(*args):
        mode = syntax_mode_var.get()
        if mode == 'full':
            desc_label.config(text='(проверяет весь проект)')
        elif mode == 'dynamic':
            desc_label.config(text='(проверяет только изменённые файлы)')
        else:
            desc_label.config(text='')

    # Привязываем обновление к изменению переменной
    syntax_mode_var.trace_add('write', _update_desc)
    # И вызываем один раз при открытии, чтобы показать текущее значение
    _update_desc()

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
