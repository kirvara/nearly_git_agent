# NearlyGitAgent — правила и соглашения

Документ для разработчиков и ИИ-ассистентов (Aider, Claude и др.),
работающих над проектом.

## О проекте
NearlyGitAgent — русскоязычный ассистент разработчика с графическим
интерфейсом. Помощник: чтение/изменение файлов, запуск тестов,
git-операции. Использует локальную модель через Ollama.

## Стиль кода
- Python 3.10+ (фактически разрабатывается на 3.11.9), UTF-8
- Отступы: 4 пробела
- Имена: snake_case / PascalCase
- Docstrings и комментарии: на русском
- Сообщения пользователю: на русском

## Язык интерфейса
Весь интерфейс — на русском:
- Приветствие: NearlyGitAgent v0.2
- Подсказки: Читаю файл..., Применяю изменения...
- Ответы: Готово, Ошибка, Отменено
- Команды — русские в консоли NGA (14 команд: помощь, файлы,
  тесты, git-статус, коммит, ветки, архивы и т.д.)

## Эмодзи
- В UI (Tkinter) эмодзи допустимы — используются в справке,
  кнопках, статусах (⛔, ⚠, ✨, 💾, 🔍, ⚙, ➕, ✎).
  В интерфейсе NGA они могут отображаться чёрно-белыми —
  это нормально.
- В subprocess-выводе (stdout/stderr команд, читаемых в CP866)
  эмодзи могут ломаться — для `run_command` и парсинга
  использовать ASCII.

## Безопасность и сеть
- Прямых сетевых API (запросов в интернет) проект не делает.
  Разрешено использовать локальные Python-библиотеки
  (python-docx, cryptography, встроенные модули).
- Публикация кода запрещена (проект не дошёл до стадии
  публикации). Не выкладывайте исходники в открытые
  репозитории и не передавайте третьим лицам.

## Архитектура (актуально на 2026-11-16)

core/ — бизнес-логика:
- agent.py — класс Agent, маршрутизация команд
- file_ops.py — чтение/запись файлов
- shell_ops.py — запуск shell-команд (run_command)
- ollama_client.py — обёртка Ollama API
- git_ops/ — git-операции (пакет: _base, status, branch,
  commit, log)
- git_state.py — диагностика перед коммитом (has_changes,
  detached HEAD, конфликты, in-progress операции)
- commit_helper.py — разбор ответа модели на поля коммита
- commit_areas.py, commit_validation.py — области и
  валидация CC-сообщений
- licensing.py — лицензии Free/Pro (Ed25519)
- projects.py — реестр проектов, корзина, архивация реестра
- vault.py — хранилище (YAML front-matter, .md/.json/.txt)
- word_exporter.py — генерация .docx из текста
- pdf_exporter.py — конвертация .docx в .pdf через LibreOffice
- settings.py, journal.py, version_store.py — настройки,
  журнал архивации, версии файлов
- version_service.py — обновление версий после коммита
- syntax_check.py, syntax/barrier.py — проверка синтаксиса
- console/ — ядро вкладки «Консоль» (jobs.py)
- restart/ — мягкая перезагрузка

ui/ — интерфейс (Tkinter):
- gui.py — главное окно, вкладки (единый источник правды —
  agent.cwd / project_root)
- menu.py — главное меню
- console_ui/ — вкладка «Консоль» (tab, execute, find,
  clipboard, scroll)
- editor/ — вкладка «Редактор» (editable, preview, toolbar)
- git/ — вкладка «Git» (toolbar, commit_panel, commit,
  commit_dialog, output, branches, archive,
  branch_indicator, commit/flow, commit/runner_tests)
- files_tab.py, tests_tab.py, repos_tab.py — вкладки
  «Файлы», «Тесты», «Проекты» (берут agent.cwd; repos_tab
  запоминает .last_project)
- text_helpers.py — хоткеи и контекстное меню для
  Entry/Text/Combobox (привязка по keycode)
- spinner.py — анимация точками (слово + «...», например «Идёт...»,
  «Выполняется...») для индикации выполнения
- settings_*_dialog.py — диалоги настроек
- restart_ui.py, close_ui.py, archive_tick.py — рестарт,
  закрытие, таймер архивации

main.py — точка входа.
tests/ — тесты (unittest, 875+ тестов на 2026-11-16).

## Зависимости
- python-docx>=1.0 — экспорт в Word (.docx).
  Установлено: 1.2.0.
- cryptography>=41 — Ed25519 для лицензий (Free/Pro).
  Установлено: 50.0.2.
- LibreOffice (системная, не Python) — требуется для
  экспорта в PDF (soffice --headless --convert-to pdf).

В проекте нет requirements.txt (на 2026-11-16). Зависимости
ставятся вручную. Зафиксировать их в requirements.txt —
отдельная задача.

## Как запускать тесты
Все тесты (через основной раннер):
```cmd
python tests\run_tests.py