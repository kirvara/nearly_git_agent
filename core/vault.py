"""Менеджер хранилища (vault) для NGA.

Отвечает за файловое хранилище вне git (внутри проекта).
Читает и пишет YAML front-matter без сторонних библиотек.
"""

import json
import os
import re
import uuid
from dataclasses import dataclass
from datetime import datetime

# Регулярка для поиска front-matter (между --- и ---)
_FM_PATTERN = re.compile(r'^---\s*\n(.*?)\n---\s*\n', re.DOTALL)


@dataclass
class VaultItem:
    """Элемент хранилища (одна запись в таблице)."""
    id: str
    title: str
    type: str
    source: str
    modified: str
    status: str
    rel_path: str
    full_path: str


def split_front_matter(text: str) -> tuple[dict, str]:
    """Разделить текст на метаданные (front-matter) и тело.

    Возвращает (dict_meta, body_str).
    """
    match = _FM_PATTERN.match(text)
    if not match:
        return {}, text

    fm_text = match.group(1)
    meta = {}
    for line in fm_text.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if ':' in line:
            key, val = line.split(':', 1)
            meta[key.strip()] = val.strip().strip("'\"")

    body = text[match.end():]
    return meta, body


def merge_front_matter(meta: dict, body: str) -> str:
    """Склеить метаданные и тело обратно в текст."""
    lines = ['---']
    for k, v in meta.items():
        lines.append(f'{k}: {v}')
    lines.append('---')
    fm_text = '\n'.join(lines) + '\n\n'
    return fm_text + body.lstrip('\n')


def _parse_front_matter(text: str) -> dict:
    """Обёртка над split_front_matter для обратной совместимости."""
    meta, _ = split_front_matter(text)
    return meta


def _build_front_matter(data: dict) -> str:
    """Собрать YAML front-matter из словаря."""
    lines = ['---']
    for k, v in data.items():
        lines.append(f'{k}: {v}')
    lines.append('---')
    return '\n'.join(lines) + '\n'


class VaultManager:
    """Управление файлами в vault/."""

    def __init__(self, project_root: str):
        self.project_root = project_root
        self.vault_root = os.path.join(project_root, 'vault')
        self._ensure_dirs()

    def _ensure_dirs(self):
        """Создать vault/ и подпапки, если их нет."""
        subdirs = ['instructions', 'schemas', 'plans', 'commands', 'capsules']
        for sd in subdirs:
            os.makedirs(os.path.join(self.vault_root, sd), exist_ok=True)

    def list_items(
        self,
        search: str = '',
        content_type: str = 'Все',
    ) -> list[VaultItem]:
        """Получить список элементов для таблицы (с фильтрацией)."""
        items = []
        for root, _, files in os.walk(self.vault_root):
            for fname in files:
                if not fname.endswith(('.md', '.json', '.txt')):
                    continue
                full_path = os.path.join(root, fname)
                rel_path = os.path.relpath(full_path, self.vault_root)

                try:
                    with open(full_path, 'r', encoding='utf-8') as f:
                        text = f.read()
                except Exception:
                    continue

                fm = _parse_front_matter(text)

                item_id = fm.get('id') or uuid.uuid4().hex[:8]
                item_title = fm.get('title') or os.path.splitext(fname)[0]
                item_type = (
                    fm.get('type')
                    or fm.get('category')
                    or os.path.basename(root)
                )
                item_source = fm.get('source') or 'NGA'
                item_status = fm.get('status') or 'active'

                mtime = os.path.getmtime(full_path)
                item_modified = datetime.fromtimestamp(mtime).strftime(
                    '%Y-%m-%dT%H:%M',
                )

                if content_type != 'Все' and item_type != content_type:
                    continue
                if search and search.lower() not in item_title.lower():
                    continue

                items.append(VaultItem(
                    id=item_id,
                    title=item_title,
                    type=item_type,
                    source=item_source,
                    modified=item_modified,
                    status=item_status,
                    rel_path=rel_path,
                    full_path=full_path
                ))

        items.sort(key=lambda x: x.modified, reverse=True)
        return items

    def get_types(self) -> list[str]:
        """Получить список уникальных типов (для Combobox фильтра)."""
        types = set()
        for root, _, files in os.walk(self.vault_root):
            for fname in files:
                if fname.endswith(('.md', '.json', '.txt')):
                    full_path = os.path.join(root, fname)
                    try:
                        with open(full_path, 'r', encoding='utf-8') as f:
                            fm = _parse_front_matter(f.read())
                        if fm.get('type') or fm.get('category'):
                            types.add(fm.get('type') or fm.get('category'))
                        else:
                            types.add(os.path.basename(root))
                    except Exception:
                        types.add(os.path.basename(root))
        return sorted(list(types))

    def create_file(
        self,
        rel_path: str,
        title: str,
        content_type: str,
        body: str = '',
        source: str = 'NGA',
    ) -> VaultItem:
        """Создать новый файл в vault/ (с генерацией id и front-matter)."""
        full_path = os.path.join(self.vault_root, rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)

        new_id = uuid.uuid4().hex[:8]
        fm_data = {
            'id': new_id,
            'title': title,
            'category': content_type,
            'source': source,
            'status': 'active',
        }

        text = _build_front_matter(fm_data) + '\n' + body
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(text)

        return VaultItem(
            id=new_id, title=title, type=content_type, source=source,
            modified=datetime.now().strftime('%Y-%m-%dT%H:%M'),
            status='active', rel_path=rel_path, full_path=full_path
        )

    def create_empty(self, category: str, title: str) -> VaultItem:
        """Создать пустой файл-заготовку в vault/ и вернуть его данные."""
        safe_name = re.sub(r'[^\w\- ]', '_', title).strip().replace(
            ' ', '_',
        ).lower()
        if not safe_name:
            safe_name = 'untitled'

        rel_path = f"{category}/{safe_name}.md"
        full_path = os.path.join(self.vault_root, rel_path)

        counter = 1
        base_rel_path = rel_path
        while os.path.exists(full_path):
            rel_path = base_rel_path.replace('.md', f'_{counter}.md')
            full_path = os.path.join(self.vault_root, rel_path)
            counter += 1

        new_id = uuid.uuid4().hex[:8]
        fm_data = {
            'id': new_id,
            'title': title,
            'category': category,
            'source': 'NGA',
            'status': 'active',
        }

        body = f"# {title}\n\n"
        text = _build_front_matter(fm_data) + '\n' + body

        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(text)

        return VaultItem(
            id=new_id, title=title, type=category, source='NGA',
            modified=datetime.now().strftime('%Y-%m-%dT%H:%M'),
            status='active', rel_path=rel_path, full_path=full_path
        )

    def save_content(self, rel_path: str, new_body: str):
        """Сохранить новое содержимое файла, сохранив front-matter."""
        full_path = os.path.join(self.vault_root, rel_path)
        if not os.path.exists(full_path):
            return

        with open(full_path, 'r', encoding='utf-8') as f:
            old_text = f.read()

        fm, _ = split_front_matter(old_text)
        fm_text = _build_front_matter(fm)

        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(fm_text + '\n' + new_body)


class VaultTrash:
    """Корзина Хранилища: пометки на удаление в .nga/vault_trash.json.

    Основной формат файла — словарь
    {путь: {marked_at, size, mtime}, ...}; при чтении терпим и плоский
    список путей. Пути — относительно корня проекта.
    Пометка не перемещает файл: он лежит в vault/, пока не сделан purge.
    """

    def __init__(self, project_root: str):
        self.project_root = project_root
        self.trash_path = os.path.join(
            project_root,
            '.nga',
            'vault_trash.json',
        )

    # ------------------------------------------------------------------
    # Внутреннее
    # ------------------------------------------------------------------

    @staticmethod
    def _norm(rel) -> str:
        """Нормализовать путь (в json встречаются и \\, и /)."""
        return os.path.normpath(str(rel).strip())

    def _full(self, rel: str) -> str:
        """Полный путь по пути относительно корня проекта."""
        return os.path.join(self.project_root, rel)

    def _load(self) -> dict:
        """Прочитать JSON в словарь {нормализованный путь: метаданные}."""
        if not os.path.isfile(self.trash_path):
            return {}
        try:
            with open(self.trash_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}
        if isinstance(data, dict):
            if isinstance(data.get('items'), list):
                data = data['items']
            else:
                return {
                    self._norm(k): v if isinstance(v, dict) else {}
                    for k, v in data.items()
                }
        if isinstance(data, list):
            return {self._norm(p): {} for p in data if self._norm(p)}
        return {}

    def _save(self, entries: dict) -> None:
        os.makedirs(os.path.dirname(self.trash_path), exist_ok=True)
        with open(self.trash_path, 'w', encoding='utf-8') as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)

    # ------------------------------------------------------------------
    # Публичный интерфейс
    # ------------------------------------------------------------------

    def mark_deleted(self, path: str) -> bool:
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
            'marked_at': datetime.now().strftime('%Y-%m-%dT%H:%M:%S'),
            'size': os.path.getsize(full),
            'mtime': os.path.getmtime(full),
        }
        self._save(entries)
        return True

    def list_entries(self) -> list[str]:
        """Список путей в корзине: нормализованные, без дублей, по алфавиту."""
        seen, out = set(), []
        for rel in self._load():
            if rel and rel not in seen:
                seen.add(rel)
                out.append(rel)
        return sorted(out)

    def list_deleted(self) -> list[dict]:
        """Список помеченных: [{'path', 'marked_at', 'size'}, ...]."""
        result = []
        for rel, info in self._load().items():
            full = self._full(rel)
            size = info.get('size', 0) if os.path.isfile(full) else 0
            result.append({
                'path': rel,
                'marked_at': info.get('marked_at', ''),
                'size': size,
            })
        return result

    def restore(self, rel_path: str) -> bool:
        """Снять пометку. Файл уже лежит в vault/ — менять его не нужно."""
        entries = self._load()
        target = self._norm(rel_path)
        if target not in entries:
            return False
        del entries[target]
        self._save(entries)
        return True

    def changed_since_mark(self, path: str) -> bool:
        """True, если файл изменился или исчез после пометки."""
        rel = self._norm(path)
        info = self._load().get(rel)
        if not info:
            return False
        full = self._full(rel)
        if not os.path.isfile(full):
            return True
        return os.path.getmtime(full) != info.get('mtime')

    def purge(self, rel_path: str) -> tuple[bool, str]:
        """Удалить файл насовсем и снять пометку.

        Осиротевшая запись (файла уже нет) — не ошибка: пометка снимается.
        """
        rel = self._norm(rel_path)
        full = self._full(rel)
        if os.path.isfile(full):
            try:
                os.remove(full)
            except OSError as e:
                return False, str(e)
        self.restore(rel)
        return True, ''

    def purge_all(self) -> tuple[int, str]:
        """Очистить корзину: удалить все файлы и снять все пометки.

        Возвращает (число удалённых, текст ошибки).
        """
        removed = 0
        for rel in self.list_entries():
            ok, err = self.purge(rel)
            if ok:
                removed += 1
            else:
                return removed, err
        return removed, ''
