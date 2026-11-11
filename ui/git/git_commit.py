# -*- coding: utf-8 -*-
"""Логика коммита вкладки «Git».

Что здесь:
- generate_commit(gui)        — «✨ Сгенерировать» через Ollama;
- apply_generated_commit(gui, parsed, error) — заполнить форму;
- build_cc_message(gui)       — собрать CC-сообщение из формы.

Всё остальное (проверки, тесты, поток) вынесено в пакет ui/git/commit/.
"""

import tkinter as tk
from tkinter import messagebox
import threading

from ui.spinner import start_spinner, stop_spinner
from ui.git.git_output import clear_git_output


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


# ==============================================================================
# Делегации в пакет ui/git/commit/ (для обратной совместимости)
# ==============================================================================

def do_commit(gui):
    from ui.git.commit.flow import do_commit
    do_commit(gui)

def continue_commit(gui, cc_message):
    from ui.git.commit.flow import continue_commit
    continue_commit(gui, cc_message)

def on_commit_result(gui, result, version_result=None):
    from ui.git.commit.flow import on_commit_result
    on_commit_result(gui, result, version_result)

def check_git_state_before_commit(gui):
    from ui.git.commit.preconditions import check_git_state_before_commit
    return check_git_state_before_commit(gui)

def run_tests_for_commit(gui, cc_message):
    from ui.git.commit.runner_tests import run_tests_for_commit
    run_tests_for_commit(gui, cc_message)

def on_tests_for_commit_done(gui, cc_message, output, returncode):
    from ui.git.commit.runner_tests import on_tests_for_commit_done
    on_tests_for_commit_done(gui, cc_message, output, returncode)