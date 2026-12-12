# core/commit_validation.py
"""Валидация сообщения коммита (Conventional Commits).

Лимиты согласованы со счётчиками панели коммита
(ui/git/git_commit_panel.py): subject ≤ 50, строка body ≤ 72.
"""

from core import settings as app_settings

SUBJECT_MAX = 50
BODY_LINE_MAX = 72


def get_commit_required_errors(subject, body):
    """Ошибки обязательных полей с учётом профиля.

    Единственная точка, где политика «что обязательно» соединяется
    с настройкой. Вызывается всеми входами в коммит (вкладка Git,
    консольная команда) перед git_commit.
    """
    body_required = app_settings.is_commit_body_required()
    return validate_commit_required(subject, body, body_required)


def validate_commit_required(subject, body, body_required=True):
    """Проверка обязательных полей коммита.

    subject — заголовок (проверяется непустота всегда).
    body    — тело коммита; проверяется, только если body_required.
    body_required — снимается профилем пользователя (настройка
    commit_body_required): тело коммита — его выбор.

    Возвращает список ошибок (пустой — поля валидны).
    Тексты обучающие: не только фиксируют отказ, но и подсказывают,
    как правильно заполнить поле. Пример заголовка намеренно
    в инфинитиве — согласуется с check_infinitive.
    """
    errors = []

    if not subject.strip():
        errors.append(
            'Заголовок коммита не может быть пустым. '
            'Пример: «исправить обработку пустых файлов».'
        )
    if body_required and not body.strip():
        errors.append(
            'Тело коммита (body) не может быть пустым. '
            'Опишите коротко, что сделано и зачем — '
            '2–3 строки после заголовка.'
        )

    return errors

def validate_commit_message(
    subject, body, subject_max=SUBJECT_MAX, body_line_max=BODY_LINE_MAX
):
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
