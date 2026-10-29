# -*- coding: utf-8 -*-
"""Базовые типы версификации: VerifyIssue и VerifyReport.

Не зависят от конкретной проверки (vault/imports/style/tests),
чтобы UI и хуки коммита/архивации отображали ошибки единообразно.
"""

from dataclasses import dataclass, field
from typing import List

LEVEL_ERROR = 'error'
LEVEL_WARNING = 'warning'
LEVEL_INFO = 'info'

_VALID_LEVELS = (LEVEL_ERROR, LEVEL_WARNING, LEVEL_INFO)


@dataclass
class VerifyIssue:
    """Одна найденная проблема версификации."""
    level: str
    code: str
    path: str
    message: str
    line: int = 0

    def __post_init__(self):
        """Проверить корректность уровня."""
        if self.level not in _VALID_LEVELS:
            raise ValueError(f'Недопустимый уровень: {self.level!r}')

    def __str__(self) -> str:
        """Человекочитаемое представление (для логов и UI)."""
        loc = f'{self.path}:{self.line}' if self.line else self.path
        return f'[{self.level}] {self.code} {loc}: {self.message}'


@dataclass
class VerifyReport:
    """Результат одной или нескольких проверок."""
    issues: List[VerifyIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Истина, если нет ни одной ошибки уровня error."""
        return not any(i.level == LEVEL_ERROR for i in self.issues)

    def count_by_level(self) -> dict:
        """Количество проблем по уровням."""
        counts = {LEVEL_ERROR: 0, LEVEL_WARNING: 0, LEVEL_INFO: 0}
        for i in self.issues:
            counts[i.level] = counts.get(i.level, 0) + 1
        return counts

    def extend(self, other: 'VerifyReport') -> None:
        """Добавить проблемы из другого отчёта."""
        self.issues.extend(other.issues)