# -*- coding: utf-8 -*-
"""
Модуль операций с файлами для NearlyGitAgent.

Предоставляет функции:
- read_file(path) — прочитать файл
- write_file(path, content) — записать файл
- file_exists(path) — проверить существование
"""

import os


def read_file(path, encoding='utf-8'):
    """
    Прочитать содержимое файла.
    
    Возвращает:
    - строку с содержимым — при успехе
    - None — если файл не найден или ошибка чтения
    """
    if not os.path.exists(path):
        return None
    if not os.path.isfile(path):
        return None
    try:
        with open(path, 'r', encoding=encoding) as f:
            return f.read()
    except (IOError, UnicodeDecodeError, OSError):
        return None


def write_file(path, content, encoding='utf-8'):
    """
    Записать содержимое в файл.
    
    Возвращает:
    - True — при успехе
    - False — если ошибка записи
    """
    try:
        # Создать директорию, если её нет
        directory = os.path.dirname(path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory)
        with open(path, 'w', encoding=encoding) as f:
            f.write(content)
        return True
    except (IOError, OSError):
        return False


def file_exists(path):
    """
    Проверить, существует ли файл.
    
    Возвращает:
    - True — если файл существует
    - False — если нет
    """
    return os.path.isfile(path)