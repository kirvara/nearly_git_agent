# -*- coding: utf-8 -*-
"""Архивация реестра проектов (projects.json)."""

import json
import os
import zipfile
from datetime import datetime

from core.projects._base import PROJECTS_FILENAME
from core.projects.workspace import projects_file_path, workspace_root


def archive_registry(root: str) -> bool:
    """Создать zip-архив текущего файла реестра проектов (projects.json).

    Архив сохраняется в workspace/archives/.
    Вызывать после save(), когда реестр проектов содержательно изменился.
    Возвращает True при успехе, False при ошибке.
    """
    path = projects_file_path(root)
    if not os.path.isfile(path):
        return False

    ws = workspace_root(root)
    archives_dir = os.path.join(ws, "archives")

    try:
        os.makedirs(archives_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        zip_path = os.path.join(archives_dir, f"delta-projects-{ts}.zip")

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            # Добавляем сам файл реестра проектов
            zf.write(path, arcname=PROJECTS_FILENAME)

            # Добавляем простой манифест
            manifest = {
                "reason": "manual",
                "timestamp": ts,
                "files": [PROJECTS_FILENAME]
            }
            zf.writestr(
                "manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2)
            )

        print(f"[projects] Архив реестра проектов создан: {zip_path}")
        return True
    except Exception as e:
        print(f"[projects] ОШИБКА архивации реестра проектов: {e}")
        return False