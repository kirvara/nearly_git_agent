# -*- coding: utf-8 -*-
"""Разбор ответа модели на поля коммита Conventional Commits.

Использование:

    from core.commit_helper import parse_commit_proposal, generate_proposal

    # 1) Только парсинг (для тестов / уже готового ответа модели):
    result = parse_commit_proposal(model_response)

    # 2) Полный цикл: diff -> Ollama -> парсинг (то, что зовёт UI):
    proposal = generate_proposal(files_text, diff_text, agent)

    # result / proposal = {
    #     'type': 'feat',
    #     'scope': 'gui',
    #     'subject': 'вкладка «Git» — панель коммита',
    #     'body': 'Перестроена панель...',
    #     'explanation': 'Изменения касаются ui/git_tab.py...',
    #     'subject_full': 'feat(gui): вкладка «Git» — панель коммита',
    # }

Если поле не найдено — возвращается пустая строка.
Строки, не начинающиеся с известного маркера, игнорируются
(кроме многострочных BODY и EXPLANATION — см. ниже).

Нормализация (защита от типичных срывов небольших моделей):
- снимаются markdown-заборы (```);
- отбрасывается «болтовня» до первого известного маркера;
- SUBJECT обрезается до 50 символов по границе слова, снимается
  точка в конце, первая буква опускается (если не аббревиатура);
- SCOPE приводится к нижнему регистру и сверяется со словарём
  известных областей; незнакомый scope отбрасывается (пусто);
- пустой TYPE заменяется на 'chore';
- мусорный BODY ('(пусто)', 'n/a', 'none', '-', короче 15 символов)
  обнуляется;
- subject_full собирается ПОСЛЕ обрезки subject.
"""


# Известные типы CC
KNOWN_TYPES = (
    'feat', 'fix', 'docs', 'chore', 'refactor', 'test',
    'style', 'perf', 'build', 'ci', 'revert'
)

# Известные области проекта (для нормализации SCOPE).
# Если модель вернула что-то вне этого списка — scope отбрасывается,
# чтобы не тащить в коммит мусор вроде 'никакой' или 'UI'.
KNOWN_SCOPES = (
    'gui', 'git', 'core', 'tests', 'agent', 'settings',
    'editor', 'archive', 'bat', 'ollama', 'commit',
)

# Маркеры полей и соответствующие ключи результата.
_MARKERS = {
    'TYPE:': 'type',
    'SCOPE:': 'scope',
    'SUBJECT:': 'subject',
    'BODY:': 'body',
    'EXPLANATION:': 'explanation',
}

# Максимальная длина SUBJECT по правилам проекта.
SUBJECT_MAX_LEN = 50

# Минимальная длина BODY, чтобы считать его осмысленным.
BODY_MIN_LEN = 15

# Маркеры «пустого» BODY, которые модель иногда пишет словами.
_BODY_EMPTY_MARKERS = ('(пусто)', 'пусто', 'n/a', 'none', '-', '—')


def _strip_markdown_fences(text):
    """Убрать markdown-заборы ``` из ответа модели.

    Модель иногда оборачивает весь ответ в ```...``` или в ```text ...```.
    Заборы могут быть в начале/конце или вокруг отдельных блоков.
    Простейшая стратегия: удалить все строки, начинающиеся с ```,
    и срезать ведущие/хвостовые пустые строки.
    """
    if '```' not in text:
        return text
    lines = []
    for line in text.splitlines():
        if line.strip().startswith('```'):
            continue
        lines.append(line)
    return '\n'.join(lines).strip('\n')


def _drop_preamble(text):
    """Отбросить «болтовню» до первого известного маркера.

    Модель любит писать «Вот сообщение коммита:» перед полями.
    Если до первого маркера есть строки — они игнорируются.
    """
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        stripped = line.strip().upper()
        for marker in _MARKERS:
            if stripped.startswith(marker):
                return '\n'.join(lines[idx:])
    return text


def _normalize_type(raw_type):
    """Нормализовать TYPE: нижний регистр, проверка по KNOWN_TYPES."""
    t = (raw_type or '').lower().strip()
    if t in KNOWN_TYPES:
        return t
    return 'chore'


def _normalize_scope(raw_scope):
    """Нормализовать SCOPE: нижний регистр, словарь, фолбэк на пусто."""
    s = (raw_scope or '').strip().lower().replace(' ', '-')
    if not s:
        return ''
    if s in KNOWN_SCOPES:
        return s
    # Попытка мягкого совпадения: 'ui' -> 'gui', 'git-tab' -> 'git'
    for known in KNOWN_SCOPES:
        if known in s or s in known:
            return known
    # Незнакомый scope — лучше пусто, чем мусор.
    return ''


def _normalize_subject(raw_subject):
    """Нормализовать SUBJECT: обрезка до 50, снять точку, опустить букву."""
    s = (raw_subject or '').strip()
    if not s:
        return ''
    # Снять точку (и многоточие) в конце.
    s = s.rstrip('.…').strip()
    # Опустить первую букву, если это не аббревиатура (2+ заглавных подряд).
    if len(s) >= 2 and s[0].isupper() and not s[1].isupper():
        s = s[0].lower() + s[1:]
    # Обрезка до SUBJECT_MAX_LEN по границе слова.
    if len(s) > SUBJECT_MAX_LEN:
        cut = s[:SUBJECT_MAX_LEN]
        # Откатиться до последнего пробела, если он не слишком далеко.
        space = cut.rfind(' ')
        if space > SUBJECT_MAX_LEN // 2:
            cut = cut[:space]
        s = cut.rstrip(' ,;:.…') + '…'
    return s


def _normalize_body(raw_body):
    """Отбросить мусорный BODY; вернуть '' или очищенный текст."""
    b = (raw_body or '').strip()
    if not b:
        return ''
    low = b.lower()
    if low in _BODY_EMPTY_MARKERS:
        return ''
    if len(b) < BODY_MIN_LEN:
        return ''
    return b


def parse_commit_proposal(text):
    """Разобрать ответ модели на поля.

    Параметры:
    - text: строка с ответом модели в формате:
        TYPE: feat
        SCOPE: gui
        SUBJECT: ...
        BODY: ...
        EXPLANATION: ...

    Возвращает dict с ключами:
    - type, scope, subject, body, explanation
    - subject_full — собранный заголовок 'type(scope): subject' или 'type: subject'

    Нормализация полей выполняется здесь же (см. docstring модуля).
    """
    result = {
        'type': '',
        'scope': '',
        'subject': '',
        'body': '',
        'explanation': '',
        'subject_full': '',
    }

    if not text:
        return result

    # Предобработка: снять markdown-заборы, отбросить болтовню до маркера.
    cleaned = _strip_markdown_fences(text)
    cleaned = _drop_preamble(cleaned)

    lines = cleaned.splitlines()

    current_field = None
    buffer = []

    def flush():
        if current_field is None:
            return
        value = '\n'.join(buffer).strip()
        result[current_field] = value

    for line in lines:
        stripped = line.strip()
        matched = None
        upper = stripped.upper()
        for marker, field in _MARKERS.items():
            if upper.startswith(marker):
                matched = (field, stripped[len(marker):].strip())
                break

        if matched:
            flush()
            current_field, value = matched
            buffer = [value]
        else:
            if current_field is not None:
                # Продолжение предыдущего поля (многострочный BODY/EXPLANATION).
                buffer.append(line)

    flush()

    # Нормализация полей.
    result['type'] = _normalize_type(result['type'])
    result['scope'] = _normalize_scope(result['scope'])
    result['subject'] = _normalize_subject(result['subject'])
    result['body'] = _normalize_body(result['body'])

    # Сборка полного заголовка — ПОСЛЕ нормализации subject.
    subj = result['subject']
    if subj:
        if result['scope']:
            result['subject_full'] = f"{result['type']}({result['scope']}): {subj}"
        else:
            result['subject_full'] = f"{result['type']}: {subj}"
    else:
        result['subject_full'] = ''

    return result


def generate_proposal(files_text, diff_text, agent):
    """Сгенерировать CC-сообщение по diff через Ollama и распарсить.

    Параметры:
    - files_text: вывод `git status --porcelain` (может быть пустым).
    - diff_text:  объединённый вывод `git diff HEAD` + `git diff --cached`.
    - agent:      объект агента (gui.agent); из него берётся модель,
                  если в настройках указана `ollama_model`.

    Возвращает:
    - dict с полями коммита (см. parse_commit_proposal) — при успехе;
    - None — если diff пуст или модель не ответила.

    Импорт ollama_client — ленивый: модуль парсера не тянет сеть при импорте.
    """
    if not diff_text or not diff_text.strip():
        return None

    # Ленивый импорт: тесты, которые проверяют только парсер,
    # не должны поднимать сетевые зависимости.
    from core import ollama_client

    # Модель: из настроек агента, иначе дефолт из ollama_client.
    model = ollama_client.DEFAULT_MODEL
    try:
        settings = getattr(agent, 'settings_data', None) or {}
        model = settings.get('ollama_model') or model
    except Exception:
        pass

    raw = ollama_client.generate_commit_proposal(diff_text, model=model)
    if not raw:
        return None

    return parse_commit_proposal(raw)