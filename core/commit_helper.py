# -*- coding: utf-8 -*-
"""Разбор ответа модели на поля коммита Conventional Commits.

Использование:

    from core.commit_helper import parse_commit_proposal
    result = parse_commit_proposal(model_response)
    # result = {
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
"""


# Известные типы CC
KNOWN_TYPES = (
    'feat', 'fix', 'docs', 'chore', 'refactor', 'test',
    'style', 'perf', 'build', 'ci', 'revert'
)


def parse_commit_proposal(text):
    """
    Разобрать ответ модели на поля.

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

    lines = text.splitlines()

    # Простой разбор: ищем строки, начинающиеся с маркера
    # BODY и EXPLANATION могут быть многострочными — продолжаем до следующего маркера.
    current_field = None
    buffer = []

    def flush():
        if current_field is None:
            return
        value = '\n'.join(buffer).strip()
        result[current_field] = value

    markers = {
        'TYPE:': 'type',
        'SCOPE:': 'scope',
        'SUBJECT:': 'subject',
        'BODY:': 'body',
        'EXPLANATION:': 'explanation',
    }

    for line in lines:
        stripped = line.strip()
        matched = None
        for marker, field in markers.items():
            if stripped.upper().startswith(marker):
                matched = (field, stripped[len(marker):].strip())
                break

        if matched:
            flush()
            current_field, value = matched
            buffer = [value]
        else:
            if current_field is not None:
                # Продолжение предыдущего поля
                buffer.append(line)

    flush()

    # Нормализуем type
    t = result['type'].lower().strip()
    if t not in KNOWN_TYPES:
        t = 'chore' if t else ''
    result['type'] = t

    # Нормализуем scope — без пробелов
    result['scope'] = result['scope'].strip().replace(' ', '-')

    # Собираем полный заголовок
    subj = result['subject'].strip()
    if subj:
        if result['scope']:
            result['subject_full'] = f"{result['type']}({result['scope']}): {subj}"
        elif result['type']:
            result['subject_full'] = f"{result['type']}: {subj}"
        else:
            result['subject_full'] = subj

    return result