# -*- coding: utf-8 -*-
"""
Модуль работы с Ollama API для NearlyGitAgent.

Предоставляет функции:
- chat(prompt, model) — отправить запрос в Ollama, получить ответ
- list_models() — список доступных моделей
- check_connection() — проверить доступность Ollama
- generate_commit_proposal(diff_text) — сгенерировать CC-сообщение коммита по diff
- ensure_ollama(model) — убедиться, что Ollama доступна; при необходимости
  автоматически запустить `ollama serve` и дождаться готовности
"""

import json
import os
import shutil
import socket
import subprocess
import time
import urllib.request
import urllib.error
from dataclasses import dataclass
from typing import Optional


OLLAMA_URL = 'http://localhost:11434'
DEFAULT_MODEL = 'qwen2.5-coder:7b'

# Таймауты для ensure_ollama
PROBE_TIMEOUT = 5.0          # один HTTP-запрос
START_TIMEOUT = 15.0         # общее ожидание после запуска serve
POLL_INTERVAL = 1.5          # пауза между опросами

# Параметры генерации. Подобраны под qwen2.5-coder:7b для стабильного
# форматированного вывода (CC-коммиты). Дефолт Ollama (temperature=0.8,
# num_ctx=2048, num_predict=-1) даёт «сумбур», длинные заголовки и
# пустое/раздутое тело.
CHAT_TEMPERATURE = 0.1
CHAT_NUM_PREDICT = 400
CHAT_NUM_CTX = 4096
CHAT_TOP_P = 0.9

# Роль модели: точный генератор CC, без markdown и болтовни.
SYSTEM_PROMPT = (
    'You are a precise Conventional Commits generator. '
    'Output ONLY the requested fields, one per line, exactly as specified. '
    'No markdown fences, no preamble, no explanations, no extra text.'
)


# ==================== Результат ensure_ollama ====================

@dataclass
class OllamaStatus:
    """Результат ensure_ollama()."""
    ready: bool
    already_running: bool
    started_by_us: bool
    model_present: bool
    reason: Optional[str] = None


# ==================== Существующие функции ====================

def check_connection():
    """Проверить, доступен ли Ollama."""
    try:
        req = urllib.request.Request(f'{OLLAMA_URL}/api/tags', method='GET')
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError, TimeoutError):
        return False


def list_models():
    """Получить список доступных моделей. Возвращает список имён или []."""
    try:
        req = urllib.request.Request(f'{OLLAMA_URL}/api/tags', method='GET')
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            return [m['name'] for m in data.get('models', [])]
    except (urllib.error.URLError, OSError, json.JSONDecodeError, TimeoutError):
        return []


def chat(prompt, model=DEFAULT_MODEL, timeout=120):
    """
    Отправить запрос в Ollama и получить ответ.

    Параметры:
    - prompt: текст запроса (пользовательский промпт)
    - model: имя модели
    - timeout: таймаут HTTP-запроса в секундах

    Возвращает:
    - строку с ответом — при успехе
    - None — при ошибке
    """
    payload = {
        'model': model,
        'prompt': prompt,
        'system': SYSTEM_PROMPT,
        'stream': False,
        'options': {
            'temperature': CHAT_TEMPERATURE,
            'num_predict': CHAT_NUM_PREDICT,
            'num_ctx': CHAT_NUM_CTX,
            'top_p': CHAT_TOP_P,
        },
    }
    data = json.dumps(payload).encode('utf-8')

    try:
        req = urllib.request.Request(
            f'{OLLAMA_URL}/api/generate',
            data=data,
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            return result.get('response', '')
    except (urllib.error.URLError, OSError, json.JSONDecodeError, TimeoutError):
        return None


COMMIT_PROMPT_TEMPLATE = """You are generating a Conventional Commits message from a git diff.

STRICT OUTPUT FORMAT (one field per line, in this exact order):
TYPE: <one of: feat, fix, docs, chore, refactor, test, style, perf, build, ci, revert>
SCOPE: <one of: gui, git, core, tests, agent, settings, editor, archive, bat, ollama, commit — or empty>
SUBJECT: <imperative, lowercase first letter, max 50 chars, no trailing period, Russian or English>
BODY: <2-5 short lines, imperative, no fluff; leave empty if the change is trivial>
EXPLANATION: <1-2 sentences for review, Russian or English>

RULES:
- First line MUST start with "TYPE:".
- No markdown fences (no ```), no preamble, no "Here is the commit:".
- SUBJECT must be at most 50 characters and must not end with a period.
- BODY must be empty for trivial changes (typo, one-line fix, rename).
- SCOPE must be from the list above or empty. Do not invent scopes.
- TYPE must be one of the listed values exactly (not "feature", not "bugfix").

EXAMPLES:

--- Example 1 (small fix, no scope) ---
Diff:
-    return a + b
+    return a - b
Output:
TYPE: fix
SCOPE:
SUBJECT: исправить знак в вычислении суммы
BODY:
EXPLANATION: Исправлена ошибка: сумма вычислялась как разность.

--- Example 2 (feature with scope and body) ---
Diff:
+def create_full_archive(reason, now):
+    ...
+    return ArchiveResult(...)
Output:
TYPE: feat
SCOPE: archive
SUBJECT: добавить полный архив через gui
BODY: Реализован FullArchiver с обходом дерева и manifest.json.
Кнопка [📦 Полный архив] вызывает create_full_archive.
Полные архивы не ротируются.
EXPLANATION: Добавлен новый модуль core/archive_full.py и кнопка в тулбаре Git.

--- Example 3 (refactor with body) ---
Diff:
-    def git_tab(gui): ...  # 1015 lines
+    from ui.git.git_tab import build_git_tab
Output:
TYPE: refactor
SCOPE: git
SUBJECT: разбить git_tab на модули
BODY: Файл ui/git_tab.py разобран на пакет ui/git/.
Публичный API сохранён: build_git_tab.
EXPLANATION: Чистый рефакторинг без изменения поведения.

=== GIT DIFF ===
{diff}
=== END DIFF ===

Now output the fields for the diff above, starting with TYPE:
"""


def generate_commit_proposal(diff_text, model=DEFAULT_MODEL, timeout=180):
    """
    Сгенерировать предложение сообщения коммита по git diff.

    Параметры:
    - diff_text: текст git diff
    - model: имя модели
    - timeout: таймаут (секунды), по умолчанию больше чем у chat —
      анализ diff может занять время

    Возвращает:
    - строку с ответом модели — при успехе
    - None — при ошибке или пустом diff
    """
    if not diff_text or not diff_text.strip():
        return None

    prompt = COMMIT_PROMPT_TEMPLATE.format(diff=diff_text)
    return chat(prompt, model=model, timeout=timeout)


# ==================== Автозапуск Ollama ====================

def _parse_host_port(url: str) -> tuple:
    """Разобрать 'http://localhost:11434' -> ('localhost', 11434)."""
    without_scheme = url.split('://', 1)[-1]
    host_port = without_scheme.split('/', 1)[0]
    if ':' in host_port:
        host, port_str = host_port.rsplit(':', 1)
        return host, int(port_str)
    return host_port, 80


def _port_in_use(host: str, port: int, timeout: float = 0.5) -> bool:
    """
    Проверить, слушает ли кто-то порт.

    Используется для диагностики зависшего ollama app.exe:
    порт занят, но HTTP не отвечает.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex((host, port)) == 0


def _ollama_on_path() -> bool:
    """Проверить, доступна ли команда ollama."""
    return shutil.which('ollama') is not None


def _launch_serve() -> bool:
    """
    Запустить `ollama serve` в отдельном окне.

    Возвращает True, если процесс удалось стартовать, False при
    немедленной ошибке (например, ollama не в PATH).
    """
    if not _ollama_on_path():
        return False

    try:
        if os.name == 'nt':
            # /k оставляет окно открытым — видно вывод serve и ошибки.
            subprocess.Popen(
                ['start', 'cmd', '/k', 'ollama', 'serve'],
                shell=True,
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
        else:
            subprocess.Popen(
                ['ollama', 'serve'],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        return True
    except Exception:
        return False


def _model_matches(available: list, target: str) -> bool:
    """Проверить, что модель target присутствует среди available."""
    for name in available:
        if name == target:
            return True
        if name.startswith(target) and len(name) > len(target):
            next_char = name[len(target)]
            if next_char in ('-', ':'):
                return True
    return False


def ensure_ollama(
    model: str = DEFAULT_MODEL,
    start_timeout: float = START_TIMEOUT,
    auto_start: bool = True,
) -> OllamaStatus:
    """
    Убедиться, что Ollama доступна и нужная модель есть.

    Порядок:
      1. Проверить HTTP API. Если отвечает — вернуть ready.
      2. Если не отвечает, но ollama в PATH и auto_start=True — запустить serve.
      3. Опрашивать порт до таймаута.
      4. Проверить наличие модели.
    """
    # Шаг 1: уже работает?
    if check_connection():
        models = list_models()
        present = _model_matches(models, model)
        return OllamaStatus(
            ready=present,
            already_running=True,
            started_by_us=False,
            model_present=present,
            reason=None if present else f"model '{model}' not pulled",
        )

    # Шаг 2: можем ли запустить?
    if not auto_start:
        return OllamaStatus(
            ready=False,
            already_running=False,
            started_by_us=False,
            model_present=False,
            reason='auto_start disabled and server not running',
        )

    if not _ollama_on_path():
        return OllamaStatus(
            ready=False,
            already_running=False,
            started_by_us=False,
            model_present=False,
            reason='ollama not found on PATH',
        )

    host, port = _parse_host_port(OLLAMA_URL)
    if _port_in_use(host, port):
        # Порт занят, но HTTP молчит — вероятно, зависший ollama app.exe.
        return OllamaStatus(
            ready=False,
            already_running=False,
            started_by_us=False,
            model_present=False,
            reason=(
                'port 11434 is in use but Ollama does not respond; '
                "a stale 'ollama app.exe' may be running. "
                'Try: taskkill /IM "ollama app.exe" /F'
            ),
        )

    if not _launch_serve():
        return OllamaStatus(
            ready=False,
            already_running=False,
            started_by_us=False,
            model_present=False,
            reason="failed to launch 'ollama serve'",
        )

    # Шаг 3: опрос до готовности
    deadline = time.time() + start_timeout
    while time.time() < deadline:
        if check_connection():
            models = list_models()
            present = _model_matches(models, model)
            return OllamaStatus(
                ready=present,
                already_running=False,
                started_by_us=True,
                model_present=present,
                reason=None if present else f"model '{model}' not pulled",
            )
        time.sleep(POLL_INTERVAL)

    return OllamaStatus(
        ready=False,
        already_running=False,
        started_by_us=True,
        model_present=False,
        reason=f'ollama serve did not become ready within {start_timeout:.0f}s',
    )