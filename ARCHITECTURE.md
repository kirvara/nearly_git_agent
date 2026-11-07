# Архитектура NearlyGitAgent

Этот документ — карта памяти для разработчиков и для самого автора.
Здесь описано, как устроен проект, где лежит логика и как связаны
части системы.

## Главный принцип: Ядро отдельно, UI отдельно

Логика (бизнес-правила) находится в папке `core/`. Интерфейс
(кнопки, окна) — в папке `ui/`. UI никогда не содержит логики,
он только вызывает функции из `core` и показывает результат.

## Структура проекта (актуально на 2026-11-07)

```text
nearly_git_agent/
├── core/                       # Логика (не зависит от tkinter)
│   ├── agent.py                # Главный класс Agent, маршрутизация команд
│   ├── files.py                # Изменённые файлы (git status --porcelain)
│   ├── file_ops.py             # Чтение/запись файлов
│   ├── shell_ops.py            # Запуск shell-команд (run_command)
│   ├── ollama_client.py        # Обёртка Ollama API
│   ├── git_ops.py              # git-операции (status, log, diff, commit,
│   │                           #   branch, amend, add, ls-files, show, ...)
│   ├── git_state.py            # Диагностика перед коммитом (has_changes,
│   │                           #   detached HEAD, конфликты, in-progress)
│   ├── commit_helper.py        # Разбор ответа модели на поля коммита
│   ├── commit_areas.py         # Области коммита (scope)
│   ├── commit_validation.py    # Валидация CC-сообщений
│   ├── licensing.py            # Лицензии Free/Pro (Ed25519)
│   ├── projects.py             # Реестр проектов, корзина, архивация
│   ├── vault.py                # Хранилище (YAML front-matter)
│   ├── word_exporter.py        # Генерация .docx из текста
│   ├── pdf_exporter.py         # Генерация .pdf через LibreOffice
│   ├── settings.py             # Настройки
│   ├── journal.py              # Журнал архивации
│   ├── version_store.py        # Версии файлов
│   ├── syntax_check.py         # Проверка синтаксиса (collect, ensure_clean)
│   ├── syntax/                 # Пакет проверки (barrier.py и др.)
│   ├── archive_flow.py         # Оркестрация архивации (если есть)
│   ├── editor_search.py        # Поиск по тексту (если используется)
│   └── restart/                # Мягкая перезагрузка
│
├── ui/                         # Интерфейс (Tkinter)
│   ├── gui.py                  # Главное окно, вкладки
│   ├── menu.py                 # Главное меню
│   ├── console_ui/             # Вкладка «Консоль»
│   │   ├── tab.py              # Сборка
│   │   ├── execute.py          # Выполнение команд
│   │   ├── find.py             # Поиск в выводе
│   │   ├── clipboard.py        # Контекстные меню
│   │   └── scroll.py           # Прокрутка
│   ├── editor/                 # Вкладка «Редактор»
│   │   ├── editable.py         # Контроллер (связка тулбара и текста)
│   │   ├── preview.py          # tk.Text (отображение)
│   │   ├── editor_toolbar.py   # Кнопки (Сохранить/Поиск/Проверить)
│   │   └── status_edit.py      # Статус-бар
│   ├── git/                    # Вкладка «Git»
│   │   ├── git_toolbar.py      # Кнопки Статус/Лог/Диф + ветка
│   │   ├── git_commit_panel.py # Панель коммита (Тип/Область/...)
│   │   ├── git_commit.py       # Логика коммита (do_commit, generate)
│   │   ├── git_commit_dialog.py# Диалог выбора файлов
│   │   ├── git_output.py       # Область вывода
│   │   ├── git_branches.py     # Ветки (создание/переключение)
│   │   ├── git_archive.py      # Архивация
│   │   ├── git_branch_indicator.py
│   │   └── git_ops_actions.py  # Проброс операций
│   ├── files_tab.py            # Вкладка «Файлы» (Проект/Vault)
│   ├── tests_tab.py            # Вкладка «Тесты»
│   ├── repos_tab.py            # Вкладка «Проекты»
│   ├── editor_tab.py           # Сборка вкладки «Редактор»
│   ├── settings_*_dialog.py    # Диалоги настроек
│   ├── restart_ui.py           # Мягкий перезапуск
│   ├── close_ui.py             # Закрытие
│   └── archive_tick.py         # Таймер архивации
│
├── tests/                      # Юнит-тесты (unittest, 874 теста)
├── vault/                      # Хранилище (вне Git, в .gitignore)
│   ├── instructions/           # Инструкции
│   ├── schemas/                # Схемы
│   ├── plans/                  # Планы, капсулы
│   ├── commands/               # Команды
│   └── capsules/               # Капсулы сессий
├── main.py                     # Точка входа
└── README.md, USER_GUIDE.md, CONVENTIONS.md, ARCHITECTURE.md
Ключевые модули
Ядро: core/
files.py — собирает список изменённых файлов через git status --porcelain.
Игнорирует .git, __pycache__, archives, vault. get_vault_files — для
дельта-архива (Git не видит vault/).

git_ops.py — все git-операции: has_commits, amend_commit_message, git_status,
git_status_porcelain, git_log, git_diff, git_current_branch, git_head_hash,
git_branch_list, git_branch_create, git_branch_switch, git_commit, git_ls_files,
git_show_file, git_commit_files, detect_scope, run_git_args. Префикс GIT_PREFIX
отключает экранирование не-ASCII путей (core.quotepath=false).

git_state.py — диагностика перед коммитом: has_changes, is_detached_head,
in_progress_operation (merge/rebase/cherry-pick/revert/am/bisect),
conflicted_files.

licensing.py — Free/Pro. Dev-режим (NGA_DEV=1 или dev.mode), проверка
Ed25519-подписи, срок действия (до конца дня expires), get_license_info.

projects.py — реестр проектов (projects.json), корзина (projects_trash.json),
архивация реестра, merge/scan/trash/restore/purge.

vault.py — Хранилище: split_front_matter, merge_front_matter, VaultManager
(list_items, get_types, create_file, create_empty, save_content).

word_exporter.py — export_to_docx(py_text, docx_path, title) через python-docx.
Страницы по заголовкам-разделителям или каждые 60 строк.

pdf_exporter.py — export_docx_to_pdf(docx_path, pdf_path) через LibreOffice
(soffice --headless --convert-to pdf). Возвращает (ok, message).

syntax_check.py + syntax/barrier.py — проверка синтаксиса
(collect_editor_errors, ensure_clean, check_changed_files). Барьер блокирует
сохранение/коммит/архивацию при ошибках.

Интерфейс: ui/
gui.py — главное окно, вкладки (Консоль, Тесты, Git, Файлы, Редактор, Проекты),
делегаты в модули (console_ui/, editor/, git/, menu.py, restart_ui.py,
close_ui.py, archive_tick.py).

menu.py — главное меню: Файл (Выход, Перезапуск, Экспорт в Word, Экспорт в PDF),
Правка (Вырезать/Копировать/Вставить, Выделить всё, Найти, Разбить по 80
символов, Корзина), Настройки (Коммит, Архивация, Интерфейс, Сброс), Архивация
(дельта/полная), Помощь.

editor/editable.py — контроллер редактора: сохранение, поиск, проверка
синтаксиса, переход на строку, форматирование (Markdown/визуальные теги),
«Разбить по 80», экспорт в Word (export_to_word), экспорт в PDF (export_to_pdf).

git/git_commit.py — логика коммита: do_commit, check_git_state_before_commit,
continue_commit, run_tests_for_commit (тесты перед коммитом),
ask_files_for_commit (выборочный staging через диалог).

editor/preview.py — tk.Text с методом _extract_body() (отрезает служебную шапку
пути/кодировки).

Как это работает вместе (Пример: коммит через GUI)
Пользователь заполняет Тип/Область/Заголовок/Тело в панели git_commit_panel.py,
нажимает «Создать».

do_commit (в git_commit.py) собирает CC-сообщение, проверяет scope и форму.

Если включён tests_before_commit — run_tests_for_commit запускает python
tests/run_tests.py в фоне. При падении тестов коммит отменяется.

continue_commit:

check_git_state_before_commit (если git_status_check): блокирует при
merge/rebase/конфликтах, спрашивает про detached HEAD, блокирует при
has_changes=False;

ask_files_for_commit (если confirm_before_commit): диалог выбора файлов
(выборочный staging);

барьер синтаксиса (check_changed_files);

git_ops.git_commit(header, body, files=...): git add -A (или git add -- <files>)
+ git commit.

on_commit_result: вывод в git_output, обновление версий
(version_service.update_versions_after_commit).

Работа с Vault
Папка vault/ — хранилище инструкций и капсул. Она не в Git (добавлена в
.gitignore).

Файлы в Vault имеют YAML-заголовок:

---
id: 123
title: Название
category: capsules
---
split_front_matter в core/vault.py отрезает YAML, чтобы редактор показывал только текст.

#### Как добавить новую функцию (Алгоритм)
Ядро (core/) — чистая функция/класс, без tkinter.

Тесты (tests/) — юнит-тест (unittest, tempfile). Убедиться, что проходит.

Контроллер (ui/.../editable.py или аналог) — метод, который берёт данные из UI,
передаёт в ядро, обновляет UI.

Интерфейс (ui/..._toolbar.py или ..._tab.py) — кнопка или поле.

Связка — в файле сборки (editor_tab.py) связать кнопку с методом через wire()
или лямбду.

#### Как работают тесты
Все тесты — в tests/.

#### Основной запуск:

cmd
python tests\run_tests.py
(кастомный раннер, 874 теста на 2026-11-07).

Точечный запуск модуля:

cmd
python -m unittest tests.test_licensing -v
Альтернатива:

cmd
python -m unittest discover -s tests -p "test_*.py" -q
Если тесты падают — коммит делать запрещено. В GUI есть чекбокс «Прогонять тесты
перед коммитом»: при падении коммит не создаётся (автоматический барьер).
Консоль — альтернатива, не «единственная истина».

#### Соглашения по коду
Логика — в core: если функция не рисует пиксели и не обрабатывает клики — она в core/.

Один файл — одна ответственность: не пихать всё в gui.py.

Чистые функции: принимать данные, возвращать результат, не менять глобальное состояние.

Docstrings: краткие для всех функций в core/.

Коммиты — Conventional Commits: feat, fix, docs, style, refactor, test, chore,
perf, build, ci, revert. Title в инфинитиве ≤ 50 символов, тело 300-350 символов
при нетривиальном изменении.

text

**Что было сделано:**
1. Полностью удален кусок с сырой таблицей «Было/Стало» и мусорные строки в конце.
2. Исправлена разметка блоков кода (````text`, ````cmd`, ````yaml`).
3. Обновлено количество тестов до 874.
4. В структуру `core/` добавлен `pdf_exporter.py`.
5. В `menu.py` и `editable.py` добавлено упоминание экспорта в PDF.