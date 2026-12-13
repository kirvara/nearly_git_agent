# tests/test_logger_marker.py
"""Тесты человекочитаемого маркера сессии.

Этап B: в detail событий session_start/session_close появляется
маркер вида 'сессия ab12cd34 от 2026-12-13', чтобы при чтении
журнала глазами не складывать id в уме.
"""

import os
import tempfile
import unittest

from core import logger


class TestSessionMarker(unittest.TestCase):
    """Чистые проверки session_marker (без файлов)."""

    def test_marker_format_and_fallbacks(self):
        """Маркер форматируется из id и ts; нечитаемое — на '?'."""
        self.assertEqual(
            logger.session_marker(
                '12345678-abcd-4321-8765-fedcba987654',
                '2026-12-13T10:00:00+06:00'),
            'сессия 12345678 от 2026-12-13')
        self.assertEqual(
            logger.session_marker(None, None),
            'сессия ???????? от ????-??-??')
        self.assertEqual(
            logger.session_marker('short', 'ерунда'),
            'сессия short от ????-??-??')


class TestSessionEventsCarryMarker(unittest.TestCase):
    """События сессии несут маркер в detail."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.journal = os.path.join(tmp.name, 'sessions.jsonl')

    def test_events_carry_marker(self):
        """start и close пишут маркер; маркер close совпадает с id."""
        start = logger.start_session(path=self.journal)
        self.assertIsNotNone(start)
        marker = start['detail']['marker']
        self.assertRegex(
            marker,
            r'^сессия [0-9a-f]{8} от \d{4}-\d{2}-\d{2}$')
        self.assertEqual(marker, logger.session_marker(
            start['detail']['session_id'], start['ts']))
        sid = start['detail']['session_id']
        rec = logger.close_session(sid, path=self.journal)
        self.assertEqual(
            rec['detail']['marker'],
            logger.session_marker(sid, rec['ts']))


if __name__ == '__main__':
    unittest.main()
