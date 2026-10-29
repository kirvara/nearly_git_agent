# -*- coding: utf-8 -*-
"""Пакет tests. Изоляция от реального settings.json.

2026-10-17. На время прогона тестов подменяем get_settings_path
в core.settings на временную папку. Так тесты, которые вызывают
save_settings / load_settings / ensure_settings_file БЕЗ явного
path=, пишут не в settings.json проекта, а во временный файл.

Причина: ensure_settings_file раньше перезаписывал settings.json
при каждом вызове, и параллельное чтение ловило недописанный файл
→ «Файл настроек повреждён» → ложный сброс к DEFAULT_SETTINGS.

Реальный settings.json проекта тестами не трогается.
"""

import atexit
import os
import shutil
import tempfile

from core import settings as _app_settings


# Временная папка на весь прогон тестов
_TESTS_TMPDIR = tempfile.mkdtemp(prefix='nga_tests_settings_')
_TESTS_SETTINGS_PATH = os.path.join(_TESTS_TMPDIR, 'settings.json')

# Оригинальная функция — на случай, если кому-то понадобится
_original_get_settings_path = _app_settings.get_settings_path


def _isolated_get_settings_path(root=None):
    """Путь к settings.json, изолированный от проекта.

    Если root передан явно — уважаем его (тесты, которые проверяют
    get_settings_path(root=...) как раз это и делают).
    Если root=None — возвращаем путь во временной папке.
    """
    if root is not None:
        return _original_get_settings_path(root)
    return _TESTS_SETTINGS_PATH


# Подмена на уровне модуля core.settings
_app_settings.get_settings_path = _isolated_get_settings_path


def _cleanup():
    shutil.rmtree(_TESTS_TMPDIR, ignore_errors=True)


atexit.register(_cleanup)