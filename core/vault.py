# -*- coding: utf-8 -*-
"""Менеджер хранилища (vault) для NGA.

Отвечает за файловое хранилище вне git (внутри проекта).
Читает и пишет YAML front-matter без сторонних библиотек.

Структура:
    vault/
      ├── instructions/
      ├── schemas/
      ├── plans/
      ├── commands/
      └── capsules/

Использование:
    vm = VaultManager(project_root)
    items = vm.list_items()
    for item in items:
        print(item['id'], item['title'], item['type'])
"""

import os
import re
import uuid
from datetime import datetime
from dataclasses import dataclass
from typing import List, Optional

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


def _parse_front_matter(text: str) -> dict:
    """Извлечь YAML front-matter из текста.

    Возвращает словарь с ключами из front-matter (или пустой dict).
    Простой парсер: только строки вида "key: value".
    """
    match = _FM_PATTERN.match(text)
    if not match:
        return {}
    
    fm_text = match.group(1)
    result = {}
    for line in fm_text.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if ':' in line:
            key, val = line.split(':', 1)
            result[key.strip()] = val.strip().strip("'\"")
    return result


def _strip_front_matter(text: str) -> str:
    """Убрать front-matter из текста (чтобы получить чистое содержимое)."""
    return _FM_PATTERN.sub('', text, count=1)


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

    def list_items(self, search: str = '', content_type: str = 'Все') -> List[VaultItem]:
        """Получить список элементов для таблицы (с фильтрацией).
        
        search       — подстрока в title (регистронезависимо).
        content_type — 'Все' или конкретный тип (plan, capsule...).
        """
        items = []
        for root, _, files in os.walk(self.vault_root):
            for fname in files:
                if not fname.endswith(('.md', '.json', '.txt')):
                    continue
                full_path = os.path.join(root, fname)
                rel_path = os.path.relpath(full_path, self.vault_root)
                
                # Читаем текст (защита от ошибок кодировки)
                try:
                    with open(full_path, 'r', encoding='utf-8') as f:
                        text = f.read()
                except Exception:
                    continue
                
                fm = _parse_front_matter(text)
                
                # Если front-matter битый или отсутствует — берем дефолты
                item_id = fm.get('id') or uuid.uuid4().hex[:8]
                item_title = fm.get('title') or os.path.splitext(fname)[0]
                item_type = fm.get('type') or os.path.basename(root)
                item_source = fm.get('source') or 'NGA'
                item_status = fm.get('status') or 'active'
                
                # Дата: из mtime файла (надежнее, чем из front-matter)
                mtime = os.path.getmtime(full_path)
                item_modified = datetime.fromtimestamp(mtime).strftime('%Y-%m-%dT%H:%M')
                
                # Фильтрация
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
        
        # Сортировка по дате изменения (новые сверху)
        items.sort(key=lambda x: x.modified, reverse=True)
        return items

    def get_types(self) -> List[str]:
        """Получить список уникальных типов (для Combobox фильтра)."""
        types = set()
        for root, _, files in os.walk(self.vault_root):
            for fname in files:
                if fname.endswith(('.md', '.json', '.txt')):
                    # Пытаемся прочитать front-matter для точного типа
                    full_path = os.path.join(root, fname)
                    try:
                        with open(full_path, 'r', encoding='utf-8') as f:
                            fm = _parse_front_matter(f.read())
                        if fm.get('type'):
                            types.add(fm['type'])
                        else:
                            types.add(os.path.basename(root))
                    except Exception:
                        types.add(os.path.basename(root))
        return sorted(list(types))

    def create_file(self, rel_path: str, title: str, content_type: str, body: str = '', source: str = 'NGA') -> VaultItem:
        """Создать новый файл в vault/ (с генерацией id и front-matter)."""
        full_path = os.path.join(self.vault_root, rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        
        new_id = uuid.uuid4().hex[:8]
        fm_data = {
            'id': new_id,
            'title': title,
            'type': content_type,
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

    def save_content(self, rel_path: str, new_body: str):
        """Сохранить новое содержимое файла, сохранив front-matter."""
        full_path = os.path.join(self.vault_root, rel_path)
        if not os.path.exists(full_path):
            return
        
        with open(full_path, 'r', encoding='utf-8') as f:
            old_text = f.read()
            
        fm = _parse_front_matter(old_text)
        fm_text = _build_front_matter(fm)
        
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(fm_text + '\n' + new_body)