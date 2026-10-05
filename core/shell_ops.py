# -*- coding: utf-8 -*-
"""
Модуль запуска shell-команд для NearlyGitAgent.

Предоставляет функции:
- run_command(cmd) — запустить команду, вернуть вывод
"""

import subprocess


def run_command(cmd, timeout=30, cwd=None):
    """
    Запустить shell-команду.
    
    Параметры:
    - cmd: строка с командой или список аргументов
    - timeout: таймаут в секундах (по умолчанию 30)
    - cwd: рабочая директория (по умолчанию — текущая)
    
    Возвращает:
    - dict с ключами:
        'success'    — True/False
        'stdout'     — стандартный вывод
        'stderr'     — вывод ошибок
        'returncode' — код возврата (-1 при таймауте)
    """
    if isinstance(cmd, str):
        shell = True
    else:
        shell = False

    try:
        result = subprocess.run(
            cmd,
            shell=shell,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=timeout,
            cwd=cwd
        )
        return {
            'success': result.returncode == 0,
            'stdout': result.stdout,
            'stderr': result.stderr,
            'returncode': result.returncode
        }
    except subprocess.TimeoutExpired:
        return {
            'success': False,
            'stdout': '',
            'stderr': f'Команда превысила таймаут {timeout} сек',
            'returncode': -1
        }
    except FileNotFoundError as e:
        return {
            'success': False,
            'stdout': '',
            'stderr': f'Команда не найдена: {e}',
            'returncode': -1
        }
    except Exception as e:
        return {
            'success': False,
            'stdout': '',
            'stderr': f'Ошибка: {e}',
            'returncode': -1
        }