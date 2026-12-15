"""
NearlyGitAgent — точка входа.

Русский ИИ-агент для работы с кодом через локальную модель Ollama.

Запуск:
- python main.py          — консольный режим
- python main.py --gui    — графический режим (Tkinter)
"""

import os
import sys

# Добавить корень проекта в sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core import logger as session_logger
from core.agent import Agent
from core.ollama_client import DEFAULT_MODEL, ensure_ollama
from core.single_instance import acquire_lock
from ui.console import run_console


def check_ollama(model=DEFAULT_MODEL):
    """
    Убедиться, что Ollama доступна и модель на месте.

    Пытается автоматически запустить `ollama serve`, если сервер не отвечает.
    Возвращает True, если можно продолжать работу.
    """
    print('Проверяю Ollama...')

    status = ensure_ollama(model=model)

    if status.ready:
        if status.started_by_us:
            print('Ollama была запущена автоматически.')
        elif status.already_running:
            print('Ollama уже работает.')
        print(f'Ollama доступна. Модель: {model}')
        print()
        return True

    # Что-то не так — объясняем понятно
    print()
    print('=' * 60)
    if status.reason and 'model' in status.reason:
        print(f'  ВНИМАНИЕ: модель {model} не найдена!')
        print('=' * 60)
        print()
        print('Установите модель:')
        print(f'   ollama pull {model}')
    elif status.reason and 'port 11434' in status.reason:
        print('  ОШИБКА: порт Ollama занят зависшим процессом')
        print('=' * 60)
        print()
        print('Скорее всего, висит "ollama app.exe" из трея.')
        print('Лечение:')
        print('   taskkill /IM "ollama app.exe" /F')
        print('   Затем перезапустите NearlyGitAgent.')
    elif status.reason and 'not found on PATH' in status.reason:
        print('  ОШИБКА: Ollama не установлена')
        print('=' * 60)
        print()
        print('Скачайте и установите Ollama:')
        print('   https://ollama.com/download')
    else:
        print('  ОШИБКА: Ollama недоступна')
        print('=' * 60)
        print()
        if status.reason:
            print(f'Причина: {status.reason}')
        print()
        print('Попробуйте вручную:')
        print('   ollama serve')

    print()
    input('Нажмите Enter для выхода...')
    return False

def _parse_cwd_arg():
    """Путь проекта из аргумента --cwd, если задан и существует."""
    args = sys.argv[1:]
    if '--cwd' in args:
        idx = args.index('--cwd')
        if idx + 1 < len(args):
            path = args[idx + 1]
            if os.path.isdir(path):
                return os.path.abspath(path)
            print(f'Предупреждение: --cwd {path} — папка не найдена, '
                  f'используется проект NGA.')
    return None


def main():
    """Запуск агента (консоль или GUI)."""
    use_gui = '--gui' in sys.argv

    try:
        if not check_ollama():
            return

        # Корень проекта: из --cwd, иначе — папка main.py (сам NGA).
        project_root = _parse_cwd_arg() or os.path.dirname(
            os.path.abspath(__file__)
        )
        agent = Agent(cwd=project_root)        

        # Настройки — в целевом проекте, а не в папке NGA.
        from core import settings as app_settings
        app_settings.set_default_root(project_root)
 
        # Журнал сессий: событие session_start в проекте.
        # session_id сохраняем на агенте — close_ui запишет
        # session_close при выходе.
        rec = session_logger.start_session()
        agent.session_id = (rec or {}).get('detail', {}).get(
            'session_id')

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
