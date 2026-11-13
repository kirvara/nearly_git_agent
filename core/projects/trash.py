# -*- coding: utf-8 -*-
"""Бизнес-логика корзины: перемещение, восстановление, очистка."""

import os
from datetime import datetime

from core.projects.model import Project, TrashedProject
from core.projects.registry import find, remove, save
from core.projects.archive import archive_registry
from core.projects.trash_io import load_trash, save_trash


def trash_project(root: str, data, name_or_path: str) -> TrashedProject | None:
    """Переместить проект из registry в корзину.

    Папка на диске НЕ трогается.
    Возвращает TrashedProject при успехе, None при ошибке.
    """
    proj = find(data, name_or_path)
    if proj is None or proj.is_root:
        return None

    abs_path = proj.abs_path(root)
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    # 1) Страховочный архив текущего registry
    archive_registry(root)

    # 2) Читаем корзину, добавляем запись
    trash = load_trash(root)
    entry = TrashedProject(
        project=Project(name=proj.name, path=proj.path, is_root=False),
        trashed_at=now,
        original_abs_path=abs_path.replace("\\", "/"),
    )
    trash.append(entry)

    # 3) Убираем из активного registry
    if not remove(data, name_or_path):
        return None

    # 4) Сохраняем оба файла
    save(root, data)
    save_trash(root, trash)
    return entry


def restore_project(root: str, data, name_or_path: str) -> tuple[bool, str]:
    """Восстановить проект из корзины в registry.

    Возвращает (ok, message).
    """
    trash = load_trash(root)
    idx = None
    for i, it in enumerate(trash):
        if it.project.name == name_or_path or it.project.path == name_or_path:
            idx = i
            break
    if idx is None:
        return False, "Проект не найден в корзине."

    entry = trash[idx]

    # Ищем совпадение в активном списке (по имени ИЛИ абсолютному пути)
    for proj in data.projects:
        same_name = (proj.name == entry.project.name)
        
        # Сравниваем абсолютные пути, нормализуя слэши
        abs_proj = os.path.normpath(proj.abs_path(root))
        abs_entry = os.path.normpath(entry.original_abs_path) if entry.original_abs_path else ""
        
        if same_name or (abs_proj == abs_entry and abs_entry):
            # Проект УЖЕ есть в активном списке — просто убираем из корзины
            trash.pop(idx)
            save_trash(root, trash)
            return True, (f"Проект «{entry.project.name}» уже был в активном списке.\n"
                          f"Запись удалена из корзины.")

    # Папка на диске?
    if not (entry.original_abs_path and os.path.isdir(entry.original_abs_path)):
        return False, (
            f"Папка проекта «{entry.project.name}» не найдена на диске:\n"
            f"{entry.original_abs_path}\n\n"
            f"Восстановление невозможно. Удалите запись из корзины."
        )

    # Переносим обратно
    data.projects.append(Project(
        name=entry.project.name,
        path=entry.project.path,
        is_root=False,
    ))
    trash.pop(idx)

    save(root, data)
    save_trash(root, trash)
    archive_registry(root)

    return True, f"Проект «{entry.project.name}» восстановлен."


def purge_trashed(root: str, name_or_path: str) -> bool:
    """Удалить запись из корзины окончательно (папка на диске НЕ трогается)."""
    trash = load_trash(root)
    new_trash = [
        it for it in trash
        if not (it.project.name == name_or_path or it.project.path == name_or_path)
    ]
    if len(new_trash) == len(trash):
        return False
    save_trash(root, new_trash)
    return True


def purge_missing_folders(root: str) -> int:
    """Очистить корзину от записей, у которых нет папки на диске.

    Возвращает количество удалённых записей.
    """
    trash = load_trash(root)
    keep = [
        it for it in trash
        if it.original_abs_path and os.path.isdir(it.original_abs_path)
    ]
    removed = len(trash) - len(keep)
    if removed > 0:
        save_trash(root, keep)
    return removed