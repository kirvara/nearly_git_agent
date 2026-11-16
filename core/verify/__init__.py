# -*- coding: utf-8 -*-
"""Пакет версификации NearlyGitAgent (L2-L5).

Фасад: единый тип VerifyIssue/VerifyReport и точки входа проверок.
"""

from .base import LEVEL_ERROR, LEVEL_INFO, LEVEL_WARNING, VerifyIssue, VerifyReport
from .imports import check_imports
from .style import check_style
from .tests_runner import run_tests
from .vault import check_vault

__all__ = [
    'VerifyIssue',
    'VerifyReport',
    'LEVEL_ERROR',
    'LEVEL_WARNING',
    'LEVEL_INFO',
    'check_imports',
    'check_vault',
    'run_tests',
    'check_style',
]