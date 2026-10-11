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
"""

import tkinter as tk
from tkinter import ttk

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

    # Combobox N для лога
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
        state='readonly',
        width=4,
        font=('Consolas', 10),
        values=('5', '10', '20', '50')
    )
    log_n_combo.pack(side=tk.LEFT)

    # ==================== Разделитель и группа «Архив» ====================
    # Тонкая вертикальная полоса визуально отделяет группу архивации
    # от группы git-просмотра.
    sep = tk.Frame(ctrl_frame, bg='#95a5a6', width=2, height=30)
    sep.pack(side=tk.LEFT, padx=(20, 5))
    sep.pack_propagate(False)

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
    archive_btn.pack(side=tk.LEFT, padx=5)

    # Статус со спиннером (справа)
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

    # ==================== Панель коммита ====================
    commit_outer = tk.Frame(tab, bg='#34495e')
    commit_outer.pack(fill=tk.X, padx=0, pady=(1, 0))

    # --- Строка 1: Тип, Область, Заголовок, счётчик ---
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
    commit_scope_entry = tk.Entry(
        row1,
        textvariable=commit_scope_var,
        font=('Consolas', 10),
        bg='#ecf0f1', fg='#2c3e50',
        width=12
    )
    commit_scope_entry.pack(side=tk.LEFT, padx=(5, 15))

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

    # --- Строка 2: Индикатор раскладки, Тело, счётчик строки ---
    row2 = tk.Frame(commit_outer, bg='#34495e')
    row2.pack(fill=tk.X, padx=10, pady=(2, 8))

    # Индикатор раскладки (● ENG/РУС)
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

    # Кнопка «✨ Сгенерировать» — заполняет поля через Ollama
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

    # --- Счётчики: привязки ---
    def _update_subject_counter(*args):
        n = len(commit_subject_var.get())
        commit_subject_counter.config(text=f'{n}/50')
        if n > 72:
            commit_subject_counter.config(fg='#e74c3c')
        elif n > 50:
            commit_subject_counter.config(fg='#f39c12')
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

    # Теги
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
    output.insert(tk.END, '«Архив» — создать delta-архив изменённых файлов, копировать в облако (см. Настройки).\n\n', 'dim')
    output.config(state=tk.DISABLED)

    # Сохраняем ссылки на виджеты в gui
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

    # Контекстное меню и горячие клавиши
    attach_context_menu(
        output,
        gui.root,
        clear_callback=lambda: _clear_git_output(gui)
    )
    attach_copy_select_bindings(output, gui.root)


def _log_n(gui):
    """Вернуть выбранное N для лога как строку-аргумент."""
    try:
        n = gui.git_log_n_var.get()
    except AttributeError:
        return ''
    return n if n else ''


def _clear_git_output(gui):
    """Очистить вывод git-вкладки."""
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.delete('1.0', tk.END)
    out.config(state=tk.DISABLED)


def _run_git_op(gui, command, argument=''):
    """Выполнить git-команду через agent.execute в отдельном потоке."""
    import threading

    start_spinner(gui.git_status, 'Выполняется', color='#f39c12')

    _clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, f'> {command} {argument}\n'.rstrip() + '\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        full_cmd = command + (' ' + argument if argument else '')
        try:
            result = gui.agent.execute(full_cmd)
        except Exception as e:
            result = f'ОШИБКА: {e}'
        gui.root.after(0, _show_git_result, gui, result)

    threading.Thread(target=worker, daemon=True).start()


def _show_git_result(gui, result):
    """Показать результат git-команды в главном потоке."""
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, result + '\n')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)

    is_error = result.startswith('Ошибка') or result.startswith('ОШИБКА')
    if is_error:
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    else:
        stop_spinner(gui.git_status, text='Готов', color='#2ecc71')


# ===========================================================================
# Архивация
# ===========================================================================

def _do_archive(gui):
    """Создать delta-архив изменённых файлов.

    - get_changed_files → если пусто, сообщаем и выходим.
    - run_archive_flow → диск, потом облако (если включено), журнал.
    - При ok=True обновляем last_archive_time в settings.json.
    - messagebox только при провале; успех — в выводе и статусе.
    """
    import threading
    import time
    from tkinter import messagebox

    from core import settings as app_settings
    from core.files import get_changed_files
    from core.archive import ArchiveReason
    from core.archive_flow import run_archive_flow

    # Блокируем кнопку, показываем спиннер
    gui.git_archive_btn.config(state=tk.DISABLED, text='⏳ Архив...')
    start_spinner(gui.git_status, 'Архив', color='#27ae60')

    _clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Архивация изменённых файлов...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    project_root = gui.agent.cwd or os.getcwd()
    settings_snapshot = dict(gui.settings_data)

    def worker():
        try:
            files = get_changed_files(project_root)
        except Exception as e:
            gui.root.after(0, _on_archive_error, gui, f'git status: {e}', None)
            return

        if not files:
            gui.root.after(0, _on_archive_empty, gui)
            return

        try:
            result = run_archive_flow(
                project_root,
                files,
                ArchiveReason.MANUAL,
                settings_snapshot,
            )
        except Exception as e:
            gui.root.after(0, _on_archive_error, gui, f'flow: {e}', None)
            return

        gui.root.after(0, _on_archive_done, gui, result, files)

    threading.Thread(target=worker, daemon=True).start()


def _on_archive_empty(gui):
    """Изменений нет — архивировать нечего."""
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Изменений нет — архивировать нечего.\n', 'dim')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)

    stop_spinner(gui.git_status, text='Изменений нет', color='#95a5a6')
    gui.git_archive_btn.config(state=tk.NORMAL, text='Архив')


def _on_archive_error(gui, message, _unused):
    """Ошибка на этапе получения списка файлов или запуска flow."""
    from tkinter import messagebox

    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, f'ОШИБКА: {message}\n', 'fail')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)

    stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    gui.git_archive_btn.config(state=tk.NORMAL, text='Архив')

    messagebox.showerror('Ошибка архивации', message)


def _on_archive_done(gui, result, files):
    """Разобрать ArchiveFlowResult: показать в выводе, обновить статус, last_archive_time."""
    import time
    from tkinter import messagebox

    from core import settings as app_settings

    out = gui.git_output
    out.config(state=tk.NORMAL)

    total_files = len(files)

    if result.stage == 'done':
        out.insert(tk.END,
                   f'✓ Архив создан: {result.archive_path.name}\n', 'ok')
        out.insert(tk.END, f'  Файлов: {total_files}\n', 'dim')
        if result.cloud_attempted:
            if result.cloud_path is not None:
                out.insert(tk.END,
                           f'  Облако: {result.cloud_path}\n', 'ok')
            else:
                out.insert(tk.END, '  Облако: не удалось\n', 'fail')
        else:
            out.insert(tk.END, '  Облако: выключено\n', 'dim')
        if result.pruned:
            out.insert(tk.END,
                       f'  Ротация: удалено {result.pruned}\n', 'dim')
        if result.resolved_count:
            out.insert(tk.END,
                       f'  Закрыто прошлых неудач: {result.resolved_count}\n',
                       'dim')
        out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
        out.see(tk.END)
        out.config(state=tk.DISABLED)

        # Обновляем last_archive_time
        try:
            gui.settings_data['last_archive_time'] = time.time()
            app_settings.save_settings(gui.settings_data)
        except Exception:
            pass

        stop_spinner(gui.git_status, text='✓ Архив создан', color='#2ecc71')

    elif result.stage == 'pc':
        out.insert(tk.END, '✗ Не удалось создать архив\n', 'fail')
        if result.pc_message:
            out.insert(tk.END, f'  {result.pc_message}\n', 'fail')
        out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
        out.see(tk.END)
        out.config(state=tk.DISABLED)

        stop_spinner(gui.git_status, text='✗ Ошибка', color='#e74c3c')

        if result.pc_message:
            messagebox.showerror('Ошибка архивации', result.pc_message)

    elif result.stage == 'cloud':
        out.insert(tk.END,
                   f'⚠ Архив создан: {result.archive_path.name}\n', 'ok')
        out.insert(tk.END, '  Но в облако не ушёл:\n', 'fail')
        if result.cloud_message:
            out.insert(tk.END, f'  {result.cloud_message}\n', 'fail')
        out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
        out.see(tk.END)
        out.config(state=tk.DISABLED)

        # Локальный архив есть — обновляем last_archive_time
        try:
            gui.settings_data['last_archive_time'] = time.time()
            app_settings.save_settings(gui.settings_data)
        except Exception:
            pass

        stop_spinner(gui.git_status, text='⚠ Облако', color='#f39c12')

        msg = 'Архив создан на диске, но не скопирован в облако.'
        if result.cloud_message:
            msg += f'\n\n{result.cloud_message}'
        messagebox.showwarning('Облако недоступно', msg)

    else:
        # stage == 'empty' — теоретически сюда не попадём (проверено выше),
        # но на всякий случай.
        out.insert(tk.END, 'Изменений нет.\n', 'dim')
        out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
        out.see(tk.END)
        out.config(state=tk.DISABLED)

        stop_spinner(gui.git_status, text='Изменений нет', color='#95a5a6')

    gui.git_archive_btn.config(state=tk.NORMAL, text='Архив')


# ===========================================================================
# Генерация коммита
# ===========================================================================

def _generate_commit(gui):
    """Сгенерировать CC-коммит через Ollama по текущему git diff."""
    import threading
    from core import git_ops, ollama_client, commit_helper

    gui.git_generate_btn.config(state=tk.DISABLED, text='⏳ Генерация...')
    start_spinner(gui.git_status, 'Генерация', color='#9b59b6')

    _clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Запрос к Ollama для генерации коммита...\n', 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        try:
            diff_result = git_ops.git_diff(cwd=gui.agent.cwd)
        except Exception as e:
            gui.root.after(0, _show_generate_error, gui, f'Ошибка git diff: {e}')
            return

        if not diff_result.get('success'):
            gui.root.after(0, _show_generate_error, gui,
                           f"Ошибка git diff: {diff_result.get('stderr', '')}")
            return

        diff_text = (diff_result.get('stdout') or '').strip()
        if not diff_text:
            gui.root.after(0, _show_generate_error, gui, 'Изменений нет — нечего коммитить')
            return

        try:
            raw = ollama_client.generate_commit_proposal(diff_text)
        except Exception as e:
            gui.root.after(0, _show_generate_error, gui, f'Ошибка Ollama: {e}')
            return

        if raw is None:
            gui.root.after(0, _show_generate_error, gui, 'Ollama не ответила')
            return

        try:
            parsed = commit_helper.parse_commit_proposal(raw)
        except Exception as e:
            gui.root.after(0, _show_generate_error, gui, f'Ошибка парсинга: {e}')
            return

        gui.root.after(0, _apply_generated_commit, gui, parsed)

    threading.Thread(target=worker, daemon=True).start()


def _apply_generated_commit(gui, parsed):
    """Применить разобранный ответ модели: заполнить поля, показать объяснение."""
    if parsed.get('type'):
        gui.git_commit_type_var.set(parsed['type'])
    gui.git_commit_scope_var.set(parsed.get('scope', ''))
    gui.git_commit_subject_var.set(parsed.get('subject', ''))

    body = parsed.get('body', '')
    gui.git_commit_body_text.delete('1.0', tk.END)
    if body:
        gui.git_commit_body_text.insert('1.0', body)

    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Предложение коммита:\n', 'info')
    if parsed.get('subject_full'):
        out.insert(tk.END, f"  {parsed['subject_full']}\n", 'ok')
    if body:
        out.insert(tk.END, '\nТело:\n', 'info')
        out.insert(tk.END, body + '\n')
    if parsed.get('explanation'):
        out.insert(tk.END, '\nОбъяснение diff:\n', 'info')
        out.insert(tk.END, parsed['explanation'] + '\n')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)

    stop_spinner(gui.git_status, text='Готово', color='#2ecc71')
    gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')


def _show_generate_error(gui, message):
    """Показать ошибку генерации."""
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, message + '\n', 'fail')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)

    stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')
    gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')


def _build_cc_message(gui):
    """Собрать CC-строку из полей: 'type(scope): subject'."""
    subject = gui.git_commit_subject_var.get().strip()
    if not subject:
        return None

    ctype = gui.git_commit_type_var.get().strip() or 'chore'
    scope = gui.git_commit_scope_var.get().strip()

    if scope:
        header = f'{ctype}({scope}): {subject}'
    else:
        header = f'{ctype}: {subject}'

    body = gui.git_commit_body_text.get('1.0', tk.END).strip()

    if body:
        return f'{header}\n\n{body}'
    return header


def _do_commit(gui):
    """Создать коммит.

    Если в настройках включено «Подтверждать перед коммитом» —
    показывает диалог с чек-боксами выбора файлов.
    Иначе — коммитит все изменения (git add -A).
    """
    import threading
    from tkinter import messagebox

    # Собираем CC
    cc_message = _build_cc_message(gui)
    if cc_message is None:
        messagebox.showwarning('Предупреждение', 'Введите заголовок коммита')
        return

    # Проверяем настройку — нужно ли подтверждение
    files = None  # None = git add -A
    if gui.settings_data.get('confirm_before_commit', False):
        files = _ask_files_for_commit(gui)
        if files is None:
            # Пользователь отменил
            gui.status_bar.config(text='Коммит отменён')
            return
        if not files:
            messagebox.showwarning(
                'Предупреждение',
                'Не выбрано ни одного файла для коммита'
            )
            return

    # Блокируем кнопки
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

    # Разбор CC на заголовок и тело
    lines = cc_message.split('\n', 1)
    header = lines[0]
    body = lines[1].strip() if len(lines) > 1 else ''

    def worker():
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
        # Очищаем поля
        gui.git_commit_subject_var.set('')
        gui.git_commit_scope_var.set('')
        gui.git_commit_body_text.delete('1.0', tk.END)
        gui.git_commit_type_var.set('feat')
    else:
        stop_spinner(gui.git_status, text='Ошибка', color='#e74c3c')

    # Разблокируем кнопки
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

    # Получить список изменённых файлов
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

    # Создать диалог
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

    # Область со списком чек-боксов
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

    # Чек-боксы: имя слева, галочка справа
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

    # Кнопки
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
        padx=10,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.LEFT, padx=2)

    tk.Button(
        btn_frame,
        text='Ничего',
        command=select_none,
        bg='#3498db',
        fg='white',
        font=('Segoe UI', 10),
        padx=10,
        bd=0,
        cursor='hand2',
    ).pack(side=tk.LEFT, padx=2)

    dialog.wait_window()

    return result_holder['files']