"""Пакет tests. Изоляция от реального settings.json.

2026-10-17: на время прогона тестов get_settings_path в core.settings
подменялся на временную папку. 2026-12-13: подмена убрана — используется
штатный set_default_root(): настройки на весь прогон живут во временной
папке, реальный settings.json проекта не трогается. Семантика та же:
явный root= уважается, вызовы без path= уходят во временную папку.

Причина изначальной изоляции: ensure_settings_file раньше перезаписывал
settings.json при каждом вызове, и параллельное чтение ловило недописанный
файл — «Файл настроек повреждён» — ложный сброс к DEFAULT_SETTINGS.
"""

import atexit
import shutil
import tempfile

from core import settings as _app_settings

_TESTS_TMPDIR = tempfile.mkdtemp(prefix="nga_tests_settings_")

_app_settings.set_default_root(_TESTS_TMPDIR)


def _cleanup():
    shutil.rmtree(_TESTS_TMPDIR, ignore_errors=True)


atexit.register(_cleanup)
