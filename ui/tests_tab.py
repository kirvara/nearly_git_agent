# -*- coding: utf-8 -*-
"""Вкладка «Тесты» для NearlyGitAgent GUI.

Долгие операции помечаются agent.busy_context('тесты') —
таймер архивации не дёргает, пока идут тесты.

Список модулей для выпадающего списка строится динамически:
сканируется папка tests/ активного проекта, берутся файлы
test_*.py, в которых есть unittest.TestCase. Сверху — пункт «все».

Активный проект берётся из gui.agent.cwd (единый источник правды),
чтобы вкладка гоняла тесты ТЕКУЩЕГО проекта, а не NGA.
"""

import os
import subprocess
import threading

import tkinter as tk
from tkinter import ttk

from ui.spinner import start_spinner, stop_spinner


def _active_project_root(gui) -> str:
    """Корень текущего проекта для запуска тестов.

    Приоритет: gui.agent.cwd (строка) -> gui.project_root -> cwd NGA
    (через __file__) — как fallback на самый крайний случай.
    """
    agent = getattr(gui, 'agent', None)
    agent_cwd = getattr(agent, 'cwd', None) if agent else None
    if agent_cwd:
        return agent_cwd
    project_root = getattr(gui, 'project_root', None)
    if project_root:
        return str(project_root)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _discover_test_modules(project_root: str):
    """Найти модули тестов в папке tests/ проекта.

    Возвращает отсортированный список имён без расширения .py.
    Файлы без 'TestCase' внутри пропускаются.
    При любой ошибке — пустой список.
    """
    tests_dir = os.path.join(project_root, 'tests')

    if not os.path.isdir(tests_dir):
        return []

    modules = []
    try:
        for name in os.listdir(tests_dir):
            if not name.startswith('test_') or not name.endswith('.py'):
                continue
            path = os.path.join(tests_dir, name)
            if not os.path.isfile(path):
                continue
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    text = f.read()
            except OSError:
                continue
            if 'TestCase' not in text:
                continue
            modules.append(name[:-3])  # без .py
    except OSError:
        return []

    return sorted(modules)


def build_tests_tab(gui):
    """Построить вкладку «Тесты» внутри gui.tab_tests."""
    tab = gui.tab_tests

    # ==================== Панель управления ====================
    ctrl_frame = tk.Frame(tab, bg='#34495e', height=50)
    ctrl_frame.pack(fill=tk.X)
    ctrl_frame.pack_propagate(False)

    run_btn = tk.Button(
        ctrl_frame,
        text='▶ Запустить',
        command=lambda: _run_tests_async(gui),
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#229954',
        activeforeground='white',
        cursor='hand2'
    )
    run_btn.pack(side=tk.LEFT, padx=10)

    tk.Button(
        ctrl_frame,
        text='Очистить',
        command=lambda: _clear_tests_output(gui),
        bg='#95a5a6',
        fg='white',
        font=('Segoe UI', 10),
        padx=15,
        bd=0,
        activebackground='#7f8c8d',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.LEFT, padx=(0, 15))

    tk.Label(
        ctrl_frame,
        text='Модуль:',
        font=('Segoe UI', 10),
        bg='#34495e',
        fg='white'
    ).pack(side=tk.LEFT, padx=(10, 5))

    modules = ['все'] + _discover_test_modules(_active_project_root(gui))

    module_var = tk.StringVar(value='все')
    combo = ttk.Combobox(
        ctrl_frame,
        textvariable=module_var,
        state='readonly',
        width=22,
        font=('Consolas', 10),
        values=modules
    )
    combo.pack(side=tk.LEFT)

    status = tk.Label(
        ctrl_frame,
        text='Готов',
        font=('Segoe UI', 10, 'bold'),
        bg='#34495e',
        fg='#ecf0f1',
        anchor='w',
        width=18
    )
    status.pack(side=tk.RIGHT, padx=15)

    # ==================== Область вывода ====================
    output_container = tk.Frame(tab, bg='#2c3e50')
    output_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

    main_frame = tk.Frame(output_container, bg='#2c3e50')
    main_frame.pack(fill=tk.BOTH, expand=True)

    output = tk.Text(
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
    output.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    scroll_frame = tk.Frame(main_frame, bg='#34495e', width=32)
    scroll_frame.pack(side=tk.RIGHT, fill=tk.Y)
    scroll_frame.pack_propagate(False)

    tk.Button(
        scroll_frame,
        text='⬆',
        command=lambda: output.yview_moveto(0),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.TOP, fill=tk.X)

    sb = ttk.Scrollbar(scroll_frame, orient=tk.VERTICAL, command=output.yview)
    sb.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
    output.config(yscrollcommand=sb.set)

    tk.Button(
        scroll_frame,
        text='⬇',
        command=lambda: output.yview_moveto(1.0),
        bg='#34495e',
        fg='white',
        font=('Segoe UI', 14, 'bold'),
        bd=0,
        relief=tk.FLAT,
        activebackground='#2c3e50',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.BOTTOM, fill=tk.X)

    output.tag_config('ok', foreground='#2ecc71')
    output.tag_config('fail', foreground='#e74c3c')
    output.tag_config('info', foreground='#3498db')
    output.tag_config('dim', foreground='#95a5a6')

    output.insert(tk.END, 'Вкладка «Тесты»\n', 'info')
    output.insert(tk.END, '=' * 50 + '\n', 'dim')
    output.insert(tk.END, 'Выберите модуль и нажмите «Запустить».\n', 'dim')
    output.insert(tk.END, '«все» — запуск всех тестов через run_tests.py.\n', 'dim')
    output.insert(tk.END, 'Остальные — отдельные модули через unittest.\n\n', 'dim')
    output.config(state=tk.DISABLED)

    gui.tests_output = output
    gui.tests_status = status
    gui.tests_run_btn = run_btn
    gui.tests_module_var = module_var
    gui.tests_module_combo = combo

    from ui.text_helpers import attach_context_menu, attach_copy_select_bindings
    attach_context_menu(
        output,
        gui.root,
        clear_callback=lambda: _clear_tests_output(gui)
    )
    attach_copy_select_bindings(output, gui.root)


def refresh_tests_modules(gui):
    """Перечитать список модулей тестов из текущего проекта.

    Вызывать при смене активного проекта (вкладка «Проекты»),
    чтобы выпадающий список отражал tests/ нового проекта.
    """
    combo = getattr(gui, 'tests_module_combo', None)
    if combo is None:
        return
    root = _active_project_root(gui)
    modules = ['все'] + _discover_test_modules(root)
    combo['values'] = modules
    # Если выбранный модуль исчез — откатиться на «все».
    var = getattr(gui, 'tests_module_var', None)
    if var is not None and var.get() not in modules:
        var.set('все')


def _clear_tests_output(gui):
    """Очистить вывод тестов."""
    out = gui.tests_output
    out.config(state=tk.NORMAL)
    out.delete('1.0', tk.END)
    out.config(state=tk.DISABLED)


def _run_tests_async(gui):
    """Запустить тесты в отдельном потоке."""
    module = gui.tests_module_var.get()
    gui.tests_run_btn.config(state=tk.DISABLED, text='⏳ Идёт...')
    start_spinner(gui.tests_status, 'Выполняется', color='#f39c12')

    _clear_tests_output(gui)
    out = gui.tests_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, f'Запуск: {module}\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    t = threading.Thread(target=_run_tests_worker, args=(gui, module), daemon=True)
    t.start()


def _run_tests_worker(gui, module):
    """Рабочий поток: запуск тестов через subprocess.

    Помечается agent.busy_context('тесты') — таймер архивации
    не дёргает, пока идут тесты.

    project_root — активный проект (gui.agent.cwd), а не NGA.
    """
    with gui.agent.busy_context('тесты'):
        project_root = _active_project_root(gui)

        if module == 'все':
            cmd = ['python', os.path.join('tests', 'run_tests.py')]
        else:
            cmd = ['python', '-m', 'unittest', f'tests.{module}', '-v']

        env = os.environ.copy()
        env['PYTHONIOENCODING'] = 'utf-8'
        env['PYTHONUTF8'] = '1'

        try:
            proc = subprocess.run(
                cmd,
                cwd=project_root,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=300,
                env=env
            )
            output = (proc.stdout or '') + (proc.stderr or '')
            returncode = proc.returncode
        except subprocess.TimeoutExpired:
            output = 'ТАЙМАУТ: тесты выполняются дольше 5 минут.\n'
            returncode = -1
        except Exception as e:
            output = f'ОШИБКА запуска: {e}\n'
            returncode = -1

    gui.root.after(0, _show_test_result, gui, output, returncode)


def _show_test_result(gui, output, returncode):
    """Показать результат тестов в главном потоке."""
    out = gui.tests_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, output)
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')

    if returncode == 0:
        out.insert(tk.END, 'ВСЕ ТЕСТЫ ПРОЙДЕНЫ\n', 'ok')
        stop_spinner(gui.tests_status, text='OK', color='#2ecc71')
    else:
        out.insert(tk.END, f'ТЕСТЫ ПРОВАЛЕНЫ (код {returncode})\n', 'fail')
        stop_spinner(gui.tests_status, text='FAILED', color='#e74c3c')

    out.see(tk.END)
    out.config(state=tk.DISABLED)
    gui.tests_run_btn.config(state=tk.NORMAL, text='▶ Запустить')