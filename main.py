# -*- coding: utf-8 -*-
"""
NearlyGitAgent — точка входа.

Русский ИИ-агент для работы с кодом через локальную модель Ollama.

Запуск:
- python main.py          — консольный режим
- python main.py --gui    — графический режим (Tkinter)
"""

import sys
import os

# Добавить корень проекта в sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.agent import Agent
from core.ollama_client import check_connection, list_models
from ui.console import run_console
from core.single_instance import acquire_lock

def check_ollama():
    """Проверить доступность Ollama. Вывести сообщение, если нет."""
    print('Проверяю Ollama...')

    if not check_connection():
        print()
        print('=' * 60)
        print('  ОШИБКА: Ollama не запущена!')
        print('=' * 60)
        print()
        print('Запустите Ollama в отдельном окне:')
        print('   1. Откройте второе окно cmd')
        print('   2. Выполните: ollama serve')
        print('   3. Или запустите start_ollama.bat из папки проекта')
        print()
        input('Нажмите Enter для выхода...')
        return False

    models = list_models()
    if 'qwen2.5-coder:7b' not in models:
        print()
        print('=' * 60)
        print('  ВНИМАНИЕ: модель qwen2.5-coder:7b не найдена!')
        print('=' * 60)
        print()
        print('Доступные модели:', models if models else '(нет)')
        print()
        print('Установите модель:')
        print('   ollama pull qwen2.5-coder:7b')
        print()
        input('Нажмите Enter для выхода...')
        return False

    print('Ollama доступна. Модель: qwen2.5-coder:7b')
    print()
    return True


def main():
    """Запуск агента (консоль или GUI)."""
    use_gui = '--gui' in sys.argv

    try:
        if not check_ollama():
            return

        # Рабочая директория — корень проекта (где лежит main.py)
        project_root = os.path.dirname(os.path.abspath(__file__))
        agent = Agent(cwd=project_root)

        if use_gui:
            if not acquire_lock(project_root):
                print('Программа уже запущена.')
                input('Нажмите Enter для выхода...')
                return
            from ui.gui import run_gui
            run_gui(agent)
        else:
            run_console(agent)
    except Exception as e:
        print(f'Критическая ошибка: {e}')
        import traceback
        traceback.print_exc()
        input('Нажмите Enter для выхода...')


if __name__ == '__main__':
    main()