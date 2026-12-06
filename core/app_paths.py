"""Каталог служебных данных агента (вне пользовательских проектов).

Данные агента (штампы прогонов тестов и т. п.) не должны попадать
в папку пользовательского проекта. Живут в %APPDATA%/NearlyGitAgent.
"""

import os

APP_DIR_NAME = 'NearlyGitAgent'


def data_dir():
    """Каталог данных агента; создаётся при первом обращении."""
    base = os.environ.get('APPDATA') or os.path.expanduser('~')
    path = os.path.join(base, APP_DIR_NAME)
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        pass  # каталог недоступен — данные просто не сохранятся
    return path


def stamps_path():
    """Путь к файлу штампов прогонов тестов."""
    return os.path.join(data_dir(), 'tests_stamps.json')
