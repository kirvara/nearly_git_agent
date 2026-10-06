Задачи для Aider — NearlyGitAgent
Что уже сделано (не трогать)
core/file_ops.py — 9 тестов

core/shell_ops.py — 6 тестов

core/git_ops.py — 6 тестов

core/agent.py — 13 тестов

core/ollama_client.py — тестов нет

ui/console.py — работает

main.py — работает

Всего: 34 теста, все проходят.

Запуск тестов:
python tests\run_tests.py

Задачи для Aider (по приоритету)
Приоритет 1: Простые
Создать README.md

Краткое описание проекта

Установка (pip install не требуется — только stdlib)

Требования: Ollama + qwen2.5-coder:7b

Запуск: python main.py

Список 6 команд

Пример работы

Создать .gitignore-обновление (если нужно)

Приоритет 2: Средние
Создать tests/test_ollama_client.py

Тесты: check_connection(), list_models(), chat()

chat() — сложно тестировать (требует Ollama) — использовать mock или skip

check_connection() и list_models() — работают, если Ollama запущен

Добавить команду git-статус

В core/git_ops.py: функция git_status()

В core/agent.py: команда "git-статус"

Тесты в tests/test_git_ops.py и tests/test_agent.py

Приоритет 3: Дополнительные
Добавить команду git-лог

В core/git_ops.py: функция git_log(n=10)

В core/agent.py: команда "git-лог"

Добавить команду git-диф

В core/git_ops.py: функция git_diff()

В core/agent.py: команда "git-диф"

## Будущие улучшения (после MVP)

- Расширить команду `покажи <файл>`:
  - `покажи <файл> N` — первые N строк
  - `покажи <файл> X Y` — строки с X по Y
  - Формат вывода: номер строки + содержимое


Ограничения
НЕ менять core/file_ops.py

НЕ менять core/shell_ops.py

НЕ менять тесты, которые проходят

Каждое изменение — отдельный коммит

Тесты — unittest (не pytest)

Русский язык в интерфейсе

Формат коммитов
feat(область): краткое описание

Тело 300-350 символов.

Типы: feat, fix, docs, test, refactor, chore.