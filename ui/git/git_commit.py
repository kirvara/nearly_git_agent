# -*- coding: utf-8 -*-
"""Логика коммита вкладки «Git».

Вынесено из ui/git_tab.py (рефакторинг 2026-10-17).

Что здесь:
- generate_commit(gui)        — «✨ Сгенерировать» через Ollama;
- apply_generated_commit(gui, parsed, error) — заполнить форму;
- build_cc_message(gui)       — собрать CC-сообщение из формы;
- do_commit(gui)              — «Создать»: тесты (если надо) → коммит;
- run_tests_for_commit(gui, cc) — прогон тестов перед коммитом;
- on_tests_for_commit_done(gui, cc, output, rc) — результат тестов;
- check_git_state_before_commit(gui) — диагностика git-состояния;
- continue_commit(gui, cc)    — диалог выбора файлов → коммит;
- on_commit_result(gui, result, version_result) — итог коммита.

Зависимости:
- ask_files_for_commit — из ui.git.git_commit_dialog;
- clear_git_output — из ui.git.git_output;
- start_spinner, stop_spinner — из ui.spinner;
- core.git_ops, core.commit_helper, core.version_service — внутри функций.
"""

import os
import subprocess
import threading
import tkinter as tk

from tkinter import messagebox

from ui.spinner import start_spinner, stop_spinner
from ui.git.git_output import clear_git_output
from ui.git.git_commit_dialog import ask_files_for_commit
from core.commit_areas import is_valid_scope, remember_scope, get_areas
from core.commit_validation import validate_commit_message, check_infinitive
from core import settings as app_settings


# ---------------------------------------------------------------------------
# Генерация через Ollama
# ---------------------------------------------------------------------------

def generate_commit(gui):
    """Сгенерировать сообщение коммита через Ollama в фоне."""
    gui.git_generate_btn.config(state=tk.DISABLED, text='⏳ Генерация...')
    gui.git_commit_btn.config(state=tk.DISABLED)
    start_spinner(gui.git_status, 'Генерация', color='#9b59b6')

    clear_git_output(gui)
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
        gui.root.after(0, apply_generated_commit, gui, proposal, error)

    threading.Thread(target=worker, daemon=True).start()


def apply_generated_commit(gui, parsed, error):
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


# ---------------------------------------------------------------------------
# Сборка CC-сообщения
# ---------------------------------------------------------------------------

def build_cc_message(gui):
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


# ---------------------------------------------------------------------------
# Коммит: точка входа
# ---------------------------------------------------------------------------

def do_commit(gui):
    """Создать коммит.

    Проверки по порядку:
    1. Заголовок — не пуст.
    2. Scope — валиден (только a-z, 0-9, _, -).
    3. Если scope валиден и новый — запомнить в истории.
    4. Прогон тестов (если включено).
    5. Диалог выбора файлов (если включено) → коммит.
    """
    cc_message = build_cc_message(gui)
    if cc_message is None:
        messagebox.showwarning('Предупреждение', 'Введите заголовок коммита')
        return

    # Валидация scope — до тестов и до диалога файлов.
    scope = gui.git_commit_scope_var.get().strip()
    if not is_valid_scope(scope):
        messagebox.showwarning(
            'Ошибка',
            'Область может содержать только a-z, 0-9, _, -. '
            'Исправьте или оставьте пустым.'
        )
        # Вернуть фокус в поле scope, чтобы пользователь сразу поправил.
        try:
            combo = getattr(gui, 'git_commit_scope_combo', None)
            if combo is not None:
                combo.focus_set()
        except Exception:
            pass
        return

    # Проверка формы коммита (длина + инфинитив) — если включена
    # в Настройках. Пустой заголовок уже отсечён build_cc_message.
    if gui.settings_data.get('validate_commit_form', True):
        subject = gui.git_commit_subject_var.get().strip()
        body = gui.git_commit_body_text.get('1.0', tk.END).strip()

        errors = validate_commit_message(subject, body)
        if errors:
            messagebox.showwarning('Ошибка', '\n'.join(errors))
            return

        warns = check_infinitive(subject)
        if warns:
            if not messagebox.askyesno(
                'Проверка инфинитива',
                '\n'.join(warns) + '\n\nВсё равно создать коммит?'
            ):
                return

    # Автодобавление scope в историю (если не пуст и ещё не там).
    if scope:
        added = remember_scope(gui.settings_data, scope)
        if added:
            app_settings.save_settings(gui.settings_data)
            try:
                combo = getattr(gui, 'git_commit_scope_combo', None)
                if combo is not None:
                    combo['values'] = tuple(get_areas(gui.settings_data))
            except Exception:
                pass

    if gui.settings_data.get('tests_before_commit', False):
        run_tests_for_commit(gui, cc_message)
        return

    continue_commit(gui, cc_message)


# ---------------------------------------------------------------------------
# Прогон тестов перед коммитом
# ---------------------------------------------------------------------------

def run_tests_for_commit(gui, cc_message):
    """Прогнать тесты перед коммитом (в фоне)."""
    gui.git_commit_btn.config(state=tk.DISABLED, text='⏳ Тесты...')
    gui.git_generate_btn.config(state=tk.DISABLED)
    start_spinner(gui.git_status, 'Тесты', color='#f39c12')

    clear_git_output(gui)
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

        gui.root.after(0, on_tests_for_commit_done, gui, cc_message, output, returncode)

    threading.Thread(target=worker, daemon=True).start()


def on_tests_for_commit_done(gui, cc_message, output, returncode):
    """Обработка результата тестов перед коммитом."""
    try:
        gui.notebook.select(gui.tab_git)
    except Exception:
        pass

    if returncode != 0:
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

    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Тесты прошли успешно.\n', 'ok')
    out.insert(tk.END, output)
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    stop_spinner(gui.git_status, text='Тесты OK', color='#2ecc71')
    gui.git_commit_btn.config(text='Создать')
    gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')

    continue_commit(gui, cc_message)


# ---------------------------------------------------------------------------
# Диагностика git-состояния перед коммитом (Вариант B)
# ---------------------------------------------------------------------------

def check_git_state_before_commit(gui):
    """Проверить состояние репозитория перед коммитом.

    Возвращает True — можно продолжать коммит; False — блокировать.

    Правила:
    - идёт merge/rebase/cherry-pick/... → блок (опасно коммитить);
    - есть конфликтные файлы → блок (их нельзя коммитить);
    - HEAD отсоединён → предупреждение, спросить «Продолжить?»;
    - нет изменений для коммита → блок («нечего коммитить»).

    Диагностика пишется в git_output, чтобы пользователь видел,
    почему коммит не пошёл. Не блокирует UI — синхронные вызовы
    git_state дешёвые (несколько git-команд).
    """
    from core.git_state import (
        in_progress_operation,
        conflicted_files,
        is_detached_head,
        has_changes,
    )

    cwd = gui.agent.cwd

    def _log(text, tag='info'):
        out = gui.git_output
        out.config(state=tk.NORMAL)
        out.insert(tk.END, text + '\n', tag)
        out.see(tk.END)
        out.config(state=tk.DISABLED)

    # 1. Незавершённая операция — блок.
    op = in_progress_operation(cwd=cwd)
    if op is not None:
        msg = (
            f'Идёт операция git: {op}. '
            'Завершите или отмените её перед коммитом.'
        )
        _log('Диагностика: ' + msg, 'fail')
        messagebox.showwarning('Коммит заблокирован', msg)
        return False

    # 2. Конфликты — блок.
    conflicts = conflicted_files(cwd=cwd)
    if conflicts:
        msg = (
            'Есть конфликтные файлы:\n  ' + '\n  '.join(conflicts) +
            '\n\nРазрешите конфликты перед коммитом.'
        )
        _log('Диагностика: конфликты — ' + ', '.join(conflicts), 'fail')
        messagebox.showwarning('Коммит заблокирован', msg)
        return False

    # 3. Detached HEAD — предупреждение, не блок.
    if is_detached_head(cwd=cwd):
        _log('Диагностика: HEAD отсоединён (detached HEAD).', 'warn')
        if not messagebox.askyesno(
            'Detached HEAD',
            'HEAD отсоединён. Коммит создаст отвязанную историю, '
            'которая может потеряться.\n\nВсё равно создать коммит?'
        ):
            _log('Коммит отменён пользователем (detached HEAD).', 'dim')
            return False

    # 4. Нечего коммитить — блок.
    if not has_changes(cwd=cwd):
        _log('Диагностика: нечего коммитить (нет изменений).', 'dim')
        messagebox.showinfo(
            'Нечего коммитить',
            'В рабочей копии нет изменений для коммита.'
        )
        return False

    _log('Диагностика: состояние репозитория в порядке.', 'ok')
    return True


# ---------------------------------------------------------------------------
# Продолжение коммита
# ---------------------------------------------------------------------------

def continue_commit(gui, cc_message):
    """Продолжить коммит после возможного прогона тестов."""
    files = None
    if gui.settings_data.get('confirm_before_commit', False):
        files = ask_files_for_commit(gui)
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

    # Диагностика git-состояния перед коммитом (Вариант B).
    # Блокирует merge/rebase/конфликты/«нечего коммитить»,
    # предупреждает при detached HEAD. Отключается чекбоксом
    # «Проверять git-статус» в панели Git.
    print('[DEBUG] git_status_check =', repr(gui.settings_data.get('git_status_check')))
    if gui.settings_data.get('git_status_check', True):
        if not check_git_state_before_commit(gui):
            gui.status_bar.config(text='Коммит отменён (диагностика git)')
            gui.git_commit_btn.config(state=tk.NORMAL, text='Создать')
            gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')
            return

    # Барьер синтаксиса: проверяем файлы, которые войдут в коммит.
    # Всегда включён — коммитить сломанный код нельзя.
    from core.files import get_changed_files
    from core.syntax.barrier import check_changed_files

    changed = get_changed_files(gui.agent.cwd)
    if changed is not None:
        if files is not None:
            selected = set(files)
            to_check = [cf for cf in changed if cf.rel_path in selected]
        else:
            to_check = changed

        barrier = check_changed_files(to_check, gui.agent.cwd)
        if not barrier.ok:
            from ui.widgets.error_list_dialog import show_error_list
            from ui.widgets.error_list_format import format_issues_for_dialog

            lines = format_issues_for_dialog(
                barrier.issues, gui.agent.cwd or ''
            )
            show_error_list(
                gui.root,
                'Коммит не создан',
                'Обнаружены синтаксические ошибки в файлах коммита. '
                'Исправьте их и повторите попытку.',
                lines,
            )
            gui.git_commit_btn.config(state=tk.NORMAL, text='Создать')
            gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')
            return

    gui.git_commit_btn.config(state=tk.DISABLED, text='⏳ Коммит...')
    gui.git_generate_btn.config(state=tk.DISABLED)
    start_spinner(gui.git_status, 'Коммит', color='#27ae60')

    clear_git_output(gui)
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

            # Умное версионирование: после успешного коммита
            # пересчитать версии файлов и сохранить в .nga_versions.json.
            version_result = None
            if result.get('success'):
                try:
                    from core.version_service import (
                        update_versions_after_commit,
                    )
                    version_result = update_versions_after_commit(
                        gui.agent.cwd, cwd=gui.agent.cwd,
                    )
                except Exception as e:
                    version_result = {
                        'updated': {}, 'skipped': [], 'saved': False,
                        'error': str(e),
                    }
        gui.root.after(0, on_commit_result, gui, result, version_result)

    threading.Thread(target=worker, daemon=True).start()


def on_commit_result(gui, result, version_result=None):
    """Обработка результата коммита (result — dict от git_ops.git_commit)."""
    out = gui.git_output
    out.config(state=tk.NORMAL)

    if result.get('success'):
        stdout = (result.get('stdout') or '').strip()
        if stdout:
            out.insert(tk.END, stdout + '\n', 'ok')
        out.insert(tk.END, 'Коммит создан.\n', 'ok')
        if version_result:
            updated = version_result.get('updated') or {}
            skipped = version_result.get('skipped') or []
            err = version_result.get('error')
            if err:
                out.insert(tk.END, f'Версии: ошибка — {err}\n', 'fail')
            elif updated:
                out.insert(
                    tk.END,
                    f'Версии: обновлено {len(updated)} файлов.\n',
                    'ok',
                )
                for path, ver in updated.items():
                    out.insert(tk.END, f'  {path} → {ver}\n', 'dim')
                prog = version_result.get('program_version')
                if prog:
                    out.insert(
                        tk.END,
                        f'Версия программы: {prog}\n',
                        'ok',
                    )
            if skipped:
                out.insert(
                    tk.END,
                    f'Версии: пропущено {len(skipped)} (удалены/нет на диске).\n',
                    'dim',
                )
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