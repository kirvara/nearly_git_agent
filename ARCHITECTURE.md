# Архитектура NearlyGitAgent


Этот документ — карта памяти для разработчиков и для самого автора.
Здесь описано, как устроен проект, где лежит логика и как связаны части системы.

Главный принцип: Ядро отдельно, UI отдельно

Логика (бизнес-правила) находится в папке core/. Интерфейс (кнопки, окна) — в
папке ui/. UI никогда не содержит логики, он только вызывает функции из core и
показывает результат.

<!-- include: arch/structure.md begin -->
### Структура проекта (актуально на 2026-12-13)


```
nearly_git_agent/
├── main.py                   # Точка входа
├── requirements.txt          # Зависимости
├── license.json              # Ключ лицензии
├── dev.mode                  # (?) маркер dev-режима лицензирования
├── nga.lock                  # маркер вкладки Проекты
├── settings.json             # Настройки
├── check.bat                 # (?) запуск проверок
├── restart_nga.bat           # Перезапуск NGA
├── run.bat                   # Запуск
├── run_console.bat           #  запуск в консольном режиме
├── run_check_style.bat       # прогон проверки стиля
├── start_ollama.bat          # Запуск Ollama
├── TASKS.bak                 # Бэклог в архиве не обновляется
├── ARCHITECTURE.md           # Канон архитектуры (этот документ)
├── CONVENTIONS.md            # Правила проекта (канон коммитов)
├── README.md
└── USER_GUIDE.md
│
├── core/                     # Логика (не зависит от tkinter)
│   ├── __init__.py
│   ├── agent.py              # Главный класс Agent, маршрутизация команд
│   ├── archive.py            # (?) общий модуль архивации
│   ├── archive_flow.py       # Оркестрация архивации
│   ├── archive_full.py       # (?) полная архивация (zip)
│   ├── archive_schedule.py   # (?) расписание архивации
│   ├── commit_areas.py       # Области коммита (scope)
│   ├── commit_helper.py      # Разбор ответа модели на поля коммита
│   ├── commit_validation.py  # Валидация CC-сообщений
│   ├── console/              # Ядро вкладки «Консоль»
│   │   ├── __init__.py
│   │   ├── commands.py       #  разбор команд консоли
│   │   ├── git_jobs.py       #  фоновые git-задания
│   │   ├── help.py           #  справка для консоли
│   │   └── jobs.py           # Запуск процессов, JobHandle
│   ├── editor_io.py          #  ввод-вывод текста редактора
│   ├── editor_search.py      # Поиск по тексту
│   ├── file_ops.py           # Чтение/запись файлов
│   ├── files.py              # Изменённые файлы (git status --porcelain)
│   ├── filetype.py           # определение типа файлов
│   ├── git_ops/              # git-операции (пакет)
│   │   ├── __init__.py
│   │   ├── _base.py          # git (обёртка subprocess), GIT_PREFIX
│   │   ├── branch.py         # git_current_branch, git_branch_list,
│   │   │                     #   git_branch_create, git_branch_switch
│   │   ├── commit.py         # git_commit, git_commit_files, git_ls_files,
│   │   │                     #   git_show_file, amend_commit_message
│   │   ├── commits.py        #  пакетная выборка коммитов
│   │   ├── graph.py          #  данные графа истории
│   │   ├── log.py            # git_log, has_commits
│   │   ├── merge.py          # merge-операции
│   │   └── status.py         # git_status, git_status_porcelain, git_diff,
│   │                         #   detect_scope
│   ├── git_state.py          # Диагностика перед коммитом (has_changes,
│   │                         #   detached HEAD, конфликты, in-progress)
│   ├── help_layout.py        # сборка страниц справки
│   ├── journal.py            # Журнал архивации для неудачных операций
│   ├── licensing.py          # Лицензии Free/Pro (Ed25519)
│   ├── linter.py             # линтер на базе ruff
│   ├── linter_barrier.py     # Барьер линтера (всегда strict)
│   ├── logger.py             # Журнал сессий (JSONL): старт/закрытие, чтение
│   ├── ollama_client.py      # Обёртка Ollama API
│   ├── pdf_exporter.py       # Генерация .pdf через LibreOffice
│   ├── projects/             # Реестр проектов (пакет, бывший projects.py)
│   │   ├── __init__.py
│   │   ├── _base.py          # общие утилиты пакета
│   │   ├── archive.py        # Архивация реестра
│   │   ├── model.py          # модель проекта
│   │   ├── registry.py       # Реестр проектов (projects.json)
│   │   ├── scan.py           # сканирование папок в проекты
│   │   ├── trash.py          # Корзина проектов (projects_trash.json)
│   │   ├── trash_io.py       # (?) низкоуровневое чтение/запись корзины
│   │   └── workspace.py      #  рабочая папка проекта
│   ├── restart/              # Мягкая перезагрузка
│   │   ├── __init__.py
│   │   ├── launcher.py       # запуск процесса
│   │   ├── state.py          #  состояние перезапуска
│   │   └── store.py          #  хранилище состояния
│   ├── rtf_saver.py          #  сохранение в .rtf
│   ├── search_cascade.py     # каскадный поиск
│   ├── settings.py           # Настройки
│   ├── shell_ops.py          # Запуск shell-команд (run_command)
│   ├── single_instance.py    # защита от второго экземпляра NGA
│   ├── syntax/               # Пакет проверки
│   │   ├── __init__.py
│   │   ├── barrier.py        # Барьер синтаксиса
│   │   ├── checks.py         # проверки
│   │   ├── editor.py         #  ошибки редактора
│   │   └── project.py        # проверка проекта
│   ├── syntax_check.py       # Проверка синтаксиса (collect, ensure_clean)
│   ├── vault.py              # Хранилище (YAML front-matter) + корзина VaultTrash
│   ├── verify/               # Пакет проверок кода
│   │   ├── __init__.py
│   │   ├── base.py           # база пакета
│   │   ├── imports.py        #  проверка импортов
│   │   ├── style.py          #  проверка стиля
│   │   ├── tests_runner.py   #  прогон тестов
│   │   └── vault.py          # проверка Vault
│   ├── version_service.py    # Обновление версий после коммита
│   ├── version_store.py      # Версии файлов
│   ├── versioning.py         # версионирование (общее)
│   ├── voice_commands.py     # Голосовые команды (ядро и тест готовы, UI отложен)
│   └── word_exporter.py      # Генерация .docx через python-docx
│
├── ui/                       # Интерфейс (Tkinter)
│   ├── __init__.py
│   ├── archive_tick.py       # Таймер архивации
│   ├── close_ui.py           # Закрытие
│   ├── console.py            # Терминальный режим (run_console.bat): CLI-цикл run_console(agent)
│   ├── console_ui/           # Вкладка «Консоль»
│   │   ├── __init__.py
│   │   ├── background.py     # фоновые задания
│   │   ├── clipboard.py      # Контекстные меню
│   │   ├── dialogs.py        # диалоги консоли
│   │   ├── execute.py        # Выполнение команд
│   │   ├── find.py           # Поиск в выводе
│   │   ├── scroll.py         # Прокрутка
│   │   └── tab.py            # Сборка
│   ├── editor/               # Вкладка «Редактор»
│   │   ├── __init__.py
│   │   ├── coding.py         # кодировки
│   │   ├── controller/       # Разбиение контроллера
│   │   │   ├── __init__.py
│   │   │   ├── delegates.py  #  делегаты
│   │   │   ├── file_ops.py   #  операции с файлами
│   │   │   ├── search.py     #  поиск
│   │   │   ├── syntax.py     #  синтаксис
│   │   │   └── wiring.py     #  связка обработчиков
│   │   ├── editable.py       # Контроллер (связка тулбара и текста)
│   │   ├── editor_main.py    #  главный виджет редактора
│   │   ├── editor_tab.py     # Сборка вкладки (переехал из ui/editor_tab.py)
│   │   ├── editor_toolbar.py # Кнопки (Сохранить/Поиск/Проверить)
│   │   ├── export/           # Экспорт (UI-слой)
│   │   │   ├── __init__.py
│   │   │   ├── pdf.py
│   │   │   ├── rtf.py        # экспорт в rtf
│   │   │   └── word.py
│   │   ├── formatting/       # Форматирование
│   │   │   ├── __init__.py
│   │   │   ├── helpers.py    # (?)
│   │   │   ├── markdown.py   # (?)
│   │   │   └── visual.py     # (?) визуальные теги
│   │   ├── highlight.py      #  подсветка кода в редакторе
│   │   ├── markdown_parser.py# Парсер Markdown (бэклог: кандидат в core/)
│   │   ├── preview/          # Отображение
│   │   │   ├── __init__.py
│   │   │   ├── builders.py   # (?)
│   │   │   ├── line_numbers.py # (?)
│   │   │   ├── panel.py      # (?)
│   │   │   ├── ruler.py      # вертикаль на 80-м символе
│   │   │   └── theme.py      # определение темы
│   │   ├── preview_tags.py   # (?) визуальные теги
│   │   ├── status_edit.py    # Статус-бар
│   │   └── versions.py       # версии файла в редакторе
│   ├── files_tab.py          # Вкладка «Файлы» (Проект/Vault)
│   ├── files_toolbar.py      # тулбар вкладки «Файлы»
│   ├── files_trash_dialog.py # (?) корзина файлов
│   ├── files_tree.py         # дерево файлов
│   ├── git/                  # Вкладка «Git»
│   │   ├── __init__.py
│   │   ├── commit/           # Подпакет коммита
│   │   │   ├── __init__.py
│   │   │   ├── flow.py       # continue_commit
│   │   │   ├── preconditions.py # (?)
│   │   │   └── runner_tests.py  # Прогон тестов перед коммитом (берёт agent.cwd)
│   │   ├── git_archive.py    # Архивация
│   │   ├── git_branch_indicator.py # Лейбл ветки (берёт agent.cwd)
│   │   ├── git_branches.py   # Ветки (создание/переключение), хоткеи в поле имени
│   │   ├── git_commit_dialog.py # Диалог выбора файлов
│   │   ├── git_commit_panel.py  # Панель коммита (Тип/Область/...)
│   │   ├── git_commit.py     # Логика коммита (do_commit, generate)
│   │   │                     #   [бэклог: сборка CC — кандидат в core/]
│   │   ├── git_graph_tree.py # граф коммитов
│   │   ├── git_ops_actions.py# Проброс операций
│   │   ├── git_output.py     # Область вывода
│   │   ├── git_tab.py        # сборка вкладки Git
│   │   ├── git_toolbar.py    # Кнопки Статус/Лог/Диф + ветка
│   │   └── test_barrier.py   # барьер тестов перед коммитом; события журнала
│                             #   barrier_run_start/end, barrier_skip_stamp,
│                             #   barrier_skip_other; штампы прогонов —
│                             #   tests_stamps.json (каталог данных агента)
│   ├── git_tab.py            # Тонкая надстройка над ui/git/git_tab.py
│   ├── gui.py                # Главное окно, вкладки
│   ├── h_scroll.py           # горизонтальная прокрутка
│   ├── help_window.py        # Окно справки (HelpWindow, показывает docs/help)
│   ├── layout.py             #  раскладка окна
│   ├── menu.py               # Главное меню
│   ├── repos_tab.py          # Вкладка «Проекты» (запоминает .last_project)
│   ├── restart_ui.py         # Мягкий перезапуск
│   ├── search_results_panel.py # панель результатов поиска каскадного поиска редактора
│   ├── settings_archive_dialog.py    # Диалог настроек: архивация
│   ├── settings_commit_dialog.py     # Диалог настроек: коммит
│   ├── settings_console_dialog.py    # Диалог настроек: консоль
│   ├── settings_interface_dialog.py  # Диалог настроек: интерфейс
│   ├── settings_linter_dialog.py     # Диалог настроек: линтер
│   ├── settings_reset_dialog.py      # Диалог настроек: сброс
│   ├── spinner.py            # Анимация «⏳»
│   ├── tests_tab.py          # Вкладка «Тесты» (берёт agent.cwd)
│   ├── text_helpers.py       # Хоткеи и контекстное меню для Entry/Text/Combobox
│   ├── vault_table.py        # Таблица Vault (на ядерной корзине)
│   └── widgets/              # Общие виджеты
│       ├── __init__.py
│       ├── error_list_dialog.py # (?)
│       └── error_list_format.py # (?) форматирование списка ошибок
│
├── docs/                     # Справка (Markdown)
│   └── help/
│       ├── index.md          # Главная страница справки
│       ├── console.md        # Обзор консоли (переходы на разделы)
│       ├── console_safe.md       # Раздел «Безопасные команды»
│       ├── console_changing.md   # Раздел «Заменяющие команды»
│       ├── console_dangerous.md  # Раздел «Опасные команды»
│       ├── console_utility.md    # Раздел «Служебные команды»
│       ├── console_branches.md   # Раздел «Ветви»
│       └── commands/             # Страницы команд
│           ├── clean.md, exit.md, git-blame.md, git-branch.md,
│           │   git-checkout.md, git-commit.md, git-diff.md, git-fetch.md,
│           │   git-log.md, git-merge.md, git-pull.md, git-push-force.md,
│           │   git-push.md, git-rebase.md, git-reflog.md, git-remote.md,
│           │   git-reset-hard.md, git-restore.md, git-show.md, git-stash.md,
│           │   git-status.md, git-switch.md,
│           │   pokazhi.md, pomosh.md, predlozhi-kommit.md, testy.md
│
├── tests/                    # Юнит-тесты (unittest, 1077 тестов)
│   ├── __init__.py
│   ├── run_tests.py          # Кастомный раннер
│   ├── cascade_search_checklist.md # Чек-лист каскадного поиска
│   ├── test_agent.py, test_archive_flow.py, test_archive_flow_syntax.py,
│   │   test_archive_schedule.py, test_archive.py,
│   │   test_commit_areas.py, test_commit_helper.py, test_commit_validation.py,
│   │   test_console_commands.py, test_console_git_jobs.py,
│   │   test_console_jobs.py, test_console_merge_hint.py,
│   │   test_editor_coding.py, test_editor_io.py, test_editor_save_block.py,
│   │   test_editor_search.py, test_editor_toolbar_search.py,
│   │   test_error_list_format.py, test_file_ops.py, test_files.py,
│   │   test_filetype.py, test_git_all_branches.py, test_git_branch_list.py,
│   │   test_git_branch_origin.py, test_git_commit_files.py,
│   │   test_git_commit_graph.py, test_git_commits_in_branch.py,
│   │   test_git_files_in_branch.py, test_git_ls_files.py,
│   │   test_git_merge_base.py, test_git_ops_branches.py, test_git_ops.py,
│   │   test_git_show_file.py, test_git_state.py, test_graph_render.py,
│   │   test_help_layout.py, test_highlight.py, test_journal.py,
│   │   test_licensing.py, test_logger.py, test_logger_marker.py,
│   │   test_markdown_parser.py,
│   │   test_ollama_client.py, test_pdf_exporter.py, test_projects.py,
│   │   test_restart_launcher.py, test_restart_state.py,
│   │   test_restart_store.py, test_restart_ui.py,
│   │   test_search_results_panel.py, test_settings.py, test_shell_ops.py,
│   │   test_single_instance.py, test_syntax_barrier.py,
│   │   test_syntax_check.py, test_vault_trash.py, test_vault.py,
│   │   test_verify_base.py, test_verify_imports.py, test_verify_style.py,
│   │   test_verify_tests_runner.py, test_verify_vault.py,
│   │   test_version_service.py, test_version_store.py,
│   │   test_versioning.py, test_voice_commands.py   # 67 тестовых модулей
│
├── tools/                    # Служебные утилиты (не часть приложения)
│   ├── auto_fix_and_commit.py # (?)
│   ├── check_lint.py          # Прогон линтера
│   ├── check_style.py         # Прогон стиля
│   ├── cleanup_vault_frontmatter.py # чистка YAML-шапок Vault
│   ├── find_help_links.py     # Сканер ссылок (регуляторная проверка справки)
│   ├── import_im_json.py      # импорт входящих файлов import/im
│   ├── keygen.py              # генерация ключей лицензий
│   ├── lexicon_changing.json  # (?) словарь
│   ├── private_key.pem        # Ключ Ed25519 (приватный — не для паблика)
│   ├── public_key.pem         # Ключ Ed25519 (публичный)
│   ├── remove_utf8_coding.py  # снятие coding-строк
│   ├── replace_from_manifest.ps1 # замена файлов по манифесту
│   ├── sort_im.py             #  сортировка import/im
│   └── view_vault_trash.py    # просмотр корзины Vault
│
├── archives/                 # Архивы (генерируются архиватором):
│                             #   delta-*.zip (~90 шт.), full-*.zip (~175 шт.)
├── resources/                # Ресурсы
│   ├── folder_closed.png     # Иконка закрытой папки
│   └── folder_open.png       # Иконка открытой папки

```

Хранилище (`vault/`) — вне Git (корзина тоже): личные заметки, схемы,
идеи, планы. Описание — в README.md. Капсулы не коммитим и не
предлагаем к коммиту.
<!-- include: arch/structure.md end -->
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
VaultManager (list_items, get_types, create_file, create_empty, save_content) и 
VaultTrash — корзина Хранилища (mark_deleted, list_deleted, changed_since_mark, purge)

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

## Слой ключей команд (добавлено 2026-12-05)

### Иерархия справки:

- раздел → команда → общая страница ключей команды → «команда + ключ» (пример использования)
- Ключи — подслой команды: в «Содержание» и категорийные списки не попадают.

### Геометрия:

- docs/help/commands/git-commit.md          — страница команды (где и жила)
- docs/help/commands/keys/commit.md         — общая страница ключей команды
- docs/help/commands/keys/commit_m.md       — ключ -m
- docs/help/commands/keys/commit_amend.md   — ключ --amend
  •  Страницы команд остаются в docs/help/commands/, где и жили; не переименовываются, дефисы в именах
      сохраняются (префикс git- однозначно отделяет страницу команды).
  •  Ключи — слоем ниже, в подпапке docs/help/commands/keys/.
  •  В keys/ имена файлов — без префикса команды, коллекция файлов у каждой команды своя.

### Правило именования файлов ключей:

  •  первое _ в имени отделяет команду от ключа;
  •  дефисы внутри имени ключа сохраняются как есть — ключ восстанавливается из имени файла однозначно, и
      наоборот;
  •  в commands/ дефисы остаются как есть (префикс git- отделяет страницу команды); в keys/ подчёркивание —
      единственный чёткий маркер границы «команда_ключ», чтобы ключи не путать с именами файлов в путях и с
      командами.
commit_m.md                   — ключ -m
commit_amend.md               — ключ --amend
branch_d.md                   — ключ -D
push_force-with-lease.md      — ключ --force-with-lease

### Шаблон страницы команды:

  •  шапка: Команда: / Синонимы: / Тип: / Категория:;
  •  секции: Что делает → Синтаксис → Ключи → Примеры → Когда осторожно (факультативно) → Что дальше
      (поглощает «См. также»);
  •  секция «Ключи» — одна ссылка на общую страницу ключей:
## Ключи
- [Ключи команды](commands/keys/commit.md)
  •  если ключей у команды нет — секция не создаётся;
  •  «То же через проброс» — факультативная секция для нативных команд.
Шаблон общей страницы ключей:

  •  заголовок # Ключи <команда>;
  •  список всех ключей команды ссылками, у каждого — краткая поясняющая строка;
  •  примеры живут только на страницах ключей;
  •  опасные ключи помечаются ⚠ прямо в списке;
  •  ссылка на команду: commands/<имя-команды>.md.

# Ключи git commit

- [-m](commands/keys/commit_m.md) — сообщение коммита (обязательный)
- [--amend](commands/keys/commit_amend.md) — перезаписать последний коммит ⚠

Шаблон страницы ключа («команда + ключ = пример использования»):

  •  заголовок: # <команда> <ключ>;
  •  Что делает — одно предложение;
  •  Пример использования — один вызов с комментарием;
  •  Когда осторожно — только для опасных ключей (⚠ + пояснение риска);
  •  Что дальше — обратные ссылки: к списку ключей
      (commands/keys/<команда>.md) и сама команда (commands/<имя-команды>.md).

Первоочередные опасные ключи:

--amend, reset --hard, push --force,
branch -D, switch --discard-changes, clean -f

### Ссылки в справке:
  •  все ссылки в страницах справки — относительно корня docs/help
      (модель сканера find_help_links.py), не относительно файла;
  •  в метках ссылок имя команды не писать (эвристика сканера):
      «Ключи команды», «к списку ключей» — имя команды живёт в обычном
      тексте рядом.


### Контроль целостности:
  •  после каждого шага — прогон tools/find_help_links.py;
  •  база (точка отсчёта): битых 0, самоссылок 3, дубликатов 17;
  •  самоссылки (строки «Синонимы») и дубликаты — существующий фон, в работу не берём.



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

### Справка закрывается тремя способами 
- крестик, 
- ссылка «Закрыть» в футере (внизу справа, над строкой пути)
- и Esc.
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

(кастомный раннер, 995 тестов на 2026-12-04).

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
<!-- include: arch/commit_format.md begin -->
# Формат коммитов

По конвенции, поля заполняются вручную на вкладке Git. Здесь же есть ряд барьеров.

## Коммиты

Коммиты создаются только через вкладку Git приложения NGA:
subject и тело заполняются в отдельных полях диалога коммита,
список файлов подтверждается по настройке. Терминальный путь —
запасной вариант на крайний случай, когда вкладка недоступна;
и там сообщение собирается так же: subject плюс тело.

Все сообщения коммитов следуют Conventional Commits.
Формат: `type(scope): subject`.


**Типы (12):** `feat, fix, docs, chore, refactor, test, style, perf, build, ci, revert, merge`

**Scope:** открытый словарь — короткие тематические слова (gui, git, core,
tests, agent, settings, editor, console, files, projects, licensing, archive,
vault, verify, ollama, restart, tools). Не файловые пути и не слова-слои
(«core», «ui»).

**Subject:** глагол в инфинитиве на русском («добавить», «исправить»), со
строчной буквы, без точки на конце, **лимит 50 символов без учёта префикса
`type(scope): `**.

**Тело:** 2–5 строк по ≤72 символа, простые предложения
(«Реализовано…», «Добавлено…»). Пустое тело ЗАПРЕЩЕНО
КАТЕГОРИЧЕСКИ: даже в тривиальных правках нужна минимум одна
строка пояснения. Правило обусловлено сложностью проекта и его
обучающей направленностью: без body ценность пояснений теряется —
приходится вытаскивать диффы, смотреть, читать, анализировать,
терять время.

**Выбор scope для смешанных диффов:** если изменения в разных областях служат
одной фиче — scope фичи (например, core/ + ui/ для архивов → `archive`); если
области не связаны — доминирующая по объёму область.

**Границы ответственности:** генератор предлагает только текст сообщения
одного коммита. Прогон тестов, разбиение несвязанных изменений на серию
коммитов и подтверждение списка файлов — уровень человека. Модель не
упоминает результаты тестов и не предлагает последовательность коммитов,
если это не запрошено явно.
<!-- include: arch/commit_format.md end -->

<!-- include: arch/relocations.md begin -->
### Бэклог переездов (утечки логики в ui/)

Канон: «UI не содержит логики». Ревизия 2026-12-04 нашла три файла-исключения;
переезд каждого — отдельная задача:

1. ui/editor/markdown_parser.py — парсер Markdown в ui/editor; кандидат
   в core/.
2. ui/git/git_commit.py — сборка CC-сообщения и проверки коммита в контроллере;
   кандидат в core/commit_helper / commit_validation.
3. ui/editor/editable.py — проверка .py-файлов живёт в контроллере редактора
   (заметка от 2026-10-19); кандидат в core/syntax/. Посмотреть скелетом
   при первом же подходе.
<!-- include: arch/relocations.md end -->