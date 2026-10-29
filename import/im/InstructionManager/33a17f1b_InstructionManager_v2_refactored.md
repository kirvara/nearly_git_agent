---
id: "33a17f1b"
title: "InstructionManager v2 (refactored)"
content_type: "markdown"
imported_from: ""
imported_at: "2026-10-08T10:03:24.908663"
modified: "2026-10-08T10:03:24.908663"
---

# InstructionManager v2 (refactored)

Рефакторинг проекта InstructionManager: разбивка монолита `instruction_manager3.py` (56 КБ) на модули.

## Что это

Оригинальная программа: `D:\Projects\InstructionManager\instruction_manager3.py`
Эта версия: **независимая**, работает со своими `data/` и `settings.json`.

**Оригинал не трогается.** Рабочая версия остаётся рабочей. Рефакторинг ведётся здесь.

## Цель

1. Разбить монолит на модули — `core/`, `ui/`
2. Каждый модуль — отдельный файл с чёткой ответственностью
3. Не менять поведение: программа делает то же, что и раньше
4. Постепенно добавлять тесты

## Структура
instruction_manager_v2/
├── main.py — точка входа
├── core/
│ ├── settings.py — класс Settings (работа с настройками)
│ └── db.py — класс InstructionDB (SQLite)
├── ui/
│ ├── app.py — главное окно (Notebook + вкладки)
│ ├── sortable_treeview.py — SortableTreeview
│ ├── list_tab.py — вкладка «Список»
│ ├── editor_tab.py — вкладка «Редактор»
│ ├── trash_tab.py — вкладка «Корзина»
│ └── storage_tab.py — вкладка «База данных»
├── data/ — база данных (не в git)
└── settings.json — настройки (не в git)

text

## Статус

🚧 В работе. Скелет.

## Связанные проекты

- Оригинал: `D:\Projects\InstructionManager\instruction_manager3.py`
- NearlyGitAgent (помощник): `D:\ai_workspace\projects\nearly_git_agent`
