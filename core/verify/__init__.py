# -*- coding: utf-8 -*-
"""Пакет версификации NearlyGitAgent (L2-L5).

Фасад: единый тип VerifyIssue/VerifyReport и точки входа проверок.
"""

from .base import VerifyIssue, VerifyReport, LEVEL_ERROR, LEVEL_WARNING, LEVEL_INFO
from .imports import check_imports
from .vault import check_vault
from .tests_runner import run_tests
from .style import check_style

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