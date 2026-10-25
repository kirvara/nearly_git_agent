# -*- coding: utf-8 -*-
"""Вкладка «Консоль» для NearlyGitAgent GUI.

Всё, что относится к вкладке Консоль:
- построение UI (build_console_tab);
- поиск (show_find_panel, hide_find_panel, highlight_all,
  find_next, find_prev);
- контекстные меню (show_input_menu, show_output_menu);
- буфер обмена (paste_to_input, copy_from_input, cut_from_input,
  select_all_input, copy_from_output, select_all_output);
- скролл (scroll_to_top, scroll_to_bottom);
- очистка (clear_output);
- выполнение команд (execute_console_command) и фоновый запуск тестов.

Состояние (find_visible, find_query, виджеты) хранится в gui:
- gui.tab_console, gui.console_input, gui.console_output,
- gui.find_frame, gui.find_entry, gui.find_visible, gui.find_query.
"""

import os
import subprocess
import threading

import tkinter as tk
from tkinter import ttk

from ui.layout import attach_layout_indicator
from ui.spinner import start_spinner, stop_spinner


def build_console_tab(gui):
    """Построить вкладку 'Консоль' внутри gui.tab_console."""
    tab = gui.tab_console

    input_frame = tk.Frame(tab, bg='#34495e', height=50)
    input_frame.pack(fill=tk.X)
    input_frame.pack_propagate(False)

    attach_layout_indicator(input_frame, gui)

    tk.Label(
        input_frame,
        text='>',
        font=('Consolas', 12, 'bold'),
        bg='#34495e',
        fg='#2ecc71'
    ).pack(side=tk.LEFT, padx=(0, 5))

    gui.console_input = tk.Entry(
        input_frame,
        font=('Consolas', 11),
        bg='#ecf0f1',
        fg='#2c3e50'
    )
    gui.console_input.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, pady=10)

    gui.console_input.bind('<Return>', lambda e: execute_console_command(gui))
    gui.console_input.bind('<Button-3>', lambda e: show_input_menu(gui, e))
    gui.console_input.bind('<Control-v>', lambda e: paste_to_input(gui))
    gui.console_input.bind('<Control-c>', lambda e: copy_from_input(gui))
    gui.console_input.bind('<Control-x>', lambda e: cut_from_input(gui))
    gui.console_input.bind('<Control-a>', lambda e: select_all_input(gui))

    tk.Button(
        input_frame,
        text='Выполнить',
        command=lambda: execute_console_command(gui),
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#229954',
        activeforeground='white'
    ).pack(side=tk.RIGHT, padx=10)

    output_container = tk.Frame(tab, bg='#2c3e50')
    output_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

    gui.find_frame = tk.Frame(output_container, bg='#34495e', height=40)
    gui.find_frame.pack_propagate(False)

    tk.Label(
        gui.find_frame,
        text='Поиск:',
        font=('Segoe UI', 10),
        bg='#34495e',
        fg='white'
    ).pack(side=tk.LEFT, padx=(10, 5))

    gui.find_entry = tk.Entry(
        gui.find_frame,
        font=('Consolas', 10),
        bg='#ecf0f1',
        fg='#2c3e50',
        width=30
    )
    gui.find_entry.pack(side=tk.LEFT, padx=5, pady=5)
    gui.find_entry.bind('<Return>', lambda e: find_next(gui))

    tk.Button(
        gui.find_frame,
        text='Далее',
        command=lambda: find_next(gui),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 9),
        bd=0,
        padx=10
    ).pack(side=tk.LEFT, padx=3)

    tk.Button(
        gui.find_frame,
        text='Ранее',
        command=lambda: find_prev(gui),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 9),
        bd=0,
        padx=10
    ).pack(side=tk.LEFT, padx=3)

    tk.Button(
        gui.find_frame,
        text='Закрыть',
        command=lambda: hide_find_panel(gui),
        bg='#95a5a6',
        fg='white',
        font=('Segoe UI', 9),
        bd=0,
        padx=10
    ).pack(side=tk.LEFT, padx=3)

    main_frame = tk.Frame(output_container, bg='#2c3e50')
    main_frame.pack(fill=tk.BOTH, expand=True)

    gui.console_output = tk.Text(
        main_frame,
        font=('Consolas', 10),
        wrap=tk.WORD,
        bg='#2c3e50',
        fg='#ecf0f1',
        insertbackground='white',
        padx=8,
        pady=8,
        bd=0,
        highlightthickness=0
    )
    gui.console_output.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    gui.console_output.bind('<Button-3>', lambda e: show_output_menu(gui, e))
    gui.console_output.bind('<Control-c>', lambda e: copy_from_output(gui))
    gui.console_output.bind('<Control-a>', lambda e: select_all_output(gui))

    scroll_frame = tk.Frame(main_frame, bg='#34495e', width=32)
    scroll_frame.pack(side=tk.RIGHT, fill=tk.Y)
    scroll_frame.pack_propagate(False)

    tk.Button(
        scroll_frame,
        text='⬆',
        command=lambda: scroll_to_top(gui),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.TOP, fill=tk.X)

    scrollbar = ttk.Scrollbar(
        scroll_frame,
        orient=tk.VERTICAL,
        command=gui.console_output.yview
    )
    scrollbar.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
    gui.console_output.config(yscrollcommand=scrollbar.set)

    tk.Button(
        scroll_frame,
        text='⬇',
        command=lambda: scroll_to_bottom(gui),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.BOTTOM, fill=tk.X)

    gui.console_output.insert(tk.END, 'NearlyGitAgent GUI v0.2\n')
    gui.console_output.insert(tk.END, '=' * 50 + '\n')
    gui.console_output.insert(tk.END, 'Введите команду (например: помощь)\n')
    gui.console_output.insert(tk.END, 'Ctrl+F — поиск, F3 — далее, Shift+F3 — ранее\n')
    gui.console_output.insert(tk.END, 'Индикатор раскладки слева (ENG — зелёный, РУС — красный)\n')
    gui.console_output.insert(tk.END, 'Горячие клавиши работают в английской раскладке\n\n')
    gui.console_output.config(state=tk.DISABLED)

    gui.console_output.tag_config('find_all', background='#f39c12', foreground='#2c3e50')
    gui.console_output.tag_config('find_current', background='#e74c3c', foreground='white')


# ---------------------------------------------------------------------------
# Скролл
# ---------------------------------------------------------------------------

def scroll_to_top(gui):
    gui.console_output.see('1.0')
    gui.console_output.yview_moveto(0)


def scroll_to_bottom(gui):
    gui.console_output.see(tk.END)
    gui.console_output.yview_moveto(1.0)


# ---------------------------------------------------------------------------
# Поиск
# ---------------------------------------------------------------------------

def show_find_panel(gui):
    if not gui.find_visible:
        gui.find_frame.pack(fill=tk.X, before=gui.console_output.master)
        gui.find_visible = True
    gui.find_entry.focus_set()
    gui.find_entry.select_range(0, tk.END)
    return 'break'


def hide_find_panel(gui):
    if gui.find_visible:
        gui.find_frame.pack_forget()
        gui.find_visible = False
    gui.console_output.tag_remove('find_all', '1.0', tk.END)
    gui.console_output.tag_remove('find_current', '1.0', tk.END)
    return 'break'


def highlight_all(gui, query):
    gui.console_output.tag_remove('find_all', '1.0', tk.END)
    gui.console_output.tag_remove('find_current', '1.0', tk.END)
    if not query:
        return 0
    count = 0
    start = '1.0'
    while True:
        pos = gui.console_output.search(query, start, stopindex=tk.END, nocase=True)
        if not pos:
            break
        end = f'{pos}+{len(query)}c'
        gui.console_output.tag_add('find_all', pos, end)
        start = end
        count += 1
    return count


def find_next(gui):
    query = gui.find_entry.get().strip()
    if not query:
        return 'break'
    gui.find_query = query
    count = highlight_all(gui, query)
    pos = gui.console_output.search(query, tk.INSERT, stopindex=tk.END, nocase=True)
    if not pos:
        pos = gui.console_output.search(query, '1.0', stopindex=tk.END, nocase=True)
    if pos:
        end = f'{pos}+{len(query)}c'
        gui.console_output.tag_remove('find_current', '1.0', tk.END)
        gui.console_output.tag_add('find_current', pos, end)
        gui.console_output.mark_set(tk.INSERT, end)
        gui.console_output.see(pos)
        gui.status_bar.config(text=f'Найдено: {count} вхождений "{query}"')
    else:
        gui.status_bar.config(text=f'Не найдено: "{query}"')
    return 'break'


def find_prev(gui):
    query = gui.find_entry.get().strip()
    if not query:
        return 'break'
    gui.find_query = query
    count = highlight_all(gui, query)
    pos = gui.console_output.search(query, tk.INSERT, stopindex='1.0', backwards=True, nocase=True)
    if not pos:
        pos = gui.console_output.search(query, tk.END, stopindex='1.0', backwards=True, nocase=True)
    if pos:
        end = f'{pos}+{len(query)}c'
        gui.console_output.tag_remove('find_current', '1.0', tk.END)
        gui.console_output.tag_add('find_current', pos, end)
        gui.console_output.mark_set(tk.INSERT, pos)
        gui.console_output.see(pos)
        gui.status_bar.config(text=f'Найдено: {count} вхождений "{query}"')
    else:
        gui.status_bar.config(text=f'Не найдено: "{query}"')
    return 'break'


# ---------------------------------------------------------------------------
# Контекстные меню и буфер обмена
# ---------------------------------------------------------------------------

def show_input_menu(gui, event):
    menu = tk.Menu(gui.root, tearoff=0)
    menu.add_command(label='Вырезать', command=lambda: cut_from_input(gui))
    menu.add_command(label='Копировать', command=lambda: copy_from_input(gui))
    menu.add_command(label='Вставить', command=lambda: paste_to_input(gui))
    menu.add_separator()
    menu.add_command(label='Выделить всё', command=lambda: select_all_input(gui))
    try:
        menu.tk_popup(event.x_root, event.y_root)
    finally:
        menu.grab_release()


def show_output_menu(gui, event):
    menu = tk.Menu(gui.root, tearoff=0)
    menu.add_command(label='Копировать', command=lambda: copy_from_output(gui))
    menu.add_command(label='Выделить всё', command=lambda: select_all_output(gui))
    menu.add_separator()
    menu.add_command(label='Найти в выводе', command=lambda: show_find_panel(gui))
    menu.add_separator()
    menu.add_command(label='В начало', command=lambda: scroll_to_top(gui))
    menu.add_command(label='В конец', command=lambda: scroll_to_bottom(gui))
    menu.add_separator()
    menu.add_command(label='Очистить вывод', command=lambda: clear_output(gui))
    try:
        menu.tk_popup(event.x_root, event.y_root)
    finally:
        menu.grab_release()


def paste_to_input(gui):
    try:
        text = gui.root.clipboard_get()
        gui.console_input.insert(tk.INSERT, text)
    except tk.TclError:
        pass
    return 'break'


def copy_from_input(gui):
    try:
        if gui.console_input.selection_present():
            text = gui.console_input.selection_get()
            gui.root.clipboard_clear()
            gui.root.clipboard_append(text)
    except tk.TclError:
        pass
    return 'break'


def cut_from_input(gui):
    try:
        if gui.console_input.selection_present():
            text = gui.console_input.selection_get()
            gui.root.clipboard_clear()
            gui.root.clipboard_append(text)
            gui.console_input.delete(tk.SEL_FIRST, tk.SEL_LAST)
    except tk.TclError:
        pass
    return 'break'


def select_all_input(gui):
    gui.console_input.select_range(0, tk.END)
    gui.console_input.icursor(tk.END)
    return 'break'


def copy_from_output(gui):
    try:
        if gui.console_output.tag_ranges(tk.SEL):
            text = gui.console_output.get(tk.SEL_FIRST, tk.SEL_LAST)
            gui.root.clipboard_clear()
            gui.root.clipboard_append(text)
    except tk.TclError:
        pass
    return 'break'


def select_all_output(gui):
    gui.console_output.tag_add(tk.SEL, '1.0', tk.END)
    gui.console_output.mark_set(tk.INSERT, '1.0')
    gui.console_output.see(tk.INSERT)
    return 'break'


def clear_output(gui):
    gui.console_output.config(state=tk.NORMAL)
    gui.console_output.delete('1.0', tk.END)
    gui.console_output.config(state=tk.DISABLED)


# ---------------------------------------------------------------------------
# Выполнение команд
# ---------------------------------------------------------------------------

def _console_append(gui, text):
    """Дописать текст в console_output."""
    gui.console_output.config(state=tk.NORMAL)
    gui.console_output.insert(tk.END, text)
    gui.console_output.see(tk.END)
    gui.console_output.config(state=tk.DISABLED)


def _run_tests_in_console(gui, argument):
    """Фоновая команда `тесты` с анимированным индикатором."""
    project_root = getattr(gui, 'project_root', None)
    if project_root is None:
        _console_append(gui, 'ОШИБКА: project_root не задан\n\n')
        return

    # Запускаем анимированное троеточие в статус-баре
    start_spinner(gui.status_bar, 'Тесты: выполняется', color='#f39c12')

    def worker():
        try:
            cmd = ['python', '-m', 'unittest', 'discover', '-s', 'tests', '-t', '.']
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            env['PYTHONUTF8'] = '1'

            out_text = ''
            rc = -1
            
            with gui.agent.busy_context('тесты'):
                proc = subprocess.run(
                    cmd,
                    cwd=str(project_root),
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    timeout=600,
                    env=env,
                )
                out_text = (proc.stdout or '') + (proc.stderr or '')
                rc = proc.returncode

        except Exception as e:
            import traceback
            out_text = f'ОШИБКА В ФОНОВОМ ПОТОКЕ:\n{traceback.format_exc()}\n'
            rc = -1

        def finish():
            _console_append(gui, out_text + '\n')
            if rc == 0:
                _console_append(gui, '=' * 50 + '\nВСЕ ТЕСТЫ ПРОЙДЕНЫ\n\n')
                stop_spinner(gui.status_bar, text='Тесты: OK', color='#2ecc71')
            else:
                _console_append(gui, f'=' * 50 + f'\nТЕСТЫ ПРОВАЛЕНЫ (код {rc})\n\n')
                stop_spinner(gui.status_bar, text='Тесты: FAILED', color='#e74c3c')

        gui.root.after(0, finish)

    threading.Thread(target=worker, daemon=True).start()


def execute_console_command(gui):
    """Выполнить команду в консоли (из gui.console_input)."""
    command = gui.console_input.get().strip()
    if not command:
        return

    gui.console_input.delete(0, tk.END)

    if command.lower() == 'очистить':
        clear_output(gui)
        return

    # Фоновые команды (не через agent.execute)
    parts = command.split(maxsplit=1)
    cmd_name = parts[0].lower()
    cmd_arg = parts[1] if len(parts) > 1 else ''

    if cmd_name == 'тесты':
        gui.console_output.config(state=tk.NORMAL)
        gui.console_output.insert(tk.END, f'> {command}\n')
        gui.console_output.config(state=tk.DISABLED)
        _run_tests_in_console(gui, cmd_arg)
        return

    is_show = (cmd_name == 'покажи')
    clear_before_show = bool(
        gui.settings_data.get('console_clear_before_show', True)
    )

    if is_show and clear_before_show:
        clear_output(gui)

    gui.console_output.config(state=tk.NORMAL)
    if not is_show or not clear_before_show:
        gui.console_output.insert(tk.END, f'> {command}\n')

    try:
        result = gui.agent.execute(command)
        gui.console_output.insert(tk.END, f'{result}\n\n')
    except Exception as e:
        gui.console_output.insert(tk.END, f'ОШИБКА: {e}\n\n')

    if is_show:
        gui.console_output.mark_set(tk.INSERT, '1.0')
        gui.console_output.see('1.0')
        gui.console_output.yview_moveto(0)
    else:
        gui.console_output.see(tk.END)

    gui.console_output.config(state=tk.DISABLED)

    if not gui.agent.running:
        gui.on_closing()