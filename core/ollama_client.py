# -*- coding: utf-8 -*-
"""
Модуль работы с Ollama API для NearlyGitAgent.

Предоставляет функции:
- chat(prompt, model) — отправить запрос в Ollama, получить ответ
- list_models() — список доступных моделей
- check_connection() — проверить доступность Ollama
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