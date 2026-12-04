"""Корзина Хранилища (vault).

Пометки на удаление хранятся в .nga/vault_trash.json (папка вне Git).
Файл при пометке не перемещается и не изменяется — появляется только
запись в JSON. Окончательное удаление — отдельное действие пользователя.

Пути в JSON — относительно корня проекта.
"""

import json
import os
import time


class VaultTrash:
    """Управление пометками на удаление файлов Хранилища."""

    def __init__(self, storage_dir):
        """storage_dir — служебная папка (обычно <корень проекта>/.nga)."""
        self._dir = storage_dir
        self._store = os.path.join(storage_dir, 'vault_trash.json')

    # ------------------------------------------------------------------
    # Внутреннее
    # ------------------------------------------------------------------

    def _norm(self, path):
        return os.path.normpath(path)

    def _full(self, rel):
        # .nga лежит в корне проекта, поэтому корень — родитель storage_dir
        root = os.path.dirname(os.path.abspath(self._dir))
        return os.path.join(root, rel)

    def _load(self):
        try:
            with open(self._store, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save(self, entries):
        os.makedirs(self._dir, exist_ok=True)
        with open(self._store, 'w', encoding='utf-8') as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)

    # ------------------------------------------------------------------
    # Публичный интерфейс
    # ------------------------------------------------------------------

    def mark_deleted(self, path):
        """Пометить файл на удаление (путь от корня проекта).

        Возвращает True, если пометка поставлена или уже стояла.
        Файл должен существовать — иначе нечего удалять позже.
        """
        rel = self._norm(path)
        full = self._full(rel)
        if not os.path.isfile(full):
            return False
        entries = self._load()
        if rel in entries:
            return True
        entries[rel] = {
            'marked_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
            'size': os.path.getsize(full),
            'mtime': os.path.getmtime(full),
        }
        self._save(entries)
        return True

    def list_deleted(self):
        """Список помеченных: [{'path', 'marked_at', 'size'}, ...]."""
        entries = self._load()
        result = []
        for rel, info in entries.items():
            full = self._full(rel)
            size = info.get('size', 0) if os.path.isfile(full) else 0
            result.append({
                'path': rel,
                'marked_at': info.get('marked_at', ''),
                'size': size,
            })
        return result

    def count_deleted(self):
        """Сколько помеченных файлов сейчас существует на диске."""
        entries = self._load()
        return sum(1 for rel in entries if os.path.isfile(self._full(rel)))

    def restore(self, path):
        """Снять пометку. Файл не трогаем — он и так на месте."""
        rel = self._norm(path)
        entries = self._load()
        if rel not in entries:
            return False
        del entries[rel]
        self._save(entries)
        return True

    def changed_since_mark(self, path):
        """True, если файл изменился или исчез после пометки."""
        rel = self._norm(path)
        info = self._load().get(rel)
        if not info:
            return False
        full = self._full(rel)
        if not os.path.isfile(full):
            return True
        return os.path.getmtime(full) != info.get('mtime')

    def permanent_delete(self, path):
        """Удалить файл с диска и снять пометку."""
        rel = self._norm(path)
        entries = self._load()
        if rel not in entries:
            return False
        full = self._full(rel)
        if os.path.isfile(full):
            try:
                os.remove(full)
            except OSError:
                return False
        del entries[rel]
        self._save(entries)
        return True

    def delete_all_marked(self):
        """Удалить все существующие помеченные файлы.

        Возвращает число реально удалённых. Несуществующие записи
        вычищаются из JSON, несохранённые из-за ошибок — остаются.
        """
        entries = self._load()
        deleted = 0
        for rel in list(entries):
            full = self._full(rel)
            if os.path.isfile(full):
                try:
                    os.remove(full)
                except OSError:
                    continue  # файл и пометка остаются
                deleted += 1
            del entries[rel]
        self._save(entries)
        return deleted
