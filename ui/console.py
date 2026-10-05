# -*- coding: utf-8 -*-
"""
Консольный интерфейс NearlyGitAgent (русский).

Функции:
- run_console(agent) — главный цикл консоли
"""


BANNER = """
============================================================
  NearlyGitAgent v0.1 — русский ИИ-агент для работы с кодом
============================================================
Введите 'помощь' для списка команд.
Введите 'выход' для завершения.
"""


def run_console(agent):
    """
    Главный цикл консольного интерфейса.
    
    Параметры:
    - agent: экземпляр класса Agent
    """
    print(BANNER)

    while agent.running:
        try:
            user_input = input('> ')
        except (EOFError, KeyboardInterrupt):
            print()
            print('Прервано пользователем. Выход.')
            break

        if not user_input.strip():
            continue

        try:
            result = agent.execute(user_input)
        except Exception as e:
            result = f'Ошибка: {e}'

        if result:
            print(result)