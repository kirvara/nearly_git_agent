"""Форматирование списка ошибок для диалогов (без tkinter)."""

from __future__ import annotations

from pathlib import Path


def format_issue_line(rel_or_path: str, message: str) -> str:
    """Одна строка списка: '• путь — сообщение'."""
    return f'• {rel_or_path} — {message}'


def format_issues_for_dialog(
    issues: list,
    project_root: str | Path,
) -> list[str]:
    """Сформировать строки для окна ошибок.

    issues — список объектов с полями rel_path и message
    (SyntaxIssue из core.syntax.checks или совместимые).
    Пути — относительно project_root, если возможно.
    """
    root = Path(project_root)
    lines: list[str] = []
    for issue in issues:
        rel = getattr(issue, 'rel_path', None) or str(issue)
        msg = getattr(issue, 'message', '') or ''
        # Привести к относительному пути от корня проекта
        try:
            p = Path(rel)
            if p.is_absolute():
                rel = str(p.relative_to(root).as_posix())
        except (ValueError, OSError):
            pass
        lines.append(format_issue_line(rel, msg))
    return lines