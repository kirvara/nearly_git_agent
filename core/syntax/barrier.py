"""Барьер синтаксиса для набора файлов архивации (по диску).

Принцип «всё или ничего»: если хотя бы один проверяемый файл
не проходит проверку — архив не создаётся, возвращается
BarrierResult(ok=False, issues=[...]).

Проверяются файлы НА ДИСКЕ (побайтово):
  - .py      -> compile() через check_text;
  - .json    -> json.loads через check_json;
  - .yaml/.yml -> yaml.safe_load (мягкая деградация без pyyaml).

Пропускаются (skipped, не блокируют):
  - status == 'V'  (файлы vault/ — вне git, произвольные);
  - status == 'D'  (удалённые — на диске нет);
  - прочие расширения (.md, бинарники, без расширения).

Побайтовое чтение: read_bytes() -> BOM-срез -> проверка \x00
-> decode('utf-8'). Ошибки кодировки и нулевые байты — issue.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from core.files import ChangedFile
from core.syntax.checks import SyntaxIssue, check_text, check_json


BOM_UTF8 = b"\xef\xbb\xbf"


@dataclass
class BarrierResult:
    """Результат проверки набора файлов."""
    ok: bool
    issues: list[SyntaxIssue] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)  # rel_path, не проверялись


def _check_yaml(text: str, filename: str) -> str | None:
    """Проверить YAML-текст. Мягкая деградация, если pyyaml нет."""
    try:
        import yaml  # type: ignore
    except ImportError:
        return None  # нет pyyaml — не проверяем, не блокируем
    try:
        yaml.safe_load(text)
    except yaml.YAMLError as e:
        # Краткое описание: problem + строка (если есть)
        problem = getattr(e, 'problem', None) or 'ошибка YAML'
        mark = getattr(e, 'problem_mark', None)
        if mark is not None:
            return f'{filename}:{mark.line + 1}: {problem}'
        return f'{filename}: {problem}'
    return None


def _read_text(path: Path) -> tuple[str | None, str | None]:
    """Прочитать файл побайтово и декодировать UTF-8.

    Возвращает (text, error_message). Ровно одно из двух — None.
    """
    try:
        raw = path.read_bytes()
    except OSError as e:
        return None, f'ошибка чтения: {e}'
    if raw.startswith(BOM_UTF8):
        raw = raw[len(BOM_UTF8):]
    if b'\x00' in raw:
        return None, 'файл содержит нулевые байты'
    try:
        return raw.decode('utf-8'), None
    except UnicodeDecodeError as e:
        return None, f'ошибка кодировки: {e.reason} (байт {e.start})'


def check_changed_files(
    files: list[ChangedFile],
    project_root: str | Path,
) -> BarrierResult:
    """Проверить файлы набора по диску. «Всё или ничего»."""
    root = Path(project_root)
    issues: list[SyntaxIssue] = []
    skipped: list[str] = []

    for cf in files:
        rel = cf.rel_path.replace('\\', '/')
        status = cf.status

        # vault/ — вне git, произвольные файлы. Не проверяем.
        if status == 'V':
            skipped.append(rel)
            continue

        # Удалённые — на диске нет, проверять нечего.
        if status == 'D':
            skipped.append(rel)
            continue

        suffix = Path(rel).suffix.lower()
        if suffix == '.py':
            check_fn = check_text
        elif suffix == '.json':
            check_fn = check_json
        elif suffix in ('.yaml', '.yml'):
            check_fn = _check_yaml
        else:
            skipped.append(rel)
            continue

        full = root / rel
        if not full.is_file():
            # Файл есть в наборе, но на диске нет (гонка/удалён).
            # «Всё или ничего»: блокируем — архив не должен молча терять файл.
            issues.append(SyntaxIssue(
                rel_path=rel,
                message='файл отсутствует на диске',
            ))
            continue

        text, read_error = _read_text(full)
        if read_error is not None:
            issues.append(SyntaxIssue(rel_path=rel, message=read_error))
            continue

        error = check_fn(text, rel)  # type: ignore[arg-type]
        if error:
            issues.append(SyntaxIssue(rel_path=rel, message=error))

    return BarrierResult(ok=not issues, issues=issues, skipped=skipped)