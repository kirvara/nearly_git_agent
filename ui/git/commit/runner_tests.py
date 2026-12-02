"""Прогон тестов перед коммитом (обёртка над барьером)."""

from ui.git import test_barrier


def run_tests_for_commit(gui, cc_message):
    """Барьер тестов для коммита: настройка, кэш, прогон.

    Провал тестов отменяет коммит (как и раньше). Успех или валидный
    кэш — продолжение через continue_commit.
    """
    from ui.git.commit.flow import continue_commit

    def on_ready():
        continue_commit(gui, cc_message)

    def on_blocked():
        gui.status_bar.config(text='Тесты упали. Коммит отменён.')

    test_barrier.ensure_tests(
        gui,
        enabled=bool(gui.settings_data.get('tests_before_commit', False)),
        command_name='коммит',
        on_ready=on_ready,
        on_blocked=on_blocked,
        fail_message='ТЕСТЫ УПАЛИ. Коммит отменён.',
        switch_tab=True,
    )
