# -*- coding: utf-8 -*-
"""
Тесты для модуля core.ollama_client.
"""

import unittest
import os
import sys
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import ollama_client


class TestOllamaClient(unittest.TestCase):
    """Тесты обёртки Ollama API."""

    def test_check_connection_returns_bool(self):
        """check_connection возвращает bool."""
        result = ollama_client.check_connection()
        self.assertIsInstance(result, bool)

    def test_check_connection_true(self):
        """check_connection True при работающей Ollama."""
        # Пропускаем, если Ollama не запущена
        if not ollama_client.check_connection():
            self.skipTest('Ollama не запущена')
        self.assertTrue(ollama_client.check_connection())

    def test_list_models_returns_list(self):
        """list_models возвращает список."""
        result = ollama_client.list_models()
        self.assertIsInstance(result, list)

    def test_list_models_contains_qwen(self):
        """list_models содержит qwen2.5-coder:7b (если Ollama работает)."""
        if not ollama_client.check_connection():
            self.skipTest('Ollama не запущена')
        models = ollama_client.list_models()
        self.assertIn('qwen2.5-coder:7b', models)

    def test_list_models_when_ollama_down(self):
        """list_models возвращает [] при недоступной Ollama."""
        with patch('urllib.request.urlopen', side_effect=OSError('test')):
            result = ollama_client.list_models()
            self.assertEqual(result, [])

    def test_check_connection_when_ollama_down(self):
        """check_connection возвращает False при недоступной Ollama."""
        with patch('urllib.request.urlopen', side_effect=OSError('test')):
            result = ollama_client.check_connection()
            self.assertFalse(result)

    def test_chat_returns_string_or_none(self):
        """chat возвращает str или None."""
        if not ollama_client.check_connection():
            self.skipTest('Ollama не запущена')
        result = ollama_client.chat('Скажи: тест')
        self.assertTrue(result is None or isinstance(result, str))

    def test_chat_when_ollama_down(self):
        """chat возвращает None при недоступной Ollama."""
        with patch('urllib.request.urlopen', side_effect=OSError('test')):
            result = ollama_client.chat('test')
            self.assertIsNone(result)

    def test_default_model_constant(self):
        """Константа DEFAULT_MODEL задана."""
        self.assertEqual(ollama_client.DEFAULT_MODEL, 'qwen2.5-coder:7b')

    def test_ollama_url_constant(self):
        """Константа OLLAMA_URL задана."""
        self.assertEqual(ollama_client.OLLAMA_URL, 'http://localhost:11434')


class TestHelpers(unittest.TestCase):
    """Тесты вспомогательных функций ensure_ollama."""

    def test_parse_host_port_with_port(self):
        """_parse_host_port разбирает URL с портом."""
        host, port = ollama_client._parse_host_port('http://localhost:11434')
        self.assertEqual(host, 'localhost')
        self.assertEqual(port, 11434)

    def test_parse_host_port_without_port(self):
        """_parse_host_port использует порт 80 по умолчанию."""
        host, port = ollama_client._parse_host_port('http://localhost')
        self.assertEqual(host, 'localhost')
        self.assertEqual(port, 80)

    def test_parse_host_port_ip(self):
        """_parse_host_port работает с IP-адресом."""
        host, port = ollama_client._parse_host_port('http://127.0.0.1:11434')
        self.assertEqual(host, '127.0.0.1')
        self.assertEqual(port, 11434)

    def test_model_matches_exact(self):
        """_model_matches находит точное совпадение."""
        self.assertTrue(
            ollama_client._model_matches(['qwen2.5-coder:7b'], 'qwen2.5-coder:7b')
        )

    def test_model_matches_prefix(self):
        """_model_matches находит модель по префиксу с тегом."""
        self.assertTrue(
            ollama_client._model_matches(
                ['qwen2.5-coder:7b-instruct-q4_K_M'], 'qwen2.5-coder:7b'
            )
        )

    def test_model_matches_absent(self):
        """_model_matches возвращает False, если модели нет."""
        self.assertFalse(
            ollama_client._model_matches(['llama3:8b'], 'qwen2.5-coder:7b')
        )

    def test_model_matches_empty_list(self):
        """_model_matches возвращает False на пустом списке."""
        self.assertFalse(ollama_client._model_matches([], 'qwen2.5-coder:7b'))


if __name__ == '__main__':
    unittest.main()