# -*- coding: utf-8 -*-
"""Работа с настройками NearlyGitAgent.

Модуль не зависит от tkinter. Отвечает за:
- значения по умолчанию (DEFAULT_SETTINGS)
- загрузку настроек из файла (load_settings)
- сохранение настроек в файл (save_settings)
- проверку/восстановление файла при запуске (ensure_settings_file)

Использование:

    from core import settings as app_settings
    data = app_settings.ensure_settings_file()   # гарантирует файл
    value = data.get('confirm_before_commit', False)
    data['confirm_before_commit'] = True
    app_settings.save_settings(data)
"""

import json
import os


# Значения по умолчанию
DEFAULT_SETTINGS = {
    # --- Коммит ---
    'confirm_before_commit': False,
    'tests_before_commit': False,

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

    # --- Служебное (в UI не показывать) ---
    'last_archive_time': 0,
}


# Ключи, которые не показываются в UI (служебные)
SERVICE_KEYS = {'last_archive_time'}


def get_settings_path(root=None):
    """
    Путь к файлу settings.json.

    Параметры:
    - root: путь к корню проекта. Если None — определяется автоматически
      (на уровень выше пакета core/).

    Возвращает:
    - абсолютный путь к файлу settings.json
    """
    if root is None:
        # core/settings.py → на уровень выше = корень проекта
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, 'settings.json')


def load_settings(path=None):
    """
    Загрузить настройки из файла.

    Если файла нет, или он не читается, или битый JSON —
    возвращает копию DEFAULT_SETTINGS.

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
    except Exception as e:
        print(f'Ошибка загрузки настроек: {e}')

    return result


def save_settings(data, path=None):
    """
    Сохранить настройки в файл.

    Возвращает:
    - True при успехе
    - False при ошибке
    """
    if path is None:
        path = get_settings_path()

    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f'Ошибка сохранения настроек: {e}')
        return False


def ensure_settings_file(path=None):
    """
    Проверить наличие и целостность файла настроек.

    Если файла нет, или он не читается, или битый —
    создаёт файл со значениями DEFAULT_SETTINGS.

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
        # Перезапишем — на случай, если не хватало ключей
        save_settings(data, path)
        return data, False

    except Exception as e:
        print(f'Файл настроек повреждён, восстанавливаю: {e}')
        data = dict(DEFAULT_SETTINGS)
        save_settings(data, path)
        return data, True