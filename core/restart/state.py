"""Состояние для мягкой перезагрузки (без tkinter).

RestartState — то, что сохраняется перед os.execv и восстанавливается
после старта. Схема версионируется (schema_version): при несовпадении
state-файл игнорируется, приложение стартует с дефолтами.

Поля отражают реальную модель Редактора (PreviewPanel + EditableController):
один активный файл, позиция курсора как 'L.C' от Tk, YAML-форма
(title/category), активная вкладка Notebook, геометрия окна.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


SCHEMA_VERSION = 1


@dataclass
class RestartState:
    """Состояние, сохраняемое перед перезапуском."""
    schema_version: int = SCHEMA_VERSION
    active_file_rel: str | None = None     # rel_path от корня проекта
    cursor_index: str | None = None        # 'L.C' от Tk (например, '12.5')
    yaml_meta: dict[str, Any] | None = None
    active_tab_index: int = 0
    geometry: str | None = None            # 'WxH+X+Y'
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Сериализовать в обычный dict."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "RestartState":
        """Восстановить из dict. Терпим к лишним/недостающим полям.

        При несовпадении schema_version — возвращает дефолт (пустой state).
        """
        if not isinstance(data, dict):
            return cls()

        version = data.get("schema_version", 0)
        if version != SCHEMA_VERSION:
            return cls()

        return cls(
            schema_version=SCHEMA_VERSION,
            active_file_rel=_opt_str(data.get("active_file_rel")),
            cursor_index=_opt_str(data.get("cursor_index")),
            yaml_meta=_opt_dict(data.get("yaml_meta")),
            active_tab_index=_opt_int(data.get("active_tab_index"), 0),
            geometry=_opt_str(data.get("geometry")),
            extra=_opt_dict(data.get("extra")) or {},
        )


def _opt_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return None


def _opt_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _opt_dict(value: Any) -> dict[str, Any] | None:
    if isinstance(value, dict):
        return value
    return None