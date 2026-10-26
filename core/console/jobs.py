"""Фоновый запуск внешних процессов с построчным выводом (без tkinter)."""
"""Фоновый запуск внешних процессов с построчным выводом (без tkinter).

Модуль не зависит от Tk и от git. Используется консолью для `тесты`,
`git push/pull/fetch` и любых будущих внешних процессов.

Контракт:
    run_process(root, argv, on_line, on_done, timeout=None) -> JobHandle

- `on_line(str)` вызывается из worker-потока на каждую строку вывода
  (stdout и stderr объединены).
- `on_done(rc: int)` вызывается из worker-потока по завершении.
  rc == 0 — успех; rc < 0 — ошибка запуска/чтения; иначе — код процесса.
- Возвращаемый JobHandle позволяет проверить `is_alive()` и вызвать
  `cancel()` (best-effort terminate).

Декодирование вывода процесса выполняется с errors='replace' — это
вывод внешнего процесса, не файловый I/O; договорённость про побайтовый
I/O относится к чтению/записи файлов и здесь не нарушается.
"""

import os
import subprocess
import threading


class JobHandle:
    """Управление фоновым процессом, запущенным через run_process."""

    def __init__(self, thread, proc_holder):
        """Сохранить поток и контейнер процесса для управления."""
        self._thread = thread
        self._proc_holder = proc_holder

    def is_alive(self):
        """Вернуть True, если worker-поток ещё работает."""
        return self._thread.is_alive()

    def cancel(self):
        """Best-effort завершить процесс (terminate)."""
        proc = self._proc_holder.get('proc')
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass


def _build_env():
    """Собрать окружение с UTF-8 для дочернего процесса."""
    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONUTF8'] = '1'
    return env


def run_process(root, argv, on_line, on_done, timeout=None):
    """Запустить argv в cwd=root в фоне, построчно отдавая вывод.

    root     — рабочая директория (str или Path).
    argv     — список аргументов (первый — исполняемый файл).
    on_line  — callable(str), вызывается на каждую строку вывода.
    on_done  — callable(int), вызывается по завершении (rc).
    timeout  — секунды; при превышении процесс terminate и rc = -1.

    Возвращает JobHandle.
    """
    proc_holder = {}

    def worker():
        rc = -1
        proc = None
        timer = None
        try:
            proc = subprocess.Popen(
                argv,
                cwd=str(root),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding='utf-8',
                errors='replace',
                bufsize=1,
                env=_build_env(),
            )
            proc_holder['proc'] = proc

            if timeout is not None:
                def _kill():
                    try:
                        if proc.poll() is None:
                            proc.terminate()
                    except Exception:
                        pass
                timer = threading.Timer(timeout, _kill)
                timer.daemon = True
                timer.start()

            try:
                for line in proc.stdout:
                    if line.endswith('\n'):
                        line = line[:-1]
                    if line.endswith('\r'):
                        line = line[:-1]
                    try:
                        on_line(line)
                    except Exception:
                        pass
                rc = proc.wait()
            finally:
                if timer is not None:
                    timer.cancel()

        except FileNotFoundError as e:
            try:
                on_line('ОШИБКА ЗАПУСКА: файл не найден: {}'.format(e))
            except Exception:
                pass
            rc = -1
        except Exception as e:
            try:
                on_line('ОШИБКА ФОНОВОГО ПРОЦЕССА: {}'.format(e))
            except Exception:
                pass
            rc = -1
        finally:
            if timer is not None:
                try:
                    timer.cancel()
                except Exception:
                    pass
            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                except Exception:
                    pass
            try:
                on_done(rc)
            except Exception:
                pass

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    return JobHandle(thread, proc_holder)