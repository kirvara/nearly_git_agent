# -*- coding: utf-8 -*-
"""Проверки для редактора и барьер (collect_editor_errors, ensure_clean)."""

from __future__ import annotations

import os
import re

from .checks import check_text


def collect_editor_errors(
    text: str,
    full_path: str,
    rel_path: str = 'файл',
) -> list[str]:
    """Собрать ошибки синтаксиса для текста редактора.

    Поддерживает:
      - .py  — проверяется весь текст целиком;
      - .md  — проверяются все блоки ```python ... ``` по отдельности;
      - прочие расширения — возвращается пустой список.

    Чистая функция: не знает про tkinter, не пишет на диск.
    Возвращает список строк вида 'файл:строка: сообщение'.
    Пустой список — ошибок нет (или проверка неприменима).
    """
    if full_path.endswith('.md'):
        blocks = re.findall(r'```python\n(.*?)\n```', text, re.DOTALL)
        errors: list[str] = []
        for i, block in enumerate(blocks):
            err = check_text(block, f'{rel_path} (блок {i + 1})')
            if err:
                errors.append(err)
        return errors

    if full_path.endswith('.py'):
        err = check_text(text, rel_path)
        return [err] if err else []

    return []


def ensure_clean(
    text: str,
    full_path: str,
    rel_path: str = 'файл',
) -> str | None:
    """Барьер: None, если синтаксис чистый; иначе готовое сообщение для UI.

    Единая точка проверки для сохранения, коммита и архивации.
    Сообщение уже на русском и содержит номера строк.
    """
    errors = collect_editor_errors(text, full_path, rel_path)
    if not errors:
        return None

    head = 'Операция отменена: найдены ошибки синтаксиса.'
    body = '\n'.join(errors[:10])
    if len(errors) > 10:
        body += f'\n...и ещё {len(errors) - 10}'
    return head + '\n\n' + body


def ensure_clean_files(
    files: list[tuple[str, str]],
) -> list[str]:
    """Проверить список изменённых файлов перед коммитом/архивацией.

    Принимает список кортежей (full_path, rel_path).
    Возвращает список сообщений об ошибках. Пустой список — всё чисто.
    """
    errors: list[str] = []
    for full_path, rel_path in files:
        # Проверяем только .py и .md, как в редакторе
        if not (full_path.endswith('.py') or full_path.endswith('.md')):
            continue

        try:
            # Читаем файл как текст. errors='replace' чтобы не падать
            # на бинарных/сломанных файлах (compile сам выдаст ошибку).
            with open(full_path, 'r', encoding='utf-8', errors='replace') as f:
                text = f.read()

            err = ensure_clean(text, full_path, rel_path)
            if err:
                errors.append(err)
        except OSError:
            # Файл удалён или недоступен — пропускаем.
            # Если он должен был быть в коммите, git сам об этом скажет.
            continue

    return errors