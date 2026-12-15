"""Барьер тестов перед опасными командами и коммитом.

Кэш результата живёт в памяти процесса: рестарт NGA (устоявшаяся
практика после правок core/UI) обнулит его. Единственный
инвалидатор кэша — снимок рабочего дерева: git status --porcelain
+ rev-parse HEAD, снятый перед стартом прогона.

Список команд под барьером — в core.console.git_jobs
(поле barrier у GitCommand, функция is_barrier_command).

Умный барьер: каждый завершённый прогон пишет штамп в каталог
данных агента (%APPDATA%/NearlyGitAgent). Если свежий успешный
штамп есть (прогон за последние 10 минут), тесты пропускаются
молча — без надписей и без прогона. Все вызовы ensure_tests
получают эту проверку автоматически; параметр should_run остался
для особых случаев и тестов.
"""

import hashlib
import os
import subprocess
import threading
import time
import tkinter as tk

from core import git_ops, logger
from core.verify.tests_runner import record_test_run, should_run_tests
from ui.git.git_output import clear_git_output
from ui.spinner import start_spinner, stop_spinner


def _cwd(gui):
    return getattr(gui, 'project_root', None) or (gui.agent.cwd or '')


def get_tree_snapshot(gui):
    """Снимок рабочего дерева; None, если git недоступен."""
    cwd = _cwd(gui)
    status = git_ops.run_git_args(['status', '--porcelain'], cwd=cwd)
    if not status.get('success'):
        return None
    head = git_ops.run_git_args(['rev-parse', 'HEAD'], cwd=cwd)
    head_part = (head.get('stdout') or '').strip() if head.get('success') else ''
    raw = (status.get('stdout') or '') + '\n' + head_part
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def store_result(gui, snapshot, returncode, output):
    """Записать результат прогона в кэш (в памяти процесса)."""
    gui._test_barrier_cache = {
        'snapshot': snapshot,
        'returncode': returncode,
        'output': output,
    }


def _cache_hit(gui, snapshot):
    cache = getattr(gui, '_test_barrier_cache', None)
    return (
        snapshot is not None
        and cache is not None
        and cache.get('snapshot') == snapshot
    )


def _write_success(gui, output):
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, 'Тесты прошли успешно.\n', 'ok')
    out.insert(tk.END, output)
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)


def _write_fail(gui, output, fail_message):
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, output)
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.insert(tk.END, fail_message + '\n', 'fail')
    out.insert(tk.END, '\n' + '=' * 50 + '\n', 'dim')
    out.see(tk.END)
    out.config(state=tk.DISABLED)


def run_tests_background(gui, command_name, on_result):
    """Общий фоновый прогон python tests/run_tests.py.

    on_result(gui, output, returncode) вызывается в UI-потоке.
    """
    gui.git_commit_btn.config(state=tk.DISABLED, text='⏳ Тесты...')
    gui.git_generate_btn.config(state=tk.DISABLED)
    start_spinner(gui.git_status, 'Тесты', color='#f39c12')
    start_spinner(gui.console_status, 'Тесты', color='#f39c12')

    if command_name == 'коммит':
        header = 'Прогон тестов перед коммитом...\n'
    else:
        header = f'Прогон тестов перед `git {command_name}`...\n'

    clear_git_output(gui)
    out = gui.git_output
    out.config(state=tk.NORMAL)
    out.insert(tk.END, header, 'info')
    out.insert(tk.END, '-' * 50 + '\n', 'dim')
    out.config(state=tk.DISABLED)

    def worker():
        with gui.agent.busy_context('тесты'):
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            env['PYTHONUTF8'] = '1'
            try:
                proc = subprocess.run(
                    ['python', os.path.join('tests', 'run_tests.py')],
                    cwd=_cwd(gui),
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
        gui.root.after(0, on_result, gui, output, returncode)

    threading.Thread(target=worker, daemon=True).start()


def ensure_tests(gui, enabled, command_name, on_ready, on_blocked,
                 fail_message='ТЕСТЫ УПАЛИ. Команда отменена.',
                 switch_tab=False, should_run=None):
    """Публичная точка входа барьера.

    enabled=False — сразу on_ready, кэш и штамп не читаются.
    Умный барьер: should_run не задан — строится стандартный
    (штамп прогона из каталога данных агента). Свежий успешный
    прогон — молча on_ready без надписей и без кэша. Ошибка внутри
    предиката трактуется как «тесты нужны».
    Кэш валиден (успех, снимок совпал) — on_ready без прогона.
    Кэш с провалом — сохранённый отчёт заново и on_blocked
    (тесты не перезапускаются). Иначе — прогон, запись в кэш и
    штамп (успех или падение — любой завершённый прогон).
    Все четыре события журнала барьера пишутся здесь; источник —
    command_name.
    """
    if not enabled:
        logger.append_event('barrier_skip_other',
                            detail={'command': command_name,
                                    'reason': 'disabled'})
        on_ready()
        return

    if getattr(gui, '_test_barrier_running', False):
        gui.status_bar.config(text='Идёт прогон тестов — дождитесь завершения.')
        return

    if should_run is None:
        def should_run():
            return should_run_tests(_cwd(gui))

    try:
        need = bool(should_run())
    except Exception:
        need = True
    if not need:
        logger.append_event('barrier_skip_stamp',
                            detail={'command': command_name})
        on_ready()
        return

    snapshot = get_tree_snapshot(gui)
    if _cache_hit(gui, snapshot):
        cache = gui._test_barrier_cache
        if cache['returncode'] == 0:
            logger.append_event('barrier_skip_other',
                                detail={'command': command_name,
                                        'reason': 'cache_ok'})
            gui.status_bar.config(
                text='Тесты уже пройдены для этого состояния дерева.',
            )
            on_ready()
        else:
            logger.append_event('barrier_skip_other',
                                detail={'command': command_name,
                                        'reason': 'cache_fail'})
            _write_fail(gui, cache['output'], fail_message)
            on_blocked()
        return

    def _result(g, output, returncode):
        store_result(g, snapshot, returncode, output)
        g._test_barrier_running = False
        if switch_tab:
            try:
                g.notebook.select(g.tab_git)
            except Exception:
                pass
        ok = returncode == 0
        record_test_run(_cwd(g), ok)
        logger.append_event(
            'barrier_run_end',
            severity='info' if ok else 'warning',
            result='ok' if ok else 'fail',
            detail={'command': command_name,
                    'duration_s': round(time.monotonic() - t0, 1)},
        )
        stop_spinner(
            g.git_status,
            text='Тесты OK' if ok else 'Тесты упали',
            color='#2ecc71' if ok else '#e74c3c',
        )
        stop_spinner(
            g.console_status,
            text='Тесты OK' if ok else 'Тесты упали',
            color='#2ecc71' if ok else '#e74c3c',
        )
        g.git_commit_btn.config(state=tk.NORMAL, text='Создать')
        g.git_generate_btn.config(state=tk.NORMAL, text='✨ Сгенерировать')
        if ok:
            _write_success(g, output)
            on_ready()
        else:
            _write_fail(g, output, fail_message)
            on_blocked()

    t0 = time.monotonic()
    logger.append_event('barrier_run_start',
                        detail={'command': command_name})
    gui._test_barrier_running = True
    run_tests_background(gui, command_name, _result)
