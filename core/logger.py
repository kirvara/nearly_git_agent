# core/logger.py
"""Журнал сессий NearlyGitAgent.

Модуль не зависит от tkinter. Отвечает за:
- путь к журналу (get_logs_dir, journal_path)
- запись событий в файл (append_event), формат JSONL
- время последнего архива проекта (latest_archive_mtime)
- старт сессии (start_session): uuid, признак перезапуска
  по паузе session_resume_gap_min
- закрытие сессии (close_session)

Формат события: одна строка JSON в файле sessions.jsonl.
Ключи: ts, op, severity, result, detail.
Время — локальное, ISO 8601 со смещением (например +06:00).

Использование:

    from core import logger as session_logger
    rec = session_logger.start_session()
    ...
    session_logger.close_session(rec['detail']['session_id'])
"""

import json
import os
import time
import uuid
from datetime import datetime

from core import settings as app_settings

# Имя файла журнала внутри папки логов
JOURNAL_FILE = 'sessions.jsonl'

# Префиксы имён архивов NGA
ARCHIVE_PREFIXES = ('full-', 'delta-')


def _project_root(root):
    """Корень проекта: заданный, от настроек или папка NGA."""
    if root is None:
        root = app_settings.get_default_root()
    if root is None:
        # core/logger.py → на уровень выше = корень проекта (NGA)
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return str(root)


def now_iso():
    """Текущее время в ISO 8601 с локальным смещением."""
    return datetime.now().astimezone().isoformat(timespec='seconds')


def _parse_iso(value):
    """ISO-строку в timestamp; None при ошибке."""
    try:
        return datetime.fromisoformat(value).timestamp()
    except (TypeError, ValueError):
        return None


def archive_type_of(name):
    """Тип архива по имени файла: 'full' | 'delta' | None."""
    if name.startswith('full-'):
        return 'full'
    if name.startswith('delta-'):
        return 'delta'
    return None


def get_logs_dir(root=None):
    """Путь к папке журнала сессий (без создания).

    Имя папки берётся из настройки logs_dir_name.
    """
    dir_name = app_settings.load_settings().get('logs_dir_name', '.nga_logs')
    return os.path.join(_project_root(root), dir_name)


def journal_path(root=None):
    """Путь к файлу журнала sessions.jsonl."""
    return os.path.join(get_logs_dir(root), JOURNAL_FILE)


def latest_archive_mtime(root=None):
    """Время последнего архива проекта (mtime, секунды).

    Учитываются файлы *.zip в archives/ с префиксом full- или
    delta-. Возвращает None, если архивов нет или папка
    недоступна.
    """
    archives_dir = os.path.join(_project_root(root), 'archives')
    if not os.path.isdir(archives_dir):
        return None
    latest = None
    try:
        for name in os.listdir(archives_dir):
            if not name.endswith('.zip'):
                continue
            if not name.startswith(ARCHIVE_PREFIXES):
                continue
            mtime = os.path.getmtime(os.path.join(archives_dir, name))
            if latest is None or mtime > latest:
                latest = mtime
    except OSError as e:
        print(f'Журнал сессий: не удалось прочитать archives/: {e}')
        return None
    return latest


def append_event(op, severity='info', result='ok', detail=None, path=None):
    """Дописать одно событие в журнал (JSONL, одна строка).

    Возвращает dict события или None при ошибке записи.
    """
    if path is None:
        path = journal_path()
    event = {
        'ts': now_iso(),
        'op': op,
        'severity': severity,
        'result': result,
        'detail': detail if detail is not None else {},
    }
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(event, ensure_ascii=False) + '\n')
    except OSError as e:
        print(f'Журнал сессий: не удалось записать событие: {e}')
        return None
    return event


def read_events(path=None):
    """Прочитать журнал целиком в список dict.

    Битые строки пропускаются. Возвращает пустой список,
    если файла нет или он не читается.
    """
    if path is None:
        path = journal_path()
    events = []
    try:
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(event, dict):
                    events.append(event)
    except OSError:
        return []
    return events


def read_last_session(path=None):
    """Последнее событие сессии в журнале (с конца файла).

    Ищет запись session_close или session_start. Возвращает
    dict события или None (нет файла, пусто, нет таких записей).
    """
    if path is None:
        path = journal_path()
    events = read_events(path)
    for event in reversed(events):
        if event.get('op') in ('session_close', 'session_start'):
            return event
    return None


def start_session(root=None):
    """Начать сессию: записать событие session_start.

    Сравнивает ts последнего session_close с текущим временем:
    пауза не больше session_resume_gap_min → перезапуск
    (resumed=True), иначе новая сессия.
    Возвращает dict события или None при ошибке записи.
    """
    path = journal_path(root)
    last = read_last_session(path)
    now = time.time()
    resumed = False
    gap_min = None
    prev_end = None
    if last is not None and last.get('op') == 'session_close':
        prev_end = _parse_iso(last.get('ts'))
        if prev_end is not None:
            gap_min = round((now - prev_end) / 60.0, 1)
            limit = app_settings.load_settings().get(
                'session_resume_gap_min', 10)
            resumed = gap_min <= limit
    detail = {
        'session_id': str(uuid.uuid4()),
        'resumed': resumed,
        'prev_end': last.get('ts') if last else None,
        'gap_min': gap_min,
        'archive_mtime': latest_archive_mtime(root),
    }
    return append_event('session_start', detail=detail, path=path)


def close_session(session_id=None, root=None):
    """Закрыть сессию: записать событие session_close."""
    detail = {'session_id': session_id}
    return append_event('session_close', detail=detail,
                        path=journal_path(root))
