"""Прогон тестов перед коммитом (обёртка над барьером)."""

from ui.git import test_barrier


def run_tests_for_commit(gui, done):
    """Барьер тестов перед коммитом: настройка, кэш, прогон.

    done(ok) зовётся синхронно (штамп свеж или настройка выключена)
    или позже из фонового воркера после прогона.
    done(False) — тесты упали или пользователь отказался.
    """
    test_barrier.ensure_tests(
        gui,
        enabled=bool(gui.settings_data.get('tests_before_commit', False)),
        command_name='коммит',
        on_ready=lambda: done(True),
        on_blocked=lambda: done(False),
        fail_message='ТЕСТЫ УПАЛИ. Коммит отменён.',
        switch_tab=True,
    )
