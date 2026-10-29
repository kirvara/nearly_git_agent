"""Фоновый запуск внешних процессов с построчным выводом (без tkinter).

Модуль не зависит от Tk и от git. Используется консолью для `тесты`,
`git push/pull/fetch` и любых будущих внешних процессов.

Контракт:
    run_process(root, argv, on_line, on_done, timeout=None) -> JobHandle

- `on_line(str)` вызывается из worker-потока на каждую строку вывода
  (stdout и stderr объединены).
- `on_done(rc: int)` вызывается из worker-потока по завершении.
  rc == 0 — успех; rc < 0 — ошибка запуска/чтения; иначе — код процесса.
- JobHandle.is_alive() возвращает False сразу после on_done (гарантия
  порядка: on_done -> is_alive() == False).
- JobHandle.cancel() работает и сразу после run_process: Popen выполняется
  синхронно в run_process, proc_holder заполнен до возврата.

Декодирование вывода процесса выполняется с errors='replace' — это
вывод внешнего процесса, не файловый I/O; договорённость про побайтовый
I/O относится к чтению/записи файлов и здесь не нарушается.

Чтение stdout:
- Popen запускается синхронно (быстро, не блокирует).
- Поток-читатель крутит readline(); на Windows readline() на pipe может
  вернуть '' без EOF при живом процессе — в этом случае делаем короткий
  sleep(0.01), чтобы не крутить busy-loop.
- cancel() делает terminate() + close(stdout); readline() бросает
  ValueError или возвращает '' — worker выходит через finally,
  гарантируя on_done(rc) и _done_event.set().
"""

import os
import subprocess
import threading
import time


class JobHandle:
    """Управление фоновым процессом, запущенным через run_process."""

    def __init__(self, thread, proc_holder, done_event):
        """Сохранить поток, контейнер процесса и событие завершения."""
        self._thread = thread
        self._proc_holder = proc_holder
        self._done_event = done_event

    def is_alive(self):
        """Вернуть True, пока worker не завершился (on_done ещё не вызван)."""
        return not self._done_event.is_set()

    def cancel(self):
        """Best-effort завершить процесс (terminate + close stdout)."""
        proc = self._proc_holder.get('proc')
        if proc is None:
            return
        try:
            if proc.poll() is None:
                proc.terminate()
        except Exception:
            pass
        try:
            if proc.stdout is not None:
                proc.stdout.close()
        except Exception:
            pass


def _build_env():
    """Собрать окружение с UTF-8 для дочернего процесса."""
    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONUTF8'] = '1'
    return env


def _strip_eol(line):
    """Убрать завершающие \\r и \\n из строки."""
    if line.endswith('\n'):
        line = line[:-1]
    if line.endswith('\r'):
        line = line[:-1]
    return line


def run_process(root, argv, on_line, on_done, timeout=None):
    """Запустить argv в cwd=root в фоне, построчно отдавая вывод.

    root     — рабочая директория (str или Path).
    argv     — список аргументов (первый — исполняемый файл).
    on_line  — callable(str), вызывается на каждую строку вывода.
    on_done  — callable(int), вызывается по завершении (rc).
    timeout  — секунды; при превышении процесс terminate и rc = -1.

    Возвращает JobHandle. Popen выполняется синхронно, поэтому cancel()
    сразу после возврата уже видит процесс.
    """
    proc_holder = {}
    done_event = threading.Event()

    # Popen синхронно: быстро, не блокирует. Гарантирует, что proc_holder
    # заполнен к моменту возврата run_process (иначе cancel() сразу после
    # возврата видит пустой holder — гонка старта).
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
    except FileNotFoundError as e:
        try:
            on_line('ОШИБКА ЗАПУСКА: файл не найден: {}'.format(e))
        except Exception:
            pass
        try:
            on_done(-1)
        except Exception:
            pass
        done_event.set()
        return JobHandle(thread=None, proc_holder={}, done_event=done_event)
    except Exception as e:
        try:
            on_line('ОШИБКА ЗАПУСКА: {}'.format(e))
        except Exception:
            pass
        try:
            on_done(-1)
        except Exception:
            pass
        done_event.set()
        return JobHandle(thread=None, proc_holder={}, done_event=done_event)

    proc_holder['proc'] = proc

    def worker():
        rc = -1
        timer = None
        stdout_closed = False
        try:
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

            while True:
                try:
                    line = proc.stdout.readline()
                except ValueError:
                    stdout_closed = True
                    break
                if not line:
                    if proc.poll() is not None:
                        break
                    # Windows: readline() может вернуть '' без EOF при
                    # живом процессе — не крутим busy-loop.
                    time.sleep(0.01)
                    continue
                text = _strip_eol(line)
                try:
                    on_line(text)
                except Exception:
                    pass

            polled = proc.poll()
            if polled is not None:
                rc = polled
            elif stdout_closed:
                rc = -1
            else:
                rc = proc.wait()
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
            try:
                if proc.stdout is not None and not stdout_closed:
                    proc.stdout.close()
            except Exception:
                pass
            if proc.poll() is None:
                try:
                    proc.terminate()
                except Exception:
                    pass
            # Порядок гарантирован: сначала on_done, потом флаг done.
            try:
                on_done(rc)
            except Exception:
                pass
            done_event.set()

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    return JobHandle(thread=thread, proc_holder=proc_holder, done_event=done_event)