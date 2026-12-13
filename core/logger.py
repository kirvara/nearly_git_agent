"""Журнал сессий NGA.

JSONL-журнал событий в папке .nga_logs (имя из настроек) внутри
корня проекта. Папка исключена в .gitignore, в коммиты и Хранилище
не попадает.

Отвечает за:
- append_event() — дописать событие (ошибка ФС → None, без падений)
- read_events() — прочитать события (битые строки пропускаются)
- read_last_session() — последнее событие сессии (start/close)
- start_session() — открыть сессию (перекурок/пауза, свежесть архива)
- close_session() — закрыть сессию
- session_marker() — человекочитаемый маркер сессии
- latest_archive_mtime() — mtime самого свежего архива
- format_events_human() — человекочитаемый рендер журнала
- get_logs_dir() / journal_path() — пути

Событие — строка JSON с ключами:
    ts, op, severity, result, detail
ts — локальное ISO-время с смещением (секунды).
"""

import json
import os
import uuid
from datetime import datetime

from core import settings as app_settings

# Имя файла журнала внутри папки логов
JOURNAL_FILE = 'sessions.jsonl'

# Операции, считающиеся событиями сессии (для read_last_session)
_SESSION_OPS = ('session_start', 'session_close')

# Человекочитаемые названия операций для format_events_human()
OP_LABELS = {
    'session_start': 'старт сессии',
    'session_close': 'закрытие сессии',
    'barrier_run_start': 'барьер: старт прогона',
    'barrier_run_end': 'барьер: завершение прогона',
    'barrier_skip_stamp': 'барьер: пропуск по штампу',
    'barrier_skip_other': 'барьер: пропуск',
}

# Префиксы имён архивов, считающихся вехами восстановления
_ARCHIVE_PREFIXES = ('full-', 'delta-')

# Сколько символов session_id попадает в маркер
MARKER_ID_LEN = 8


def _nga_root():
    """Корень по умолчанию: из настроек или папка NGA."""
    root = app_settings.get_default_root()
    if root is None:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return root


def _current_settings():
    """Актуальные настройки; при любом сбое — значения по умолчанию."""
    try:
        return app_settings.load_settings()
    except Exception:
        return dict(app_settings.DEFAULT_SETTINGS)


def get_logs_dir(root=None):
    """Папка журналов внутри корня проекта (имя — из настроек)."""
    if root is None:
        root = _nga_root()
    name = _current_settings().get('logs_dir_name', '.nga_logs')
    return os.path.join(str(root), str(name))


def journal_path(root=None):
    """Полный путь к файлу журнала."""
    return os.path.join(get_logs_dir(root), JOURNAL_FILE)


def _now_ts():
    """Текущее время: ISO с локальным смещением, до секунд."""
    return datetime.now().astimezone().isoformat(timespec='seconds')


def append_event(op, detail=None, path=None,
                 severity='info', result='ok', ts=None):
    """Дописать событие в журнал (JSONL).

    Папка создаётся лениво при первой записи. Ошибка файловой
    системы (нет папки-родителя, путь занят файлом и т.п.) —
    не исключение: возвращается None.

    ts — готовое ISO-время события; None → текущее время.
    Параметр добавлен на этапе B: маркер сессии строится от того
    же ts, что и само событие, без рассинхрона на границе секунд.

    Возвращает:
    - dict записанного события при успехе
    - None при ошибке записи
    """
    event = {
        'ts': ts if ts else _now_ts(),
        'op': op,
        'severity': severity,
        'result': result,
        'detail': detail if detail is not None else {},
    }
    if path is None:
        path = journal_path(None)
    try:
        dirpath = os.path.dirname(path)
        if dirpath:
            os.makedirs(dirpath, exist_ok=True)
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(event, ensure_ascii=False) + '\n')
    except OSError:
        return None
    return event


def read_events(path=None):
    """Прочитать события журнала.

    Устойчиво к неприятностям: нет файла, на месте файла — папка,
    битые строки — всё это даёт пропуски, а не падения.
    Строки, не являющиеся JSON-объектами, пропускаются.

    Возвращает:
    - список событий (dict)
    """
    if path is None:
        path = journal_path(None)
    events = []
    try:
        with open(path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except OSError:
        return events
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except (json.JSONDecodeError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        events.append(data)
    return events


def read_last_session(path=None):
    """Последнее событие сессии (start/close) в журнале или None."""
    last = None
    for event in read_events(path):
        if event.get('op') in _SESSION_OPS:
            last = event
    return last


def latest_archive_mtime(root=None):
    """mtime самого свежего архива (full-*/delta-*.zip) или None.

    Учитываются только архивы NGA: посторонние zip и прочие файлы
    в папке archives вехами не считаются.
    """
    if root is None:
        root = _nga_root()
    archives = os.path.join(str(root), 'archives')
    if not os.path.isdir(archives):
        return None
    try:
        names = os.listdir(archives)
    except OSError:
        return None
    newest = None
    for name in names:
        if not name.endswith('.zip'):
            continue
        if not name.startswith(_ARCHIVE_PREFIXES):
            continue
        try:
            mtime = os.path.getmtime(os.path.join(archives, name))
        except OSError:
            continue
        if newest is None or mtime > newest:
            newest = mtime
    if newest is None:
        return None
    return int(newest)


def _minutes_since(ts):
    """Минуты от момента ts до текущего времени (округление 0.1)."""
    try:
        dt = datetime.fromisoformat(ts)
        now = datetime.now().astimezone()
        if dt.tzinfo is None:
            dt = dt.astimezone()
        return round((now - dt).total_seconds() / 60.0, 1)
    except (TypeError, ValueError):
        return None


def start_session(root=None, path=None):
    """Начать сессию: событие session_start в журнал.

    detail:
    - session_id — uuid4, новый на каждую сессию
    - marker — человекочитаемый маркер (см. session_marker)
    - resumed — True, если предыдущая сессия закрыта с паузой
      не больше session_resume_gap_min (настройка)
    - prev_end — ts последнего события сессии или None
    - gap_min — пауза в минутах (округление 0.1) или None;
      None и при пустом журнале, и при повисшем session_start
      (жёсткий рестарт — паузу не считаем)
    - archive_mtime — mtime свежего архива или None

    Возвращает:
    - dict записанного события при успехе
    - None при ошибке записи
    """
    if root is None:
        root = _nga_root()
    if path is None:
        path = journal_path(root)
    last = read_last_session(path)
    prev_end = last.get('ts') if last else None
    gap_min = None
    resumed = False
    if last is not None and last.get('op') == 'session_close':
        gap_min = _minutes_since(prev_end)
        try:
            limit = float(_current_settings().get(
                'session_resume_gap_min', 10))
        except (TypeError, ValueError):
            limit = 10.0
        resumed = gap_min is not None and gap_min <= limit
    ts = _now_ts()
    session_id = str(uuid.uuid4())
    detail = {
        'session_id': session_id,
        'marker': session_marker(session_id, ts),
        'resumed': resumed,
        'prev_end': prev_end,
        'gap_min': gap_min,
        'archive_mtime': latest_archive_mtime(root),
    }
    return append_event('session_start', detail=detail, path=path,
                        ts=ts)


def close_session(session_id, root=None, path=None):
    """Закрыть сессию: событие session_close в журнал.

    session_id — id сессии из start_session (может быть None).
    Повторный вызов не запрещён: в журнале появляются два close.
    detail несёт session_id и человекочитаемый маркер.

    Возвращает:
    - dict записанного события при успехе
    - None при ошибке записи
    """
    if path is None:
        path = journal_path(root)
    ts = _now_ts()
    detail = {
        'session_id': session_id,
        'marker': session_marker(session_id, ts),
    }
    return append_event('session_close', detail=detail, path=path,
                        ts=ts)


def session_marker(session_id, ts):
    """Человекочитаемый маркер сессии.

    Формат: 'сессия ab12cd34 от 2026-12-13'. В маркер идут первые
    MARKER_ID_LEN символов session_id (uuid4 — hex) и локальная
    дата из ts. Нечитаемое заменяется на '?', исключений не бросает.
    """
    sid = str(session_id) if session_id else '????????'
    short = sid[:MARKER_ID_LEN].strip() or '????????'
    try:
        dt = datetime.fromisoformat(ts) if ts else None
    except (TypeError, ValueError):
        dt = None
    date_str = dt.strftime('%Y-%m-%d') if dt else '????-??-??'
    return f'сессия {short} от {date_str}'


def _human_ts(ts):
    """ISO-время → 'ГГГГ-ММ-ДД ЧЧ:ММ:СС'; нечитаемое — как есть."""
    try:
        dt = datetime.fromisoformat(ts)
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except (TypeError, ValueError):
        return str(ts)


def _human_detail(detail):
    """detail → строка: словарь как 'k=v', прочее — как есть."""
    if isinstance(detail, dict):
        if not detail:
            return '-'
        return ', '.join(f'{k}={v}' for k, v in detail.items())
    if detail is None:
        return '-'
    return str(detail)


def format_events_human(events):
    """Человекочитаемый рендер событий журнала.

    Строка события: время  операция  [важность/результат]  детали.
    Незнакомые операции печатаются как есть. detail — словарём
    (k=v через запятую) или строкой как есть.
    """
    if not events:
        return ''
    lines = []
    for event in events:
        ts = _human_ts(event.get('ts'))
        op = event.get('op', '?')
        label = OP_LABELS.get(op, op)
        severity = event.get('severity', '?')
        result = event.get('result', '?')
        detail = _human_detail(event.get('detail'))
        lines.append(f'{ts}  {label}  [{severity}/{result}]  {detail}')
    return '\n'.join(lines)