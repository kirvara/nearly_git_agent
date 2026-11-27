# Архитектура NearlyGitAgent

Этот документ — карта памяти для разработчиков и для самого автора.
Здесь описано, как устроен проект, где лежит логика и как связаны части системы.

Главный принцип: Ядро отдельно, UI отдельно

Логика (бизнес-правила) находится в папке core/. Интерфейс (кнопки, окна) — в
папке ui/. UI никогда не содержит логики, он только вызывает функции из core и
показывает результат.

### Структура проекта (актуально на 2026-11-26)

```
nearly_git_agent/
├── core/                     # Логика (не зависит от tkinter)
│   ├── agent.py              # Главный класс Agent, маршрутизация команд
│   ├── files.py              # Изменённые файлы (git status --porcelain)
│   ├── file_ops.py           # Чтение/запись файлов
│   ├── shell_ops.py          # Запуск shell-команд (run_command)
│   ├── ollama_client.py      # Обёртка Ollama API
│   ├── git_ops/              # git-операции (пакет)
│   │   ├── _base.py          # git (обёртка subprocess)
│   │   ├── status.py         # git_status, git_status_porcelain, git_diff, detect_scope
│   │   ├── branch.py         # git_current_branch, git_branch_list, git_branch_create, git_branch_switch
│   │   ├── commit.py         # git_commit, git_commit_files, git_ls_files, git_show_file, amend_commit_message
│   │   └── log.py            # git_log, has_commits
│   ├── git_state.py          # Диагностика перед коммитом (has_changes, detached HEAD, конфликты, in-progress)
│   ├── commit_helper.py      # Разбор ответа модели на поля коммита
│   ├── commit_areas.py       # Области коммита (scope)
│   ├── commit_validation.py  # Валидация CC-сообщений
│   ├── licensing.py          # Лицензии Free/Pro (Ed25519)
│   ├── projects.py           # Реестр проектов, корзина, архивация
│   ├── vault.py              # Хранилище (YAML front-matter)
│   ├── word_exporter.py      # Генерация .docx из текста
│   ├── pdf_exporter.py       # Генерация .pdf через LibreOffice
│   ├── settings.py           # Настройки
│   ├── journal.py            # Журнал архивации
│   ├── version_store.py      # Версии файлов
│   ├── version_service.py    # Обновление версий после коммита
│   ├── syntax_check.py       # Проверка синтаксиса (collect, ensure_clean)
│   ├── syntax/               # Пакет проверки (barrier.py и др.)
│   ├── archive_flow.py       # Оркестрация архивации (если есть)
│   ├── editor_search.py      # Поиск по тексту (если используется)
│   ├── console/              # Ядро вкладки «Консоль»
│   │   └── jobs.py           # Запуск процессов, JobHandle
│   └── restart/              # Мягкая перезагрузка
│
├── ui/                       # Интерфейс (Tkinter)
│   ├── gui.py                # Главное окно, вкладки
│   ├── menu.py               # Главное меню
│   ├── console_ui/           # Вкладка «Консоль»
│   │   ├── tab.py            # Сборка
│   │   ├── execute.py        # Выполнение команд
│   │   ├── find.py           # Поиск в выводе
│   │   ├── clipboard.py      # Контекстные меню
│   │   └── scroll.py         # Прокрутка
│   ├── editor/               # Вкладка «Редактор»
│   │   ├── editable.py       # Контроллер (связка тулбара и текста)
│   │   ├── preview.py        # tk.Text (отображение)
│   │   ├── editor_toolbar.py # Кнопки (Сохранить/Поиск/Проверить)
│   │   └── status_edit.py    # Статус-бар
│   ├── git/                  # Вкладка «Git»
│   │   ├── git_toolbar.py    # Кнопки Статус/Лог/Диф + ветка
│   │   ├── git_commit_panel.py # Панель коммита (Тип/Область/...)
│   │   ├── git_commit.py     # Логика коммита (do_commit, generate)
│   │   ├── git_commit_dialog.py # Диалог выбора файлов
│   │   ├── git_output.py     # Область вывода
│   │   ├── git_branches.py   # Ветки (создание/переключение), хоткеи в поле имени
│   │   ├── git_branch_indicator.py # Лейбл ветки (берёт agent.cwd)
│   │   ├── git_archive.py    # Архивация
│   │   ├── git_ops_actions.py # Проброс операций
│   │   └── commit/           # Подпакет коммита
│   │       ├── flow.py       # continue_commit
│   │       └── runner_tests.py # Прогон тестов перед коммитом (берёт agent.cwd)
│   ├── files_tab.py          # Вкладка «Файлы» (Проект/Vault)
│   ├── tests_tab.py          # Вкладка «Тесты» (берёт agent.cwd)
│   ├── repos_tab.py          # Вкладка «Проекты» (запоминает .last_project)
│   ├── editor_tab.py         # Сборка вкладки «Редактор»
│   ├── text_helpers.py       # Хоткеи и контекстное меню для Entry/Text/Combobox
│   ├── spinner.py            # Анимация «⏳»
│   ├── settings_*_dialog.py  # Диалоги настроек
│   ├── restart_ui.py         # Мягкий перезапуск
│   ├── close_ui.py           # Закрытие
│   ├── archive_tick.py       # Таймер архивации
│   └── help_window.py        # Окно справки (HelpWindow, показывает docs/help)
│
├── docs/help/                # Система справки (Markdown)
│   ├── index.md              # Главная страница справки
│   ├── console.md            # Обзор консоли (переходы на разделы)
│   ├── console_safe.md       # Раздел «Безопасные команды»
│   ├── console_changing.md   # Раздел «Заменяющие команды»
│   ├── console_dangerous.md  # Раздел «Опасные команды»
│   ├── console_utility.md    # Раздел «Служебные команды»
│   ├── console_branches.md   # Раздел «Ветви»
│   └── commands/             # Страницы команд
│       ├── clean.md          # git clean
│       ├── exit.md           # exit
│       ├── git-blame.md      # git blame
│       ├── git-branch.md     # git branch
│       ├── git-checkout.md   # git checkout
│       ├── git-commit.md     # git commit
│       ├── git-diff.md       # git diff
│       ├── git-fetch.md      # git fetch
│       ├── git-log.md        # git log
│       ├── git-merge.md      # git merge
│       ├── git-pull.md       # git pull
│       ├── git-push.md       # git push
│       ├── git-push-force.md # git push --force
│       ├── git-rebase.md     # git rebase
│       ├── git-reflog.md     # git reflog
│       ├── git-remote.md     # git remote
│       ├── git-reset-hard.md # git reset --hard
│       ├── git-restore.md    # git restore
│       ├── git-show.md       # git show
│       ├── git-stash.md      # git stash
│       ├── git-status.md     # git status
│       ├── git-switch.md     # git switch
│       ├── pokazhi.md        # русская команда «покажи»
│       ├── pomosh.md         # русская команда «помощь»
│       ├── predlozhi-kommit.md # предложение коммита
│       └── testy.md          # русская команда «тесты»
│
├── tests/                    # Юнит-тесты (unittest, 875+ тестов)
├── vault/                    # Хранилище (вне Git, в .gitignore)
│   ├── instructions/         # Инструкции
│   ├── schemas/              # Схемы
│   ├── plans/                # Планы, капсулы
│   ├── commands/             # Команды
│   └── capsules/             # Капсулы сессий
├── main.py                   # Точка входа
├── check_links.py            # Проверка ссылок в справке (формат, сбор ссылок)
├── fix_links.py              # Приведение ссылок справки к стандарту (разовая утилита)
├── check_targets.py          # Проверка существования целей ссылок
└── README.md, USER_GUIDE.md, CONVENTIONS.md, ARCHITECTURE.md
```

## Ключевые модули

### Ядро:

core/files.py — собирает список изменённых файлов через git status --porcelain.
Игнорирует .git, pycache, archives, vault. get_vault_files — для дельта-архива
(Git не видит vault/).

core/git_ops/ — все git-операции (пакет):
- status.py — has_commits, git_status, git_status_porcelain, git_log,
  git_diff, detect_scope.
- branch.py — git_current_branch, git_branch_list, git_branch_create,
  git_branch_switch.
- commit.py — git_commit, git_commit_files, git_ls_files, git_show_file,
  amend_commit_message.
- log.py — git_log, has_commits.
Префикс GIT_PREFIX (в _base.py) отключает экранирование не-ASCII путей
(core.quotepath=false).

core/git_state.py — диагностика перед коммитом: has_changes, is_detached_head,
in_progress_operation (merge/rebase/cherry-pick/revert/am/bisect),
conflicted_files.

core/licensing.py — Free/Pro. Dev-режим (NGA_DEV=1 или dev.mode), проверка
Ed25519-подписи, срок действия, get_license_info.

core/projects.py — реестр проектов (projects.json), корзина
(projects_trash.json), архивация реестра, merge/scan/trash/restore/purge.

core/vault.py — Хранилище: split_front_matter, merge_front_matter, VaultManager
(list_items, get_types, create_file, create_empty, save_content).

core/word_exporter.py — export_to_docx через python-docx.
Страницы по заголовкам-разделителям или каждые 60 строк.

core/pdf_exporter.py — export_docx_to_pdf(docx_path, pdf_path) через LibreOffice
(soffice --headless --convert-to pdf). Возвращает (ok, message).

core/syntax_check.py + syntax/barrier.py — проверка синтаксиса
(collect_editor_errors, ensure_clean, check_changed_files). Барьер блокирует
сохранение/коммит/архивацию при ошибках.

core/version_service.py — update_versions_after_commit (обновляет версии
файлов после коммита).

### Интерфейс:

ui/gui.py — главное окно, вкладки (Консоль, Тесты, Git, Файлы, Редактор,
Проекты), делегаты в модули. Единый источник правды для пути проекта:
self.project_root = Path(self.agent.cwd). Все вкладки берут контекст
проекта из agent.cwd.

ui/menu.py — главное меню: Файл (Выход, Перезапуск, Экспорт в Word, Экспорт в
PDF), Правка (Вырезать/Копировать/Вставить, Выделить всё, Найти, Разбить по 80
символов, Корзина), Настройки (Коммит, Архивация, Интерфейс, Сброс),
Архивация (дельта/полная), Помощь.

ui/editor/editable.py — контроллер редактора: сохранение, поиск, проверка
синтаксиса, переход на строку, форматирование (Markdown/визуальные теги),
«Разбить по 80», экспорт в Word (export_to_word), экспорт в PDF (export_to_pdf),
кнопка «Код» (apply_code_block).

ui/git/git_commit.py — логика коммита: do_commit, check_git_state_before_commit,
continue_commit, run_tests_for_commit (тесты перед коммитом),
ask_files_for_commit (выборочный staging через диалог).

ui/git/git_branch_indicator.py — лейбл текущей ветки. При cwd=None берёт
gui.agent.cwd / gui.project_root (а не os.getcwd()), поэтому показывает
ветку текущего проекта, а не NGA.

ui/git/git_branches.py — диалоги создания/переключения веток. Поле ввода
имени ветки использует ui/text_helpers.py (хоткеи Ctrl+C/V/X/A и контекстное
меню по правому клику).

ui/tests_tab.py — вкладка «Тесты». _active_project_root(gui) берёт
agent.cwd, поэтому запускает тесты текущего проекта, а не NGA.

ui/repos_tab.py — вкладка «Проекты». При переключении проекта
_save_last_project пишет путь в .last_project (для батника). Переключение
происходит через рестарт NGA с --cwd.

ui/text_helpers.py — утилиты для полей ввода:
- attach_entry_context_menu / attach_entry_copy_bindings — для tk.Entry.
- attach_context_menu / attach_copy_select_bindings — для tk.Text.
- attach_combobox_context_menu — для ttk.Combobox.
Хоткеи привязаны к keycode (86=V, 67=C, 88=X, 65=A), поэтому работают
в любой раскладке (русской и английской).

ui/editor/preview.py — tk.Text с методом _extract_body() (отрезает служебную
шапку пути/кодировки).

ui/help_window.py — окно справки: HelpWindow.open_section(root, section_name)
открывает страницу docs/help в отдельном Toplevel-окне (одно окно на раздел,
повторный вызов переиспользует существующее). Заголовок окна берётся из первой
строки файла.

Падение с AttributeError при клике по „Безопасные команды (SAFE)“» — исправлено:
в HelpWindow.open_section уже стоит правильный win._win.winfo_exists()

### Как это работает вместе (Пример: коммит через GUI)

Пользователь заполняет Тип/Область/Заголовок/Тело в панели git_commit_panel.py,
нажимает «Создать».

do_commit (в git_commit.py) собирает CC-сообщение, проверяет scope и форму.

Если включён tests_before_commit — run_tests_for_commit (в
ui/git/commit/runner_tests.py) запускает python tests/run_tests.py
в папке текущего проекта (gui.agent.cwd). При падении тестов коммит
отменяется.

continue_commit:
- check_git_state_before_commit (если git_status_check): блокирует при
  merge/rebase/конфликтах, спрашивает про detached HEAD, блокирует при
  has_changes=False;
- ask_files_for_commit (если confirm_before_commit): диалог выбора файлов
  (выборочный staging);
- барьер синтаксиса (check_changed_files);
- git_ops.git_commit(header, body, files=...): git add -A (или
  git add -- <files>) + git commit.

on_commit_result: вывод в git_output, обновление версий
(version_service.update_versions_after_commit).

### Работа с Vault

Папка vault/ — хранилище инструкций и капсул. Она не в Git (добавлена в
.gitignore). Файлы в Vault имеют YAML-заголовок (id, title, category).
split_front_matter в core/vault.py отрезает YAML, чтобы редактор показывал
только текст.

## Система справки (docs/help)

Справка — набор Markdown-страниц, которые открываются из меню «Помощь»
через ui/help_window.py. Состоит из обзорных страниц разделов в корне
(index.md, console.md, console_safe.md, console_changing.md,
console_dangerous.md, console_utility.md, console_branches.md) и страниц
команд в папке commands/.

Стандарт ссылок — путь от корня docs/help, в любом файле:
- страница команды — commands/<имя>.md;
- обзорная страница раздела — console_<тема>.md;
- префиксы ../ запрещены.

История: в ноябре 2026 утилитой fix_links.py приведены к стандарту 11 файлов
в commands/ (всего 154 ссылки). fix_links.py — разовая утилита, не часть
проекта; после стабилизации структуры справки её можно удалить.

Инструменты проверки (запуск из корня проекта):
- python check_links.py — собирает все ссылки в docs/help, печатает пары
  «файл -> цель» с итоговым числом;
- python check_targets.py — проверяет, что каждая цель ссылки существует;
  недостающие выводит строками «НЕТ ФАЙЛА: <путь>».

Известные ограничения:
- окно справки показывает Markdown как простой текст: заголовки, жирный
  шрифт и блоки кода не рендерятся (решётки, звёздочки и бэктики видны как есть);

### Справка, ссылки (решения 2026-11-27):
- Самоссылки в строке 2 страниц git-diff/git-log/git-status —
  поле «Синонимы», это норма. Ожидаемое значение сканера — 3.
- Дубликаты ссылок в console_*.md (15 шт.) — осознанная навигация:
  сводная таблица + повтор в разделах. Не исправлять.
- Терминология: «сетевая ветка/репозиторий» вместо «удалённой»
  — слово «удалённый» двусмысленно в русском языке.
- Сканер tools/find_help_links.py — регуляторная проверка справки;
  референс нормы самоссылок и дубликатов — в его докстринге.
- Резервное решение (не реализовано): при росте числа самоссылок —
  пропускать строки с «Синонимы:» в сканере. Не подходит сейчас:
  поле «Синонимы» есть не на всех страницах с синонимичными командами.
- путь страницы в подвале окна справки (ui/help_window.py) — временная
  мера разработки: SHOW_PATH_IN_HELP = True. После отладки страниц
  выключить флагом. В .md-файлах ничего не хранится;

#### Справка закрывается тремя способами 
крестик, ссылка «Закрыть» в футере (внизу справа, над строкой пути) и Esc.
Все три ведут в HelpWindow._on_close — единая уборка. Ссылка в футере, а не в
навигационной строке: та прокручивается и отсутствует на index.md.

### Как добавить новую функцию (Алгоритм)

1. Ядро (core/) — чистая функция/класс, без tkinter.
2. Тесты (tests/) — юнит-тест (unittest, tempfile). Убедиться, что проходит.
3. Контроллер (ui/.../editable.py или аналог) — метод, который берёт данные
   из UI, передаёт в ядро, обновляет UI.
4. Интерфейс (ui/..._toolbar.py или ..._tab.py) — кнопка или поле.
5. Связка — в файле сборки (editor_tab.py) связать кнопку с методом.

## Как работают тесты

Все тесты — в tests/.

### Основной запуск:

python tests\run_tests.py

(кастомный раннер, 875+ тестов на 2026-11-16).

### Точечный запуск модуля:

python -m unittest tests.test_licensing -v

### Альтернатива:

python -m unittest discover -s tests -p "test_*.py" -q

Если тесты падают — коммит делать запрещено. В GUI есть чекбокс «Прогонять
тесты перед коммитом»: при падении коммит не создаётся (автоматический
барьер). Вкладка «Тесты» (ui/tests_tab.py) тоже запускает тесты текущего
проекта (через agent.cwd).

### Соглашения по коду

- Логика — в core: если функция не рисует пиксели и не обрабатывает клики —
  она в core/.
- Один файл — одна ответственность: не пихать всё в gui.py.
- Чистые функции: принимать данные, возвращать результат, не менять
  глобальное состояние.
- Docstrings: краткие для всех функций в core/.
- Коммиты — Conventional Commits: 11 типов (feat, fix, docs, style, refactor,
  test, chore, perf, build, ci, revert). Title в инфинитиве ≤ 50 символов,
  тело ≤ 72 символа в строке (300–350 символов при нетривиальном изменении).