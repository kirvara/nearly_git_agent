# -*- coding: utf-8 -*-
"""Вкладка «Git» для NearlyGitAgent GUI.

Использование из ui/gui.py:

    from ui.git_tab import build_git_tab
    ...
    self.tab_git = tk.Frame(self.notebook, bg='#ecf0f1')
    self.notebook.add(self.tab_git, text='Git')
    build_git_tab(self)

Логика git — в core/git_ops.py. Кнопки вкладки вызывают те же
функции, что и консольные команды агента (через agent.execute).

Кнопка «Архив» — отдельная группа. Вызывает core.archive_flow.
run_archive_flow в отдельном потоке: создаёт delta-архив,
копирует в облако (если включено), пишет в журнал при неудаче.

Долгие операции помечаются agent.busy_context(...) — таймер
архивации не дёргает, пока идёт другая работа.

Чекбокс «Прогонять тесты перед коммитом»: если включён,
«Создать» сначала запускает tests/run_tests.py в фоне.
Упали — коммит отменяется, вкладка Git переключается,
вывод тестов показывается в области вывода.

Поле «Область» — Combobox со списком областей из
core.commit_areas.get_areas(settings). state='normal' —
можно выбирать из списка или вводить своё.
"""

import os
import subprocess
import tkinter as tk
from tkinter import ttk

from core.commit_areas import get_areas
from ui.spinner import start_spinner, stop_spinner
from ui.text_helpers import attach_context_menu, attach_copy_select_bindings
from ui.layout import attach_layout_indicator


def build_git_tab(gui):
    """Построить вкладку «Git» внутри gui.tab_git."""
    tab = gui.tab_git

    # ==================== Панель управления ====================
    ctrl_frame = tk.Frame(tab, bg='#34495e', height=50)
    ctrl_frame.pack(fill=tk.X)
    ctrl_frame.pack_propagate(False)

    tk.Button(
        ctrl_frame,
        text='Статус',
        command=lambda: _run_git_op(gui, 'git-статус'),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#2980b9',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.LEFT, padx=(10, 5))

    tk.Button(
        ctrl_frame,
        text='Лог',
        command=lambda: _run_git_op(gui, 'git-лог', _log_n(gui)),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#2980b9',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.LEFT, padx=5)

    tk.Button(
        ctrl_frame,
        text='Диф',
        command=lambda: _run_git_op(gui, 'git-диф'),
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#2980b9',
        activeforeground='white',
        cursor='hand2'
    ).pack(side=tk.LEFT, padx=5)

    tk.Label(
        ctrl_frame,
        text='Лог:',
        font=('Segoe UI', 10),
        bg='#34495e',
        fg='white'
    ).pack(side=tk.LEFT, padx=(15, 5))

    log_n_var = tk.StringVar(value='10')
    log_n_combo = ttk.Combobox(
        ctrl_frame,
        textvariable=log_n_var,
        values=('5', '10', '20', '50', '100'),
        state='readonly',
        width=5,
        font=('Consolas', 10),
    )
    log_n_combo.pack(side=tk.LEFT)

    archive_btn = tk.Button(
        ctrl_frame,
        text='Архив',
        command=lambda: _do_archive(gui),
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#229954',
        activeforeground='white',
        cursor='hand2'
    )
    archive_btn.pack(side=tk.LEFT, padx=(15, 5))

    status = tk.Label(
        ctrl_frame,
        text='Готов',
        font=('Segoe UI', 10, 'bold'),
        bg='#34495e',
        fg='#ecf0f1',
        anchor='e'
    )
    status.pack(side=tk.RIGHT, padx=15)

    # ==================== Панель коммита ====================
    commit_outer = tk.Frame(tab, bg='#34495e')
    commit_outer.pack(fill=tk.X, padx=0, pady=(1, 0))

    row1 = tk.Frame(commit_outer, bg='#34495e')
    row1.pack(fill=tk.X, padx=10, pady=(8, 2))

    tk.Label(
        row1, text='Тип:',
        font=('Segoe UI', 10), bg='#34495e', fg='white'
    ).pack(side=tk.LEFT)

    commit_type_var = tk.StringVar(value='feat')
    commit_type_combo = ttk.Combobox(
        row1,
        textvariable=commit_type_var,
        state='readonly',
        width=8,
        font=('Consolas', 10),
        values=(
            'feat', 'fix', 'docs', 'chore', 'refactor', 'test',
            'style', 'perf', 'build', 'ci', 'revert'
        )
    )
    commit_type_combo.pack(side=tk.LEFT, padx=(5, 15))

    tk.Label(
        row1, text='Область:',
        font=('Segoe UI', 10), bg='#34495e', fg='white'
    ).pack(side=tk.LEFT)

    commit_scope_var = tk.StringVar(value='')
    commit_scope_combo = ttk.Combobox(
        row1,
        textvariable=commit_scope_var,
        state='normal',
        width=12,
        font=('Consolas', 10),
        values=tuple(get_areas(gui.settings_data)),
    )
    commit_scope_combo.pack(side=tk.LEFT, padx=(5, 15))

    tk.Label(
        row1, text='Заголовок:',
        font=('Segoe UI', 10), bg='#34495e', fg='white'
    ).pack(side=tk.LEFT)

    commit_subject_var = tk.StringVar(value='')
    commit_subject_entry = tk.Entry(
        row1,
        textvariable=commit_subject_var,
        font=('Consolas', 10),
        bg='#ecf0f1', fg='#2c3e50'
    )
    commit_subject_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 5))

    commit_subject_counter = tk.Label(
        row1,
        text='0/50',
        font=('Consolas', 9),
        bg='#34495e',
        fg='#95a5a6',
        width=8,
        anchor='w'
    )
    commit_subject_counter.pack(side=tk.LEFT)

    row2 = tk.Frame(commit_outer, bg='#34495e')
    row2.pack(fill=tk.X, padx=10, pady=(2, 8))

    attach_layout_indicator(row2, gui, bg='#34495e')

    tk.Label(
        row2, text='Тело:',
        font=('Segoe UI', 10), bg='#34495e', fg='white'
    ).pack(side=tk.LEFT, anchor='n')

    commit_body_text = tk.Text(
        row2,
        font=('Consolas', 10),
        bg='#ecf0f1', fg='#2c3e50',
        height=3,
        wrap=tk.NONE,
        bd=0,
        highlightthickness=0,
        padx=4,
        pady=4
    )
    commit_body_text.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 5))

    commit_body_counter = tk.Label(
        row2,
        text='строка: 0/72',
        font=('Consolas', 9),
        bg='#34495e',
        fg='#95a5a6',
        width=14,
        anchor='w'
    )
    commit_body_counter.pack(side=tk.LEFT)

    generate_btn = tk.Button(
        row2,
        text='✨ Сгенерировать',
        command=lambda: _generate_commit(gui),
        bg='#9b59b6',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#8e44ad',
        activeforeground='white',
        cursor='hand2'
    )
    generate_btn.pack(side=tk.RIGHT, padx=(10, 5), anchor='s')

    commit_btn = tk.Button(
        row2,
        text='Создать',
        command=lambda: _do_commit(gui),
        bg='#27ae60',
        fg='white',
        font=('Segoe UI', 10, 'bold'),
        padx=15,
        bd=0,
        activebackground='#229954',
        activeforeground='white',
        cursor='hand2'
    )
    commit_btn.pack(side=tk.RIGHT, padx=(10, 0), anchor='s')

    # --- Чекбокс «Прогонять тесты перед коммитом» ---
    row3 = tk.Frame(commit_outer, bg='#34495e')
    row3.pack(fill=tk.X, padx=10, pady=(0, 8))

    tests_before_commit_var = tk.BooleanVar(
        value=bool(gui.settings_data.get('tests_before_commit', False))
    )
    tk.Checkbutton(
        row3,
        text='Прогонять тесты перед коммитом',
        variable=tests_before_commit_var,
        bg='#34495e',
        fg='white',
        selectcolor='#34495e',
        activebackground='#34495e',
        activeforeground='white',
        font=('Segoe UI', 10),
        anchor='w',
        cursor='hand2',
        command=lambda: _on_tests_before_commit_change(gui, tests_before_commit_var)
    ).pack(side=tk.LEFT)

    gui.tests_before_commit_var = tests_before_commit_var

    def _update_subject_counter(*args):
        n = len(commit_subject_var.get())
        commit_subject_counter.config(text=f'{n}/50')
        if n > 50:
            commit_subject_counter.config(fg='#e74c3c')
        else:
            commit_subject_counter.config(fg='#95a5a6')

    commit_subject_var.trace_add('write', _update_subject_counter)

    def _update_body_counter(event=None):
        try:
            idx = commit_body_text.index(tk.INSERT)
            line = idx.split('.')[0]
            line_text = commit_body_text.get(f'{line}.0', f'{line}.end')
            n = len(line_text)
        except Exception:
            n = 0
        commit_body_counter.config(text=f'строка: {n}/72')
        if n > 72:
            commit_body_counter.config(fg='#e74c3c')
        else:
            commit_body_counter.config(fg='#95a5a6')

    commit_body_text.bind('<KeyRelease>', _update_body_counter)
    commit_body_text.bind('<ButtonRelease-1>', _update_body_counter)

    # ==================== Область вывода ====================
    output_container = tk.Frame(tab, bg='#2c3e50')
    output_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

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

    output.insert(tk.END, 'Вкладка «Git»\n', 'info')
    output.insert(tk.END, '=' * 50 + '\n', 'dim')
    output.insert(tk.END, 'Кнопки: Статус / Лог / Диф. Отдельно — Архив.\n', 'dim')
    output.insert(tk.END, 'Панель коммита: Тип / Область / Заголовок / Тело.\n', 'dim')
    output.insert(tk.END, '«✨ Сгенерировать» — заполняет поля через Ollama.\n', 'dim')
    output.insert(tk.END, '«Создать» — коммитит изменения (с подтверждением или без — см. Настройки).\n', 'dim')
    output.insert(tk.END, '«Прогонять тесты перед коммитом» — блокирует коммит, если тесты упали.\n', 'dim')
    output.insert(tk.END, '«Архив» — создать delta-архив изменённых файлов, копировать в облако (см. Настройки).\n\n', 'dim')
    output.config(state=tk.DISABLED)

    gui.git_output = output
    gui.git_status = status
    gui.git_log_n_var = log_n_var
    gui.git_commit_type_var = commit_type_var
    gui.git_commit_scope_var = commit_scope_var
    gui.git_commit_subject_var = commit_subject_var
    gui.git_commit_body_text = commit_body_text
    gui.git_commit_subject_counter = commit_subject_counter
    gui.git_commit_body_counter = commit_body_counter
    gui.git_commit_btn = commit_btn
    gui.git_generate_btn = generate_btn
    gui.git_archive_btn = archive_btn
    gui.git_tests_before_commit_var = tests_before_commit_var

    attach_context_menu(
        output,
        gui.root,
        clear_callback=lambda: _clear_git_output(gui)
    )
    attach_copy_select_bindings(output, gui.root)


def _on_tests_before_commit_change(gui, var):
    """Сохранить настройку «Прогонять тесты перед коммитом»."""
    from core import settings as app_settings
    gui.settings_data['tests_before_commit'] = bool(var.get())
    app_settings.save_settings(gui.settings_data)


def _log_n(gui):
    """Получить N для команды git-лог."""
    try:
        return int(gui.git_log_n_var.get())
    except (ValueError, AttributeError):
        return 10


def _clear_git_output(gui):
    """Очистить вывод git-операций."""
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.delete('1.0', tk.END)
    out.config(state=tk.DISABLED)


def _run_git_op(gui, command, argument=''):
    """Запустить git-команду в фоне."""
    import threading

    gui.git_commit_btn.config(state=tk.DISABLED)
    start_spinner(gui.git_status, 'Выполняется', color='#f39c12')

    _clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, f'> {command} {argument}\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        with gui.agent.busy_context('git'):
            try:
                result = gui.agent.execute(f'{command} {argument}'.strip())
            except Exception as e:
                result = f'ОШИБКА: {e}'
        gui.root.after(0, _show_git_result, gui, result)

    threading.Thread(target=worker, daemon=True).start()


def _show_git_result(gui, result):
    """Показать результат git-операции."""
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, str(result) + '\n')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)

    stop_spinner(gui.git_status, text='Готов', color='#2ecc71')
    gui.git_commit_btn.config(state=tk.NORMAL)


def _do_archive(gui):
    """Создать delta-архив в фоне."""
    import threading
    from core.archive_flow import run_archive_flow, ArchiveReason
    from core.files import get_changed_files

    project_root = gui.agent.cwd or ''
    settings_snapshot = dict(gui.settings_data)

    gui.git_archive_btn.config(state=tk.DISABLED, text='⏳ Архив...')
    start_spinner(gui.git_status, 'Архивация', color='#27ae60')

    _clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Архивация изменённых файлов...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        with gui.agent.busy_context('архив'):
            try:
                files = get_changed_files(project_root)
                result = run_archive_flow(
                    project_root,
                    settings_snapshot,
                    ArchiveReason.MANUAL,
                    files=files,
                )
            except Exception as e:
                result = None
                error = str(e)
            else:
                error = None
        gui.root.after(0, _on_archive_result, gui, result, error)

    threading.Thread(target=worker, daemon=True).start()


def _on_archive_result(gui, result, error):
    """Показать результат архивации."""
    out = gui.git_output
    out.config(state=tk.NORMAL)

    if error is not None:
        out.insert(tk.END, f'ОШИБКА архивации: {error}\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    elif result is None:
        out.insert(tk.END, 'Архивация не выполнена.\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    elif result.stage == 'empty':
        out.insert(tk.END, 'Изменений нет — архивировать нечего.\n', 'dim')
        stop_spinner(gui.git_status, text='Готов', color='#2ecc71')
    elif result.stage == 'pc':
        out.insert(tk.END, 'Ошибка создания архива:\n', 'fail')
        out.insert(tk.END, str(result.pc_message or '') + '\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    elif result.stage == 'cloud':
        out.insert(tk.END, 'Архив создан на диске.\n', 'ok')
        out.insert(tk.END, 'Облако недоступно:\n', 'fail')
        out.insert(tk.END, str(result.cloud_message or '') + '\n', 'fail')
        stop_spinner(gui.git_status, text='Частично', color='#f39c12')
    elif result.stage == 'done':
        out.insert(tk.END, 'Архив создан и скопирован в облако.\n', 'ok')
        stop_spinner(gui.git_status, text='OK', color='#2ecc71')
    else:
        out.insert(tk.END, f'Неизвестный результат: {result.stage}\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')

    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)
    gui.git_archive_btn.config(state=tk.NORMAL, text='Архив')


def _generate_commit(gui):
    """Сгенерировать сообщение коммита через Ollama в фоне."""
    import threading

    gui.git_generate_btn.config(state=tk.DISABLED, text='⏳ Генерация...')
    gui.git_commit_btn.config(state=tk.DISABLED)
    start_spinner(gui.git_status, 'Генерация', color='#9b59b6')

    _clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Генерация сообщения через Ollama...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        with gui.agent.busy_context('ollama'):
            from core import git_ops
            from core import commit_helper
            try:
                status = git_ops.run_command(
                    ['git', 'status', '--porcelain'],
                    cwd=gui.agent.cwd,
                )
                diff = git_ops.run_command(
                    ['git', 'diff', 'HEAD'],
                    cwd=gui.agent.cwd,
                )
                output = git_ops.run_command(
                    ['git', 'diff', '--cached'],
                    cwd=gui.agent.cwd,
                )
                files_text = (status.get('stdout') or '')
                diff_text = ((diff.get('stdout') or '') +
                             (output.get('stdout') or ''))
                proposal = commit_helper.generate_proposal(
                    files_text, diff_text, gui.agent
                )
                error = None
            except Exception as e:
                proposal = None
                error = str(e)
        gui.root.after(0, _apply_generated_commit, gui, proposal, error)

    threading.Thread(target=worker, daemon=True).start()


def _apply_generated_commit(gui, parsed, error):
    """Применить сгенерированное сообщение к форме."""
    out = gui.git_output
    out.config(state=tk.NORMAL)

    if error is not None or parsed is None:
        out.insert(tk.END, f'Ошибка генерации: {error}\n', 'fail')
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    else:
        if parsed.get('type'):
            gui.git_commit_type_var.set(parsed['type'])
        if parsed.get('scope'):
            gui.git_commit_scope_var.set(parsed['scope'])
        if parsed.get('subject'):
            gui.git_commit_subject_var.set(parsed['subject'])
        if parsed.get('body'):
            gui.git_commit_body_text.delete('1.0', tk.END)
            gui.git_commit_body_text.insert('1.0', parsed['body'])
        out.insert(tk.END, 'Сообщение заполнено.\n', 'ok')
        stop_spinner(gui.git_status, text='Готов', color='#2ecc71')

    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)
    gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')
    gui.git_commit_btn.config(state=tk.NORMAL)


def _build_cc_message(gui):
    """Собрать CC-сообщение из формы. None, если заголовок пуст."""
    ctype = gui.git_commit_type_var.get().strip()
    scope = gui.git_commit_scope_var.get().strip()
    subject = gui.git_commit_subject_var.get().strip()
    body = gui.git_commit_body_text.get('1.0', tk.END).strip()

    if not subject:
        return None

    header = ctype
    if scope:
        header += f'({scope})'
    header += f': {subject}'

    if body:
        return f'{header}\n\n{body}'
    return header


def _do_commit(gui):
    """Создать коммит.

    Если в настройках включено «Прогонять тесты перед коммитом» —
    сначала запускает тесты в фоне. Если упали — коммит отменяется,
    вкладка Git переключается, вывод тестов показывается.

    Если включено «Подтверждавать перед коммитом» — показывает
    диалог с чек-боксами выбора файлов.
    Иначе — коммитит все изменения (git add -A).

    Помечается agent.busy_context('коммит') — таймер не дёргает.
    """
    from tkinter import messagebox

    cc_message = _build_cc_message(gui)
    if cc_message is None:
        messagebox.showwarning('Предупреждение', 'Введите заголовок коммита')
        return

    if gui.settings_data.get('tests_before_commit', False):
        _run_tests_for_commit(gui, cc_message)
        return

    _continue_commit(gui, cc_message)


def _run_tests_for_commit(gui, cc_message):
    """Прогнать тесты перед коммитом (в фоне)."""
    import threading

    gui.git_commit_btn.config(state=tk.DISABLED, text='⏳ Тесты...')
    gui.git_generate_btn.config(state=tk.DISABLED)
    start_spinner(gui.git_status, 'Тесты', color='#f39c12')

    _clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Прогон тестов перед коммитом...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        with gui.agent.busy_context('тесты'):
            project_root = gui.agent.cwd or ''
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            env['PYTHONUTF8'] = '1'
            try:
                proc = subprocess.run(
                    ['python', os.path.join('tests', 'run_tests.py')],
                    cwd=project_root,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    timeout=600,
                    env=env,
                )
                output = (proc.stdout or '') + (proc.stderr or '')
                returncode = proc.returncode
            except subprocess.TimeoutExpired:
                output = 'ТАЙМАУТ: тесты выполняются дольше 10 минут.\n'
                returncode = -1
            except Exception as e:
                output = f'ОШИБКА запуска тестов: {e}\n'
                returncode = -1

        gui.root.after(0, _on_tests_for_commit_done, gui, cc_message, output, returncode)

    threading.Thread(target=worker, daemon=True).start()


def _on_tests_for_commit_done(gui, cc_message, output, returncode):
    """Обработка результата тестов перед коммитом."""
    # Переключаемся на вкладку Git (на случай, если пользователь ушёл).
    try:
        gui.notebook.select(gui.tab_git)
    except Exception:
        pass

    if returncode != 0:
        # Тесты упали — показываем вывод, отменяем коммит.
        out = gui.git_output
        out.config(state=tk.NORMAL)
        out.insert(tk.END, output)
        out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
        out.insert(tk.END, 'ТЕСТЫ УПАЛИ. Коммит отменён.\n', 'fail')
        out.insert(tk.END, 'Разберитесь с тестами и попробуйте снова.\n', 'fail')
        out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
        out.see(tk.END)
        out.config(state=tk.DISABLED)
        stop_spinner(gui.git_status, text='Тесты упали', color='#e74c3c')
        gui.git_commit_btn.config(state=tk.NORMAL, text='Создать')
        gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')
        gui.status_bar.config(text='Тесты упали. Коммит отменён.')
        return

    # Тесты прошли — показываем краткий итог и продолжаем коммит.
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Тесты прошли успешно.\n', 'ok')
    out.insert(tk.END, output)
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    stop_spinner(gui.git_status, text='Тесты OK', color='#2ecc71')
    gui.git_commit_btn.config(text='Создать')
    gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')

    # Продолжаем коммит (в главном потоке — root.after уже вернул нас сюда).
    _continue_commit(gui, cc_message)


def _continue_commit(gui, cc_message):
    """Продолжить коммит после возможного прогона тестов.

    Здесь — диалог выбора файлов (если включено) и запуск коммита.
    cc_message — уже собранное сообщение.
    """
    import threading
    from tkinter import messagebox

    files = None
    if gui.settings_data.get('confirm_before_commit', False):
        files = _ask_files_for_commit(gui)
        if files is None:
            gui.status_bar.config(text='Коммит отменён')
            gui.git_commit_btn.config(state=tk.NORMAL, text='Создать')
            gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')
            return
        if not files:
            messagebox.showwarning(
                'Предупреждение',
                'Не выбрано ни одного файла для коммита'
            )
            gui.git_commit_btn.config(state=tk.NORMAL, text='Создать')
            gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')
            return

    gui.git_commit_btn.config(state=tk.DISABLED, text='⏳ Коммит...')
    gui.git_generate_btn.config(state=tk.DISABLED)
    start_spinner(gui.git_status, 'Коммит', color='#27ae60')

    _clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Создание коммита...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.insert(tk.END, cc_message + '\n', 'dim')
    if files is not None:
        out.insert(tk.END, 'Файлы: ' + ', '.join(files) + '\n', 'dim')
    else:
        out.insert(tk.END, 'Файлы: все изменения (git add -A)\n', 'dim')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    lines = cc_message.split('\n', 1)
    header = lines[0]
    body = lines[1].strip() if len(lines) > 1 else ''

    def worker():
        with gui.agent.busy_context('коммит'):
            from core import git_ops
            try:
                result = git_ops.git_commit(
                    header,
                    body=body,
                    files=files,
                    cwd=gui.agent.cwd,
                )
            except Exception as e:
                result = {
                    'success': False,
                    'stdout': '',
                    'stderr': f'ОШИБКА: {e}',
                    'returncode': -1,
                }
        gui.root.after(0, _on_commit_result, gui, result)

    threading.Thread(target=worker, daemon=True).start()


def _on_commit_result(gui, result):
    """Обработка результата коммита (result — dict от git_ops.git_commit)."""
    out = gui.git_output
    out.config(state=tk.NORMAL)

    if result.get('success'):
        stdout = (result.get('stdout') or '').strip()
        if stdout:
            out.insert(tk.END, stdout + '\n', 'ok')
        out.insert(tk.END, 'Коммит создан.\n', 'ok')
    else:
        stderr = (result.get('stderr') or '').strip()
        out.insert(tk.END, stderr or 'Ошибка коммита', 'fail')

    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)

    if result.get('success'):
        stop_spinner(gui.git_status, text='Готов', color='#2ecc71')
        gui.git_commit_subject_var.set('')
        gui.git_commit_scope_var.set('')
        gui.git_commit_body_text.delete('1.0', tk.END)
        gui.git_commit_type_var.set('feat')
    else:
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')

    gui.git_commit_btn.config(state=tk.NORMAL, text='Создать')
    gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')


def _ask_files_for_commit(gui):
    """Диалог выбора файлов для коммита.

    Показывает список изменённых файлов с чек-боксами (справа от имени).
    По умолчанию все отмечены.

    Возвращает:
    - список выбранных файлов (list[str]) — если пользователь нажал «Коммит»
    - None — если отменил
    - [] — если ничего не выбрано
    """
    from core import git_ops
    from tkinter import messagebox

    status_result = git_ops.run_command(['git', 'status', '--porcelain'], cwd=gui.agent.cwd)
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