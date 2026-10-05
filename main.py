# -*- coding: utf-8 -*-
"""
NearlyGitAgent — точка входа.

Русский ИИ-агент для работы с кодом через локальную модель Ollama.
"""

import sys
import os

# Добавить корень проекта в sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.agent import Agent
from ui.console import run_console


def main():
    """Запуск агента."""
    try:
        agent = Agent()
        run_console(agent)
    except Exception as e:
        print(f'Критическая ошибка: {e}')
        import traceback
        traceback.print_exc()
        input('Нажмите Enter для выхода...')


if __name__ == '__main__':
    main()