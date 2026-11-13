# Задачи для NearlyGitAgent

## Что сделано

> ⚠️ Раздел устарел (на момент ранних версий). Актуальное состояние —
> в контекст-капсулах `plans/` и в `git log`. Не обновляем здесь,
> чтобы не дублировать.

### Ядро (core/)
- `file_ops.py` — 9 тестов
- `shell_ops.py` — 6 тестов
- `git_ops.py` — функции: has_commits, get_last_commit_message,
amend_commit_message, git_status, git_log, git_diff, git_commit, detect_scope —
13 тестов
- `agent.py` — 11 команд: помощь, покажи, открой, измени, запусти,
обнови-коммит, git-статус, git-лог, git-диф, коммит, предложи-коммит, выход — 31
тест
- `ollama_client.py` — chat, list_models, check_connection,
generate_commit_proposal
- `commit_helper.py` — parse_commit_proposal — 9 тестов

### UI (ui/)
- `console.py` — консольный интерфейс
- `gui.py` — главное окно, вкладка «Консоль»
- `tests_tab.py` — вкладка «Тесты» (спиннер, RKM)
- `git_tab.py` — вкладка «Git»: Статус / Лог / Диф, панель коммита
(Тип/Область/Заголовок/Тело), «✨ Сгенерировать», «Создать»
- `text_helpers.py` — RKM и Ctrl+C/A для tk.Text
- `spinner.py` — анимированные точки
- `layout.py` — индикатор раскладки
- `sortable_treeview.py` — Treeview с сортировкой

### Инфраструктура
- `main.py` — точка входа (`--gui`)
- `run.bat`, `run_console.bat`, `check.bat`
- `tests/run_tests.py`
- `.aider.conf.yml`, `CONVENTIONS.md`
- `README.md`

### Тесты
Всего: ~50 тестов (31 в test_agent, 13 в test_git_ops, 9 в test_commit_helper,
10 в test_ollama_client), все проходят.

Запуск:
python tests\run_tests.py

## В работе

- **Подсветка поиска в Редакторе.** Найденная строка выделяется цветом,
  который сливается с цветом выделения блока (выделяешь диапазон, включающий
  найденную строку — не видно, где что). Решения (можно оба):
  - опытным путём подобрать цвет подсветки, контрастный цвету выделения;
  - снимать подсветку найденного при ЛКМ по свободной области (без кода),
    но НЕ очищать поле «Поиск».
  Где: `ui/editor/editor_toolbar.py` (search_entry), `ui/editor/*`.
  Ветка: `feat/editor-search` (от HEAD `feat/versioning`).

## Бэклог

### NGA
- [ ] **Дублирование «нечего коммитить».** `ui/git/git_commit_dialog.py:41`
  — своё `messagebox.showinfo('Информация', 'Нет изменений для коммита')`,
  перехватывает раньше `check_git_state_before_commit` и флага
`git_status_check`.
  Убрать окно из диалога (возвращать пустой список), чтобы единственной точкой
  решения была диагностика в `continue_commit`.
  **Тесты:** учесть перехват при `confirm_before_commit=True` (флаг не
  проверяется, пока диалог не пропустит). Добавить тест на
  `continue_commit`/`do_commit` с обоими `confirm_before_commit` и
  `git_status_check`.
- [ ] **core.quotepath** — кириллица в GUI. `git add` падает на путях
  (`\320\241...` → Invalid path). Нужен `core.quotepath=false` (или `-z`)
  для `git status` / `ls-files` / `show --name-only`.
- [ ] **Индикатор ветки не обновляется при смене вне GUI** →
  `<<NotebookTabChanged>>` → `refresh_branch_label`.
- [ ] **Поиск в Хранилище по содержимому** (сейчас только title,
  `core/vault.py:123`).
- [ ] **Раскладконезависимые Ctrl+C/V/X/A** — довести (наработка keycode в
  `ui/text_helpers.py`; на английской работает, на русской — ПКМ-меню).
- [ ] **Поле «Поиск» в тулбаре Редактора** (`ui/editor/editor_toolbar.py`,
  `search_entry`) — нет меню/Ctrl. Поле «Строка» (`line_entry`) не трогать.
- [ ] **Косметика вкладки «Git»** — убрать «Отдельно — Архив».
- [ ] **check_infinitive** — существительные на -ия/-ция («валидация») не
ловятся.
- [ ] **Тесты на барьер синтаксиса с коммитом** (UI, сейчас руками).
- [ ] **Старый бэклог:** вкладка «Ветки» с графом, `core/repo_ops.py`,
  вкладка «Репозитории», `git_branch_list` + upstream/ahead/behind,
  P-full-barrier, режимы консоли, многострочное тело коммита в GUI.

### home_accounting
- [ ] Защита от второго экземпляра (lock-файл, как `core/single_instance.py`).
- [ ] Календарь для поля «Дата» новой операции (сейчас только у «С:/По:»).
- [ ] Esc в DatePicker — `focus_force()` или `bind_all`.
- [ ] Импорт/экспорт CSV (не обязательно в v1).

## Ограничения

- НЕ менять работающие модули без необходимости
- Каждое изменение — отдельный коммит
- Тесты — unittest (не pytest)
- Русский язык в интерфейсе
- **Не коммитить без пройденных тестов**
- **Мелкие шаги** — один шаг = одно изменение

## Формат коммитов

`<type>(<scope>): <краткое описание>`

Тело 300-350 символов.

Типы: feat, fix, docs, test, refactor, chore, style, perf, build, ci, revert.