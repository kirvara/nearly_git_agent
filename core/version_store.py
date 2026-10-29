# -*- coding: utf-8 -*-
"""Хранилище версий файлов и программы (NGA).

Файл .nga_versions.json в корне проекта:
{
  "program_version": "1.0.0",
  "files": {
    "core/versioning.py": "0.0.2",
    "ui/gui.py": "1.2.5"
  }
}

Пока файл в .gitignore (локальные версии). Перед выкладкой на GitHub
вопрос хранения обсуждается отдельно.

Модуль не зависит от tkinter и git. Запись атомарная (tmp + os.replace).
"""

import json
import os
import tempfile

from pathlib import Path


VERSIONS_FILENAME = '.nga_versions.json'
DEFAULT_FILE_VERSION = '0.0.0'
DEFAULT_PROGRAM_VERSION = '0.0.0'


def get_versions_path(project_root=None):
    """Путь к .nga_versions.json в корне проекта.

    project_root=None -> корень проекта (на уровень выше пакета core/).
    """
    if project_root is None:
        project_root = os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))
        )
    return os.path.join(str(project_root), VERSIONS_FILENAME)


def _empty_data():
    return {
        'program_version': DEFAULT_PROGRAM_VERSION,
        'files': {},
    }


def load_versions(path=None):
    """Загрузить данные версий.

    Файла нет / битый JSON / не объект -> пустая структура.
    Отсутствующие ключи добираются из пустой структуры.
    """
    if path is None:
        path = get_versions_path()

    result = _empty_data()

    if not os.path.exists(path):
        return result

    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return result

    if not isinstance(data, dict):
        return result

    pv = data.get('program_version')
    if isinstance(pv, str) and pv:
        result['program_version'] = pv

    files = data.get('files')
    if isinstance(files, dict):
        result['files'] = {
            str(k): str(v) for k, v in files.items()
        }

    return result


def save_versions(data, path=None):
    """Сохранить данные версий атомарно. True при успехе."""
    if path is None:
        path = get_versions_path()

    dirpath = os.path.dirname(path) or '.'
    try:
        fd, tmp_path = tempfile.mkstemp(
            prefix='.nga_versions_', suffix='.tmp', dir=dirpath
        )
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, path)
        except Exception:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
            raise
        return True
    except Exception:
        return False


def get_file_version(data, rel_path):
    """Версия файла из data. По умолчанию '0.0.0'."""
    files = data.get('files') or {}
    return files.get(rel_path, DEFAULT_FILE_VERSION)


def set_file_version(data, rel_path, version):
    """Установить версию файла в data (in place)."""
    if 'files' not in data or not isinstance(data['files'], dict):
        data['files'] = {}
    data['files'][rel_path] = version


def get_program_version(data):
    """Версия программы из data. По умолчанию '0.0.0'."""
    return data.get('program_version') or DEFAULT_PROGRAM_VERSION


def set_program_version(data, version):
    """Установить версию программы в data (in place)."""
    data['program_version'] = version