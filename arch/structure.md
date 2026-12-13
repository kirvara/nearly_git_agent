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
