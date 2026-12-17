# tests/test_archive_flow_journal.py
"""Тесты события archive_run после интеграции журнала в archive_flow."""
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

from core.archive import ArchiveReason, ArchiveResult, CloudCopyResult
from core.archive_flow import run_archive_flow, run_full_archive_flow

NOW = datetime(2026, 10, 10, 8, 15, 30)
ROOT = 'C:/tmp/proj'


def _settings(**over):
    s = {
        'cloud_enabled': False,
        'archive_prune_enabled': False,
        'journal_max_entries': 20,
    }
    s.update(over)
    return s


def _file(rel='a.py'):
    cf = MagicMock()
    cf.rel_path = rel
    cf.status = 'M'
    return cf


def _events(m_ae):
    return [(c.args[0], c.kwargs) for c in m_ae.call_args_list]


class TestDeltaRunEvent(unittest.TestCase):
    """Событие archive_run для дельта-потока."""

    def _run(self, archiver, files, reason, settings, copy_result=None):
        with patch('core.archive_flow.append_event') as m_ae, \
             patch('core.archive_flow.Archiver', return_value=archiver), \
             patch('core.archive_flow.copy_to_cloud') as m_cc, \
             patch('core.archive_flow.mark_resolved', return_value=0), \
             patch('core.archive_flow.append_failure'):
            if copy_result is not None:
                m_cc.return_value = copy_result
            result = run_archive_flow(
                ROOT, files, reason, settings, now=NOW)
        return result, m_ae

    def test_manual_ok(self):
        archiver = MagicMock()
        archiver.create_delta_archive.return_value = ArchiveResult(
            ok=True, path=Path('x.zip'), files_count=2)
        result, m_ae = self._run(
            archiver, [_file()], ArchiveReason.MANUAL, _settings())
        self.assertTrue(result.ok)
        events = _events(m_ae)
        self.assertEqual(len(events), 1)
        op, kw = events[0]
        self.assertEqual(op, 'archive_run')
        self.assertEqual(kw['result'], 'ok')
        self.assertEqual(kw['severity'], 'info')
        self.assertEqual(kw['detail']['source'], 'manual')
        self.assertEqual(kw['detail']['stage'], 'delta')
        self.assertEqual(kw['detail']['files_count'], 2)
        self.assertFalse(kw['detail']['cloud_attempted'])

    def test_timer_empty_silent(self):
        archiver = MagicMock()
        _, m_ae = self._run(
            archiver, None, ArchiveReason.TIMER, _settings())
        self.assertEqual(m_ae.call_count, 0)

    def test_close_empty_silent(self):
        archiver = MagicMock()
        _, m_ae = self._run(
            archiver, None, ArchiveReason.CLOSE, _settings())
        self.assertEqual(m_ae.call_count, 0)

    def test_manual_empty_fail(self):
        archiver = MagicMock()
        _, m_ae = self._run(
            archiver, None, ArchiveReason.MANUAL, _settings())
        events = _events(m_ae)
        self.assertEqual(len(events), 1)
        op, kw = events[0]
        self.assertEqual(op, 'archive_run')
        self.assertEqual(kw['result'], 'fail')
        self.assertEqual(kw['detail']['stage'], 'empty')
        self.assertEqual(kw['detail']['error'], 'empty_files')

    def test_pc_fail(self):
        archiver = MagicMock()
        archiver.create_delta_archive.return_value = ArchiveResult(
            ok=False, error='os_error', message='fail')
        result, m_ae = self._run(
            archiver, [_file()], ArchiveReason.MANUAL, _settings())
        self.assertFalse(result.ok)
        events = _events(m_ae)
        self.assertEqual(len(events), 1)
        _, kw = events[0]
        self.assertEqual(kw['result'], 'fail')
        self.assertEqual(kw['detail']['error'], 'os_error')

    def test_cloud_success(self):
        archiver = MagicMock()
        archiver.create_delta_archive.return_value = ArchiveResult(
            ok=True, path=Path('x.zip'), files_count=2)
        cr = CloudCopyResult(ok=True, path=Path('c.zip'))
        result, m_ae = self._run(
            archiver, [_file()], ArchiveReason.MANUAL,
            _settings(cloud_enabled=True, cloud_dir='C:/cloud'),
            copy_result=cr)
        self.assertTrue(result.ok)
        events = _events(m_ae)
        self.assertEqual(len(events), 1)
        _, kw = events[0]
        self.assertEqual(kw['result'], 'ok')
        self.assertTrue(kw['detail']['cloud_attempted'])
        self.assertTrue(kw['detail']['cloud_ok'])

    def test_cloud_failure_keeps_ok(self):
        archiver = MagicMock()
        archiver.create_delta_archive.return_value = ArchiveResult(
            ok=True, path=Path('x.zip'), files_count=2)
        cr = CloudCopyResult(ok=False, error='cloud_os', message='m')
        result, m_ae = self._run(
            archiver, [_file()], ArchiveReason.MANUAL,
            _settings(cloud_enabled=True, cloud_dir='C:/cloud'),
            copy_result=cr)
        self.assertFalse(result.ok)
        self.assertEqual(result.stage, 'cloud')
        events = _events(m_ae)
        self.assertEqual(len(events), 1)
        _, kw = events[0]
        self.assertEqual(kw['result'], 'ok')
        self.assertFalse(kw['detail']['cloud_ok'])
        self.assertEqual(kw['detail']['cloud_error'], 'cloud_os')


class TestFullRunEvent(unittest.TestCase):
    """Событие archive_run для полного потока (warn при сбое)."""

    def _run(self, archive_result, settings, copy_result=None):
        m_fa = MagicMock()
        m_fa.create_full_archive.return_value = archive_result
        with patch('core.archive_flow.append_event') as m_ae, \
             patch('core.archive_flow.FullArchiver', return_value=m_fa), \
             patch('core.archive_flow.copy_to_cloud') as m_cc:
            if copy_result is not None:
                m_cc.return_value = copy_result
            result = run_full_archive_flow(
                ROOT, ArchiveReason.MANUAL, settings, now=NOW)
        return result, m_ae

    def test_full_ok(self):
        ar = ArchiveResult(ok=True, path=Path('f.zip'), files_count=5)
        result, m_ae = self._run(ar, _settings())
        self.assertTrue(result.ok)
        events = _events(m_ae)
        self.assertEqual(len(events), 1)
        op, kw = events[0]
        self.assertEqual(op, 'archive_run')
        self.assertEqual(kw['result'], 'ok')
        self.assertEqual(kw['severity'], 'info')
        self.assertEqual(kw['detail']['stage'], 'full')
        self.assertEqual(kw['detail']['files_count'], 5)

    def test_full_pc_fail(self):
        ar = ArchiveResult(ok=False, error='os_error', message='fail')
        result, m_ae = self._run(ar, _settings())
        self.assertFalse(result.ok)
        events = _events(m_ae)
        self.assertEqual(len(events), 1)
        _, kw = events[0]
        self.assertEqual(kw['result'], 'fail')
        self.assertEqual(kw['severity'], 'warn')
        self.assertEqual(kw['detail']['error'], 'os_error')

    def test_full_cloud_fail(self):
        ar = ArchiveResult(ok=True, path=Path('f.zip'), files_count=5)
        cr = CloudCopyResult(ok=False, error='cloud_os', message='m')
        result, m_ae = self._run(
            ar, _settings(cloud_enabled=True, cloud_dir='C:/cloud'),
            copy_result=cr)
        self.assertFalse(result.ok)
        self.assertEqual(result.stage, 'cloud')
        events = _events(m_ae)
        self.assertEqual(len(events), 1)
        _, kw = events[0]
        self.assertEqual(kw['result'], 'ok')
        self.assertEqual(kw['severity'], 'warn')
        self.assertFalse(kw['detail']['cloud_ok'])
        self.assertEqual(kw['detail']['cloud_error'], 'cloud_os')
