# core/commit_validation.py
"""Валидация сообщения коммита (Conventional Commits).

Лимиты согласованы со счётчиками панели коммита
(ui/git/git_commit_panel.py): subject ≤ 50, строка body ≤ 72.
"""

SUBJECT_MAX = 50
BODY_LINE_MAX = 72


def validate_commit_message(subject, body, subject_max=SUBJECT_MAX, body_line_max=BODY_LINE_MAX):
    """Вернуть список ошибок (пустой — сообщение валидно).

    subject — заголовок без префикса type(scope): (как в поле «Заголовок»).
    body    — многострочный текст тела (пустые строки пропускаются).
    """
    errors = []

    if len(subject) > subject_max:
        errors.append(
            f'Заголовок длиннее {subject_max} символов '
            f'(сейчас {len(subject)}).'
        )

    for i, line in enumerate(body.splitlines(), start=1):
        if not line.strip():
            continue
        if len(line) > body_line_max:
            errors.append(
                f'Строка {i} тела длиннее {body_line_max} символов '
                f'(сейчас {len(line)}).'
            )

    return errors
# Инфинитивные окончания. Если слово на них заканчивается — это
# инфинитив, претензий нет. Проверяется ДО эвристики, иначе все
# нормальные инфинитивы (добавить, исправить) ложно помечаются.
_INFINITIVE_SUFFIXES = ('ться', 'ть', 'ти', 'чь')

# Окончания не-инфинитивных форм: прошедшее, 3-е лицо, причастия.
_NON_INFINITIVE_SUFFIXES = (
    'ла', 'ло', 'ли', 'л',
    'ет', 'ит', 'ют', 'ят', 'ат', 'ут',
    'на', 'но', 'ны', 'н',
)

# «База» явных не-инфинитивных форм. Сравнение — по первому слову
# subject в нижнем регистре. Срабатывание даёт более настойчивое
# предупреждение, чем эвристика.
_NON_INFINITIVE_BASE = frozenset({
    'добавил', 'добавила', 'добавило', 'добавили',
    'исправил', 'исправила', 'исправило', 'исправили',
    'изменил', 'изменила', 'изменило', 'изменили',
    'удалил', 'удалила', 'удалило', 'удалили',
    'обновил', 'обновила', 'обновило', 'обновили',
    'добавляет', 'добавят', 'исправляет', 'исправят',
    'изменяет', 'изменят', 'удаляет', 'удалят',
    'обновляет', 'обновят',
    'добавлено', 'исправлено', 'изменено', 'удалено', 'обновлено',
})


def _first_word_lower(subject):
    parts = subject.strip().split()
    return parts[0].lower() if parts else ''


def _is_latin(word):
    return bool(word) and all(
        ('a' <= c <= 'z') or ('A' <= c <= 'Z') for c in word
    )


def check_infinitive(subject):
    """Предупреждения по инфинитиву. Пустой список — претензий нет.

    Латиница пропускается: английский инфинитив = словарная форма,
    проверка «на -ть» к нему неприменима.
    """
    first = _first_word_lower(subject)
    if not first or _is_latin(first):
        return []

    # Явный инфинитив — не придираемся.
    if any(first.endswith(s) for s in _INFINITIVE_SUFFIXES):
        return []

    # База явных не-инфинитивных форм.
    if first in _NON_INFINITIVE_BASE:
        return [
            f'«{first}» — не инфинитив. По CC нужен инфинитив '
            f'(например, «добавить», «исправить»).'
        ]

    # Эвристика по окончаниям.
    for suf in _NON_INFINITIVE_SUFFIXES:
        if len(first) > len(suf) + 1 and first.endswith(suf):
            return [
                f'Похоже, «{first}» не в инфинитиве '
                f'(окончание «-{suf}»). По CC нужен инфинитив.'
            ]

    return []