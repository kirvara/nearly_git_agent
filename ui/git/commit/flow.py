# -*- coding: utf-8 -*-
"""Основной поток коммита (создание, продолжение, результат)."""

import tkinter as tk
from tkinter import messagebox

import threading
from ui.spinner import start_spinner, stop_spinner
from ui.git.git_output import clear_git_output
from ui.git.git_commit_dialog import ask_files_for_commit
from core.commit_areas import is_valid_scope, remember_scope, get_areas
from core.commit_validation import validate_commit_message, check_infinitive
from core import settings as app_settings

from ui.git.commit.preconditions import check_git_state_before_commit
from ui.git.commit.runner_tests import run_tests_for_commit


def do_commit(gui):
    """Создать коммит.

    Проверки по порядку:
    1. Заголовок — не пуст.
    2. Scope — валиден (только a-z, 0-9, _, -).
    3. Если scope валиден и новый — запомнить в истории.
    4. Прогон тестов (если включено).
    5. Диалог выбора файлов (если включено) → коммит.
    """
    from ui.git.git_commit import build_cc_message
    
    cc_message = build_cc_message(gui)
    if cc_message is None:
        messagebox.showwarning('Предупреждение', 'Введите заголовок коммита')
        return

    scope = gui.git_commit_scope_var.get().strip()
    if not is_valid_scope(scope):
        messagebox.showwarning(
            'Ошибка',
            'Область может содержать только a-z, 0-9, _, -. '
            'Исправьте или оставьте пустым.'
        )
        try:
            combo = getattr(gui, 'git_commit_scope_combo', None)
            if combo is not None:
                combo.focus_set()
        except Exception:
            pass
        return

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


def continue_commit(gui, cc_message):
    """Продолжить коммит после возможного прогона тестов."""
    # 1) Диагностика git-состояния — ДО диалога выбора файлов.
    #    Отключается чекбоксом «Проверять git-статус» в панели Git.
    if gui.settings_data.get('git_status_check', True):
        if not check_git_state_before_commit(gui):
            gui.status_bar.config(text='Коммит отменён (диагностика git)')
            gui.git_commit_btn.config(state=tk.NORMAL, text='Создать')
            gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')
            return

    # 2) Диалог выбора файлов (если включён confirm_before_commit).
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

    # Барьер синтаксиса: проверяем файлы, которые войдут в коммит.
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
    """Обработка результата коммита."""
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