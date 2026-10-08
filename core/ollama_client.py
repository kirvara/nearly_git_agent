# -*- coding: utf-8 -*-
"""
Модуль работы с Ollama API для NearlyGitAgent.

Предоставляет функции:
- chat(prompt, model) — отправить запрос в Ollama, получить ответ
- list_models() — список доступных моделей
- check_connection() — проверить доступность Ollama
- generate_commit_proposal(diff_text) — сгенерировать CC-сообщение коммита по diff
"""

import json
import urllib.request
import urllib.error


OLLAMA_URL = 'http://localhost:11434'
DEFAULT_MODEL = 'qwen2.5-coder:7b'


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
    
    Возвращает:
    - строку с ответом — при успехе
    - None — при ошибке
    """
    payload = {
        'model': model,
        'prompt': prompt,
        'stream': False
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


COMMIT_PROMPT_TEMPLATE = """Ты — помощник разработчика. Проанализируй git diff и предложи сообщение коммита в формате Conventional Commits.

Правила:
- TYPE: один из feat, fix, docs, chore, refactor, test, style, perf, build, ci, revert
- SCOPE: короткое имя модуля (например: gui, agent, git, tests, bat, core). Если не очевидно — оставь пустым.
- SUBJECT: краткое описание изменений на русском, до 72 символов, без точки в конце.
- BODY: развёрнутое описание на русском (2-4 предложения), что именно изменилось и зачем. Если изменений мало — оставь пустым.
- EXPLANATION: краткое объяснение diff для ревью, на русском (1-2 предложения).

Отвечай СТРОГО в таком формате, каждое поле на своей строке:

TYPE: <значение>
SCOPE: <значение или пусто>
SUBJECT: <значение>
BODY: <значение или пусто>
EXPLANATION: <значение>

Не добавляй никаких пояснений до или после. Не используй markdown-обёртки.

=== GIT DIFF ===
{diff}
=== КОНЕЦ DIFF ===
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