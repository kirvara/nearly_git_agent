"""Тесты штампов прогонов тестов (умный барьер перед коммитом)."""

import json
import os
import tempfile
import time
import unittest

from core.verify.tests_runner import (
    last_pass_time,
    record_test_run,
    should_run_tests,
)


class TestTestStamps(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, 'stamps.json')
        self.proj = os.path.join(self.tmp.name, 'proj')
        os.makedirs(self.proj, exist_ok=True)

    def test_no_stamp_runs(self):
        self.assertTrue(should_run_tests(self.proj, path=self.path))

    def test_fresh_success_skips(self):
        record_test_run(self.proj, True, path=self.path)
        self.assertFalse(should_run_tests(self.proj, path=self.path))

    def test_old_success_runs(self):
        record_test_run(self.proj, True, path=self.path)
        with open(self.path, encoding='utf-8') as f:
            data = json.load(f)
        data[next(iter(data))]['ts'] = time.time() - 900
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump(data, f)
        self.assertTrue(should_run_tests(self.proj, path=self.path))

    def test_failed_stamp_runs(self):
        record_test_run(self.proj, False, path=self.path)
        self.assertTrue(should_run_tests(self.proj, path=self.path))
        self.assertIsNone(last_pass_time(self.proj, path=self.path))

    def test_rerecord_overwrites(self):
        record_test_run(self.proj, False, path=self.path)
        record_test_run(self.proj, True, path=self.path)
        self.assertFalse(should_run_tests(self.proj, path=self.path))
