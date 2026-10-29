"""Атомарное сохранение и потребление state-файла (без tkinter).

Побайтовый I/O: read_bytes()/write(bytes), BOM-срез при чтении,
UnicodeDecodeError → None (битый state не роняет запуск).

Атомарная запись: NamedTemporaryFile в той же папке → write → os.replace.
Это защищает от битого файла при падении посреди записи.

Путь по умолчанию:
- Windows: %LOCALAPPDATA%/VaultApp/restart_state.json
- иначе:   ~/.local/state/VaultApp/restart_state.json (или XDG_STATE_HOME)
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from core.restart.state import RestartState


BOM_UTF8 = b"\xef\xbb\xbf"
STATE_FILENAME = "restart_state.json"


def default_state_path() -> Path:
    """Путь к state-файлу по умолчанию (вне репозитория, вне vault/)."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        if not base:
            base = str(Path.home() / "AppData" / "Local")
        return Path(base) / "VaultApp" / STATE_FILENAME

    base = os.environ.get("XDG_STATE_HOME")
    if not base:
        base = str(Path.home() / ".local" / "state")
    return Path(base) / "VaultApp" / STATE_FILENAME


def save(state: RestartState, path: Path | None = None) -> Path:
    """Атомарно сохранить state. Возвращает путь, куда записано."""
    target = Path(path) if path is not None else default_state_path()
    target.parent.mkdir(parents=True, exist_ok=True)

    data = json.dumps(state.to_dict(), ensure_ascii=False, indent=2)
    payload = data.encode("utf-8")

    fd, tmp_name = tempfile.mkstemp(
        prefix=".restart_state.", suffix=".tmp",
        dir=str(target.parent),
    )
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise

    return target


def load(path: Path | None = None) -> RestartState | None:
    """Прочитать state. None — если нет файла, битый JSON, не та версия."""
    target = Path(path) if path is not None else default_state_path()
    if not target.is_file():
        return None

    try:
        raw = target.read_bytes()
    except OSError:
        return None

    if raw.startswith(BOM_UTF8):
        raw = raw[len(BOM_UTF8):]

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None

    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return None

    return RestartState.from_dict(data)


def consume(path: Path | None = None) -> RestartState | None:
    """Прочитать state и удалить файл (одноразовое потребление)."""
    target = Path(path) if path is not None else default_state_path()
    state = load(target)
    if state is not None:
        try:
            target.unlink()
        except OSError:
            pass
    elif target.is_file():
        # Битый state тоже не должен оставаться — иначе будет мешать.
        try:
            target.unlink()
        except OSError:
            pass
    return state