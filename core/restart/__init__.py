"""Пакет core.restart: состояние, store, preflight, launcher (без tkinter).

Мягкая перезагрузка приложения:
- state.py    — RestartState + сериализация;
- store.py    — атомарное сохранение/потребление state-файла;
- launcher.py — перезапуск процесса (os.execv + fallback).
"""