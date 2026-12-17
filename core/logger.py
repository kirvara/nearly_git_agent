# core/logger.py
"""Журнал сессий NGA.

JSONL-журнал событий в папке .nga_logs (имя из настроек) внутри
корня проекта. Папка исключена в .gitignore, в коммиты и Хранилище
не попадает.

Модель сессий: сессия открывается при старте программы и закрывается
НЕ при выходе, а при следующем запуске. Если пауза между выходом и
новым запуском не больше session_resume_gap_min (настройка), это
считается перезапуском (session_resume) и сессия продолжается.
Если пауза больше — повисшая сессия закрывается задним числом
(ts = момент её последнего события, result: assumed), затем
открывается новая.

Отвечает за:
- append_event() — дописать событие (ошибка ФС → None, без падений)
- read_events() — прочитать события (битые строки пропускаются)
- read_last_session() — последнее событие сессии (start/resume/close)
- start_session() — открыть сессию (перезапуск, ретро-закрытие)
- close_session() — закрыть сессию вручную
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
_SESSION_OPS = ('session_start', 'session_resume', 'session_close')

# Человекочитаемые названия операций для format_events_human()
OP_LABELS = {
    'session_start': 'старт сессии',
    'session_resume': 'перезапуск сессии',
    'session_close': 'закрытие сессии',
    'barrier_run_start': 'барьер: старт прогона',
    'barrier_run_end': 'барьер: завершение прогона',
    'barrier_skip_stamp': 'барьер: пропуск по штампу',
    'barrier_skip_other': 'барьер: пропуск',
    'archive_run': 'архивация',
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

    ts — готовое ISO-время события; None → текущее время. Задним
    числом пишутся ретро-закрытия повисших сессий.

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
    """Последнее событие сессии (start/resume/close) или None."""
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


def _parse_ts(ts):
    """ISO-время → datetime; нечитаемое → None. Наивное → локальное."""
    try:
        dt = datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt


def _minutes_between(ts_a, ts_b):
    """Минуты от ts_a до ts_b (округление 0.1); нечитаемое → None."""
    dt_a = _parse_ts(ts_a)
    dt_b = _parse_ts(ts_b)
    if dt_a is None or dt_b is None:
        return None
    return round((dt_b - dt_a).total_seconds() / 60.0, 1)


def _minutes_since(ts):
    """Минуты от момента ts до текущего времени (округление 0.1)."""
    return _minutes_between(ts, _now_ts())


def _resume_limit():
    """Порог перезапуска в минутах из настроек (по умолчанию 10)."""
    try:
        return float(_current_settings().get('session_resume_gap_min',
                                             10))
    except (TypeError, ValueError):
        return 10.0


def _last_activity_ts(events, since):
    """ts последнего события с момента since (включительно).

    Учитываются все события журнала, включая барьерные: активность
    сессии — это любая запись. Нечитаемые ts пропускаются.
    """
    start_dt = _parse_ts(since)
    last_ts = None
    for event in events:
        ts = event.get('ts')
        dt = _parse_ts(ts)
        if dt is None:
            continue
        if start_dt is not None and dt < start_dt:
            continue
        last_ts = ts
    return last_ts


def _session_detail(event):
    """detail события-сессии как словарь; иначе пустой словарь."""
    detail = event.get('detail')
    if isinstance(detail, dict):
        return detail
    return {}


def _handle_hanging_start(events, last, path):
    """Разобрать повисший session_start перед новым стартом.

    Если пауза от последнего события повисшей сессии не больше
    порога — писать session_resume с тем же session_id и маркером
    (сессия продолжается). Иначе — ретро-закрытие задним числом:
    ts = момент последнего события сессии, result: assumed,
    closed_by: next_start.

    Возвращает:
    - dict события session_resume при перезапуске
    - dict события session_close при ретро-закрытии
      (None только если запись не удалась)
    """
    detail = _session_detail(last)
    session_id = detail.get('session_id')
    marker = detail.get('marker')
    if not marker:
        marker = session_marker(session_id, last.get('ts'))
    end_ts = _last_activity_ts(events, since=last.get('ts'))
    gap_min = _minutes_between(end_ts, _now_ts())
    if gap_min is not None and gap_min <= _resume_limit():
        return append_event('session_resume', detail={
            'session_id': session_id,
            'marker': marker,
            'gap_min': gap_min,
        }, path=path)
    close_ts = end_ts if end_ts else last.get('ts')
    if not close_ts:
        close_ts = _now_ts()
    return append_event('session_close', severity='info',
                        result='assumed',
                        detail={
                            'session_id': session_id,
                            'marker': marker,
                            'closed_by': 'next_start',
                        }, path=path, ts=close_ts)



def start_session(root=None, path=None):
    """Начать сессию: событие session_start или session_resume.

    Логика:
    - последнее событие сессии — session_start (сессия повисла,
      выхода не было): пауза от последнего события этой сессии
      не больше session_resume_gap_min → session_resume с тем же
      session_id; больше порога или пауза нечитаема → ретро-закрытие
      задним числом (result: assumed) и новая сессия;
    - последнее событие — session_close или журнал пуст → обычный
      старт новой сессии.

    detail при старте:
    - session_id — uuid4, новый на каждую сессию
    - marker — человекочитаемый маркер; дата в маркере — дата
      рождения сессии, при перезапусках не пересчитывается
    - prev_end — ts закрытия предыдущей сессии или None
    - gap_min — пауза от закрытия в минутах (округление 0.1)
      или None
    - archive_mtime — mtime свежего архива или None

    Поле resumed убрано: перезапуск теперь отдельная операция
    session_resume, а не флаг в session_start.

    Возвращает:
    - dict записанного события при успехе
    - None при ошибке записи
    """
    if root is None:
        root = _nga_root()
    if path is None:
        path = journal_path(root)
    events = read_events(path)
    last = None
    for event in events:
        if event.get('op') in _SESSION_OPS:
            last = event
    if last is not None and last.get('op') in ('session_start', 'session_resume'):
        resolved = _handle_hanging_start(events, last, path)
        if resolved is not None and \
                resolved.get('op') == 'session_resume':
            return resolved
        last = resolved


    prev_end = None
    gap_min = None
    if last is not None and last.get('op') == 'session_close':
        prev_end = last.get('ts')
        gap_min = _minutes_since(prev_end)
    ts = _now_ts()
    session_id = str(uuid.uuid4())
    detail = {
        'session_id': session_id,
        'marker': session_marker(session_id, ts),
        'prev_end': prev_end,
        'gap_min': gap_min,
        'archive_mtime': latest_archive_mtime(root),
    }
    return append_event('session_start', detail=detail, path=path,
                        ts=ts)


def _find_session_marker(events, session_id):
    """Маркер сессии из последнего события-сессии с этим id.

    Дата рождения сессии не пересчитывается: маркер берётся
    готовым из журнала. Сессия не найдена → None (вызывающий
    строит маркер сам).
    """
    if session_id is None:
        return None
    marker = None
    for event in events:
        if event.get('op') not in _SESSION_OPS:
            continue
        detail = _session_detail(event)
        if detail.get('session_id') == session_id:
            marker = detail.get('marker') or marker
    return marker


def close_session(session_id, root=None, path=None, ts=None,
                  result='ok'):
    """Закрыть сессию вручную.

    При выходе из программы закрытие НЕ пишется: сессия остаётся
    повисшей, и её судьбу решает следующий запуск (см. start_session).
    Эта функция остаётся для ручного закрытия и тестов.

    session_id — id закрываемой сессии (может быть None).
    ts — момент закрытия задним числом (None → текущее время).
    result — 'ok' для честного закрытия; 'assumed' для
    ретро-закрытия.

    detail несёт session_id и человекочитаемый маркер. Маркер
    берётся из последнего события этой сессии в журнале (дата
    рождения сессии заморожена); если сессия в журнале не найдена —
    строится от ts.
    Возвращает:
    - dict записанного события при успехе
    - None при ошибке записи
    """
    if path is None:
        path = journal_path(root)
    marker = _find_session_marker(read_events(path), session_id)
    ts = ts if ts else _now_ts()
    if not marker:
        marker = session_marker(session_id, ts)
    detail = {
        'session_id': session_id,
        'marker': marker,
    }
    return append_event('session_close', detail=detail, path=path,
                        ts=ts, result=result)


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
