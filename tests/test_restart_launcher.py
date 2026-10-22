"""Тесты launcher: корректный argv для os.execv и fallback."""

import sys
import unittest
from unittest import mock

from core.restart import launcher


class RestartLauncherTest(unittest.TestCase):

    def test_restart_argv_default(self):
        """Без аргументов — [executable] + sys.argv."""
        with mock.patch.object(launcher.os, "execv") as execv:
            with self.assertRaises(SystemExit):
                launcher.restart([])
        execv.assert_called_once()
        exe, argv = execv.call_args[0]
        self.assertEqual(exe, sys.executable)
        self.assertEqual(argv[0], sys.executable)
        self.assertEqual(argv[1:], [])

    def test_restart_argv_explicit(self):
        with mock.patch.object(launcher.os, "execv") as execv:
            with self.assertRaises(SystemExit):
                launcher.restart(["main.py", "--gui"])
        exe, argv = execv.call_args[0]
        self.assertEqual(exe, sys.executable)
        self.assertEqual(argv, [sys.executable, "main.py", "--gui"])

    def test_restart_argv_none_uses_sys_argv(self):
        with mock.patch.object(launcher.os, "execv") as execv:
            with mock.patch.object(launcher.sys, "argv",
                                   ["main.py", "--gui"]):
                with self.assertRaises(SystemExit):
                    launcher.restart(None)
        exe, argv = execv.call_args[0]
        self.assertEqual(exe, sys.executable)
        self.assertEqual(argv, [sys.executable, "main.py", "--gui"])

    def test_restart_via_popen(self):
        with mock.patch.object(launcher.subprocess, "Popen") as popen:
            with self.assertRaises(SystemExit) as ctx:
                launcher.restart_via_popen(["main.py", "--gui"])
        popen.assert_called_once()
        argv = popen.call_args[0][0]
        self.assertEqual(argv, [sys.executable, "main.py", "--gui"])
        self.assertEqual(ctx.exception.code, 0)


if __name__ == "__main__":
    unittest.main()