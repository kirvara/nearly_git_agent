# -*- coding: utf-8 -*-
"""Юнит-тесты матчера голосовых команд."""

import unittest

from core.voice_commands import CUTOFF, CUTOFF_SHORT, match_command, _normalize


class TestNormalize(unittest.TestCase):
    def test_lower_and_yo(self):
        self.assertEqual(_normalize("Тесты ОК"), "тесты ок")

    def test_yo_to_e(self):
        self.assertEqual(_normalize("ещё"), "еще")

    def test_punctuation_stripped(self):
        self.assertEqual(_normalize("Делаем, коммит!"), "делаем коммит")

    def test_empty(self):
        self.assertEqual(_normalize(None), "")


class TestMatchExact(unittest.TestCase):
    def test_tests(self):
        self.assertEqual(match_command("тесты")[0], "cmd_tests")

    def test_tests_verbose(self):
        self.assertEqual(match_command("лови трейсбек")[0], "cmd_tests_verbose")

    def test_commit(self):
        cmd_id, need = match_command("делаем коммит")
        self.assertEqual(cmd_id, "cmd_commit")
        self.assertTrue(need)

    def test_stop(self):
        cmd_id, need = match_command("стоп")
        self.assertEqual(cmd_id, "cmd_stop")
        self.assertTrue(need)

    def test_continue(self):
        self.assertEqual(match_command("продолжаем")[0], "cmd_continue")

    def test_nav(self):
        self.assertEqual(match_command("покажи план")[0], "cmd_nav_plan")


class TestMatchDistorted(unittest.TestCase):
    def test_swallowed_ending(self):
        self.assertEqual(match_command("готов")[0], "cmd_continue")

    def test_vowel_swap(self):
        self.assertEqual(match_command("прадалжаем")[0], "cmd_continue")
        self.assertEqual(match_command("гатово")[0], "cmd_continue")


class TestMatchPriority(unittest.TestCase):
    def test_longer_phrase_wins(self):
        # «тесты ок» не должен схлопнуться в «тесты»
        self.assertEqual(match_command("тесты ок")[0], "cmd_continue")

    def test_verbose_over_simple(self):
        self.assertEqual(match_command("тесты с ошибками")[0], "cmd_tests_verbose")


class TestNegatives(unittest.TestCase):
    def test_short_word_near_stop(self):
        self.assertIsNone(match_command("сто"))

    def test_yes_excluded(self):
        self.assertIsNone(match_command("да"))

    def test_random_speech(self):
        self.assertIsNone(match_command("как дела"))
        self.assertIsNone(match_command("готовь борщ"))

    def test_empty(self):
        self.assertIsNone(match_command(""))
        self.assertIsNone(match_command(None))


class TestThresholds(unittest.TestCase):
    def test_short_cutoff_stricter_than_common(self):
        self.assertGreater(CUTOFF_SHORT, CUTOFF)


if __name__ == "__main__":
    unittest.main()