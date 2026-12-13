# core/settings.py
"""Работа с настройками NearlyGitAgent.

Модуль не зависит от tkinter. Отвечает за:
- значения по умолчанию (DEFAULT_SETTINGS)
- загрузку настроек из файла (load_settings)
- сохранение настроек в файл (save_settings)
- проверку/восстановление файла при запуске (ensure_settings_file)

2026-10-17: save_settings пишет атомарно (временный файл + os.replace),
чтобы не было окна, когда settings.json недописан. load_settings
и ensure_settings_file различают «нет файла» / «битый JSON» /
«валидный JSON, но не объект» / «прочее».

Использование:

    from core import settings as app_settings
    data = app_settings.ensure_settings_file()   # гарантирует файл
    value = data.get('confirm_before_commit', False)
    data['confirm_before_commit'] = True
    app_settings.save_settings(data)
"""

import json
import os
import tempfile

# Корень проекта по умолчанию для путей настроек.
# None — вычисляется от расположения core/settings.py (папка NGA).
# GUI выставляет его в agent.cwd, чтобы настройки жили в проекте.
_DEFAULT_ROOT = None


def set_default_root(root):
    """Задать корень проекта для get_settings_path(None).

    GUI зовёт при старте с agent.cwd — настройки на проект,
    а не глобальные NGA.
    """
    global _DEFAULT_ROOT
    _DEFAULT_ROOT = str(root) if root else None


def get_default_root():
    """Текущий корень по умолчанию (None — папка NGA)."""
    return _DEFAULT_ROOT

# Значения по умолчанию
DEFAULT_SETTINGS = {
    # --- Коммит ---
    'confirm_before_commit': False,
    'tests_before_commit': False,
    'tests_before_dangerous': True,
    'suggest_commit_after_tests': True,
    'git_status_check': True,
    'syntax_check_mode': 'full',
    'validate_commit_form': True,
    'commit_body_required': True,

    # --- Уведомления ---
    'notify_statusbar': True,
    'notify_messagebox': True,

    # --- Архив ---
    'archive_enabled': True,
    'archive_interval_minutes': 60,
    'archive_snooze_minutes': 15,
    'archive_on_close': True,
    'archive_on_close_ask': True,
    'archive_format': 'zip',
    'archive_include_ignored': False,
    'archive_prune_enabled': False,
    'archive_prune_keep': 20,

    # --- Облако ---
    'cloud_enabled': False,
    'cloud_dir': r'C:\Users\W\Yandex.Disk',

    # --- Журнал неудачных попыток ---
    'journal_max_entries': 20,

    # --- Файлы ---
    'files_show_hidden': False,
    'files_expand_level': 1,

    # --- Редактор ---
    'editor_read_only': False,
    'console_clear_before_show': True,

    # --- Линтер ---
    'linter_mode': 'simple',  # 'strict' | 'soft' | 'simple'

    # --- Логгер сессий ---
    # Пауза (минуты) между закрытием и следующим запуском NGA,
    # в пределах которой закрытие считается перезапуском,
    # а сессия — продолжением прежней.
    'session_resume_gap_min': 10,
    # Имя папки (внутри корня проекта), куда пишется журнал сессий.
    # Исключена в .gitignore.
    'logs_dir_name': '.nga_logs',

    # --- Служебное (в UI не показывать) ---
    'last_archive_time': 0,
}


# Ключи, которые не показываются в UI (служебные)
SERVICE_KEYS = {'last_archive_time'}


def get_settings_path(root=None):
    """
    Путь к файлу settings.json.

    Параметры:
    - root: путь к корню проекта. Если None — берётся _DEFAULT_ROOT
      (если задан), иначе корень NGA (на уровень выше core/).

    Возвращает:
    - абсолютный путь к файлу settings.json
    """
    if root is None:
        root = _DEFAULT_ROOT
        if root is None:
            # core/settings.py → на уровень выше = корень проекта (NGA)
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(str(root), 'settings.json')

def load_settings(path=None):
    """
    Загрузить настройки из файла.

    Если файла нет — возвращает копию DEFAULT_SETTINGS.
    Если файл битый — печатает ошибку и возвращает DEFAULT_SETTINGS.
    Отсутствующие в файле ключи добираются из DEFAULT_SETTINGS.
    Лишние ключи сохраняются как есть.

    Возвращает:
    - dict с настройками
    """
    if path is None:
        path = get_settings_path()

    result = dict(DEFAULT_SETTINGS)

    if not os.path.exists(path):
        return result

    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, dict):
            result.update(data)
        else:
            print(f'Настройки: JSON не является объектом ({path})')
    except json.JSONDecodeError as e:
        print(f'Настройки: файл повреждён (битый JSON): {e}')
    except OSError as e:
        print(f'Настройки: не удалось прочитать файл: {e}')

    return result


def save_settings(data, path=None):
    """
    Сохранить настройки в файл атомарно.

    Пишем во временный файл в той же папке, затем os.replace —
    атомарная замена. Так не бывает окна, когда settings.json
    недописан (важно для параллельного чтения и для падений).

    Возвращает:
    - True при успехе
    - False при ошибке
    """
    if path is None:
        path = get_settings_path()

    dirpath = os.path.dirname(path) or '.'
    try:
        # Временный файл в той же директории — os.replace атомарен
        fd, tmp_path = tempfile.mkstemp(
            prefix='.settings_',
            suffix='.tmp',
            dir=dirpath,
        )
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, path)
        except Exception:
            # Прибрать временный файл, если что-то пошло не так
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
            raise
        return True
    except Exception as e:
        print(f'Ошибка сохранения настроек: {e}')
        return False


def ensure_settings_file(path=None):
    """
    Проверить наличие и целостность файла настроек.

    - Файла нет                 → создать с DEFAULT_SETTINGS, restored=True.
    - Файл битый (JSON)         → восстановить DEFAULT_SETTINGS, restored=True.
    - Файл — валидный JSON,
      но не объект (список,
      строка, число)            → восстановить DEFAULT_SETTINGS, restored=True.
    - Файл валидный (объект)    → дописать недостающие ключи (только если их
                                  реально не хватало), restored=False.

    Валидный файл с полным набором ключей НЕ перезаписывается:
    нет смысла дёргать диск и создавать окно для параллельного чтения.

    Возвращает:
    - (data, restored) — кортеж:
      - data: dict с настройками (загруженные или по умолчанию)
      - restored: True, если файл был создан заново (отсутствовал/битый);
                  False, если файл был в порядке.
    """
    if path is None:
        path = get_settings_path()

    # Файла нет — создаём
    if not os.path.exists(path):
        data = dict(DEFAULT_SETTINGS)
        save_settings(data, path)
        return data, True

    # Файл есть — пробуем прочитать
    try:
        with open(path, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            raise ValueError('JSON не является объектом')

        data = dict(DEFAULT_SETTINGS)
        data.update(raw)

        # Перезаписываем только если ключей реально не хватает
        missing = [k for k in DEFAULT_SETTINGS if k not in raw]
        if missing:
            save_settings(data, path)

        return data, False

    except json.JSONDecodeError as e:
        print(f'Файл настроек повреждён (битый JSON), восстанавливаю: {e}')
        data = dict(DEFAULT_SETTINGS)
        save_settings(data, path)
        return data, True
    except ValueError as e:
        # Валидный JSON, но не объект (список, строка, число) —
        # тоже считаем повреждением, восстанавливаю.
        print(f'Файл настроек не является объектом, восстанавливаю: {e}')
        data = dict(DEFAULT_SETTINGS)
        save_settings(data, path)
        return data, True
    except OSError as e:
        print(f'Файл настроек не читается, восстанавливаю: {e}')
        data = dict(DEFAULT_SETTINGS)
        save_settings(data, path)
        return data, True


def get_linter_mode() -> str:
    """Вернуть режим линтера из настроек (strict/soft/simple).

    Если в настройках некорректное значение — возвращает 'simple'.
    """
    settings = load_settings()
    mode = settings.get('linter_mode', 'simple')
    if mode not in ('strict', 'soft', 'simple'):
        return 'simple'
    return mode


def is_commit_body_required() -> bool:
    """Требуется ли непустое тело коммита (профиль пользователя).

    Ступень обучения: по умолчанию включено, снимается профилем.
    Барьер в git_commit читает настройку сам при каждом вызове —
    снятие галочки действует сразу на все пути без перезапуска.
    """
    settings = load_settings()
    return bool(settings.get('commit_body_required', True))
