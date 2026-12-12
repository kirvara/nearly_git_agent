# ui/git/commit/flow.py
"""Поток создания коммита (UI-сторона).

Собирает CommitFlow с UI-колбэками: диалоги, вывод, спиннеры.
Порядок шагов живёт в core/commit_flow.py — здесь только «как показать».
"""

import threading
import tkinter as tk
from tkinter import messagebox

from core.commit_flow import (
    REASON_NO_CHANGES,
    REASON_NO_FILES_SELECTED,
    REASON_PRECONDITIONS,
    REASON_SYNTAX_FAILED,
    REASON_TESTS_FAILED,
    REASON_USER_CANCELLED,
    CommitFlow,
)

# Тексты статуса по причинам прерывания; диалоги рисует on_abort.
ABORT_TEXTS = {
    REASON_PRECONDITIONS: 'Коммит отменён (диагностика git)',
    REASON_NO_CHANGES: 'Нечего коммитить',
    REASON_TESTS_FAILED: 'Тесты упали. Коммит отменён.',
    REASON_USER_CANCELLED: 'Коммит отменён',
    REASON_NO_FILES_SELECTED: 'Не выбрано ни одного файла',
    REASON_SYNTAX_FAILED: 'Коммит отменён (синтаксические ошибки)',
}


def do_commit(gui):
    """Создать коммит.

    Проверки по порядку:
    0. Обязательные поля — ядро (тело — по профилю,
       commit_body_required).
    1. Заголовок — не пуст.
    2. Scope — валиден (только a-z, 0-9, _, -).
    3. Если scope валиден и новый — запомнить в истории.
    4. Валидация сообщения и инфинитив (если включено).
    Далее — CommitFlow: диагностика git, изменения, тесты,
    диалог выбора файлов, синтакс-барьер, коммит.
    """
    from core import settings as app_settings
    from core.commit_areas import (
        get_areas,
        is_valid_scope,
        remember_scope,
    )
    from core.commit_validation import (
        check_infinitive,
        validate_commit_message,
        validate_commit_required,
    )
    from ui.git.git_commit import build_cc_message

    # Ранний отказ по обязательным полям: до потока и тестов.
    # Требование тела снимается профилем (commit_body_required) —
    # как в ядре, действует независимо от validate_commit_form.
    subject_raw = gui.git_commit_subject_var.get().strip()
    body_raw = gui.git_commit_body_text.get('1.0', tk.END).strip()
    body_required = app_settings.is_commit_body_required()
    required_errors = validate_commit_required(
        subject_raw, body_raw, body_required,
    )
    if required_errors:
        messagebox.showwarning('Ошибка', '\n'.join(required_errors))
        return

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

    build_commit_flow(gui, cc_message).start()


def build_commit_flow(gui, cc_message):
    """Собрать CommitFlow с UI-колбэками для текущего окна."""
    from core.files import get_changed_files
    from core.syntax.barrier import check_changed_files

    # Объекты изменений (с rel_path) живут между шагами: оркестратор
    # оперирует путями-строками, синтакс-барьер — объектами.
    state = {'items': []}

    def start_test_barrier(done):
        from .runner_tests import run_tests_for_commit
        run_tests_for_commit(gui, done)

    def check_preconditions():
        # Тяжёлая диагностика отключаема; пустоту изменений проверяет
        # сам оркестратор — всегда, независимо от настроек.
        if not gui.settings_data.get('git_status_check', True):
            return None
        from .preconditions import check_git_state_before_commit
        if not check_git_state_before_commit(gui, check_has_changes=False):
            return REASON_PRECONDITIONS
        return None

    def collect_changes():
        # Ошибка git (None) трактуется как пустой набор: коммитить нечего.
        items = get_changed_files(gui.agent.cwd) or []
        state['items'] = items
        return [cf.rel_path for cf in items]

    def run_syntax_barrier(_changes, files):
        if files is not None:
            selected = set(files)
            to_check = [cf for cf in state['items']
                        if cf.rel_path in selected]
        else:
            to_check = list(state['items'])
        barrier = check_changed_files(to_check, gui.agent.cwd)
        if barrier.ok:
            return True
        from ui.widgets.error_list_dialog import show_error_list
        from ui.widgets.error_list_format import format_issues_for_dialog
        lines = format_issues_for_dialog(barrier.issues, gui.agent.cwd or '')
        show_error_list(
            gui.root,
            'Коммит не создан',
            'Обнаружены синтаксические ошибки в файлах коммита. '
            'Исправьте их и повторите попытку.',
            lines,
        )
        return False

    def make_commit(files):
        _start_commit(gui, cc_message, files)

    def on_abort(reason):
        if reason == REASON_NO_CHANGES:
            from tkinter import messagebox as _mb
            _mb.showinfo(
                'Нечего коммитить',
                'В рабочей копии нет изменений для коммита.')
        elif reason == REASON_NO_FILES_SELECTED:
            from tkinter import messagebox as _mb
            _mb.showwarning(
                'Предупреждение',
                'Не выбрано ни одного файла для коммита')
        _reset_buttons(gui)
        gui.status_bar.config(
            text=ABORT_TEXTS.get(reason, 'Коммит отменён'))

    choose_files = None
    if gui.settings_data.get('confirm_before_commit', False):
        def choose_files(_changes):
            from ui.git.git_commit_dialog import ask_files_for_commit
            return ask_files_for_commit(gui)

    return CommitFlow(
        check_preconditions=check_preconditions,
        collect_changes=collect_changes,
        start_test_barrier=start_test_barrier,
        run_syntax_barrier=run_syntax_barrier,
        make_commit=make_commit,
        on_abort=on_abort,
        choose_files=choose_files,
    )


def _start_commit(gui, cc_message, files):
    """Отключить кнопки, показать вывод и запустить коммит в фоне."""
    from ui.git.git_output import clear_git_output
    from ui.spinner import start_spinner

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
    from ui.spinner import stop_spinner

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
                    f'Версии: пропущено {len(skipped)} '
                    '(удалены/нет на диске).\n',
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


def _reset_buttons(gui):
    gui.git_commit_btn.config(state=tk.NORMAL, text='Создать')
    gui.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')
