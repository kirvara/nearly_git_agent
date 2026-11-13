import os
import shutil
import subprocess
import unittest
from unittest.mock import patch

from core.pdf_exporter import _find_soffice, export_docx_to_pdf


class TestPdfExporter(unittest.TestCase):

    @patch("shutil.which", return_value="/usr/bin/soffice")
    def test_find_soffice_in_path(self, mock_which):
        self.assertEqual(_find_soffice(), "/usr/bin/soffice")
        mock_which.assert_called_once_with("soffice")

    @patch("shutil.which", return_value=None)
    @patch("os.path.isfile")
    def test_find_soffice_fallback_windows_path(self, mock_isfile, mock_which):
        # Имитируем, что файл есть только во втором пути (x86)
        mock_isfile.side_effect = lambda p: p.endswith("LibreOffice\\program\\soffice.exe") and "x86" in p
        self.assertEqual(
            _find_soffice(), 
            r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"
        )

    @patch("shutil.which", return_value=None)
    @patch("os.path.isfile", return_value=False)
    def test_find_soffice_not_found(self, mock_isfile, mock_which):
        self.assertIsNone(_find_soffice())

    @patch("core.pdf_exporter._find_soffice", return_value=None)
    def test_export_without_soffice(self, mock_find):
        ok, msg = export_docx_to_pdf("fake.docx", "fake.pdf")
        self.assertFalse(ok)
        self.assertIn("Установите LibreOffice", msg)

    @patch("core.pdf_exporter._find_soffice", return_value="fake_soffice")
    @patch("subprocess.run")
    def test_export_success(self, mock_run, mock_find):
        mock_run.return_value.returncode = 0
        mock_run.return_value.stderr = ""

        def fake_run_side_effect(cmd, **kwargs):
            outdir = cmd[cmd.index("--outdir") + 1]
            # Создаем фейковый pdf во временной папке
            with open(os.path.join(outdir, "test.pdf"), "w") as f:
                f.write("PDF CONTENT")
            return mock_run.return_value

        mock_run.side_effect = fake_run_side_effect

        # Мокаем shutil.move, чтобы тест не зависел от файловой системы
        with patch("shutil.move") as mock_move:
            ok, msg = export_docx_to_pdf("test.docx", "output.pdf")
            self.assertTrue(ok)
            self.assertEqual(msg, "")
            mock_move.assert_called_once()

    @patch("core.pdf_exporter._find_soffice", return_value="fake_soffice")
    @patch("subprocess.run")
    def test_export_no_pdf_created(self, mock_run, mock_find):
        mock_run.return_value.returncode = 0
        # LibreOffice отработал, но файл не создал
        ok, msg = export_docx_to_pdf("test.docx", "output.pdf")
        self.assertFalse(ok)
        self.assertIn("не создал PDF-файл", msg)

    @patch("core.pdf_exporter._find_soffice", return_value="fake_soffice")
    @patch("subprocess.run")
    def test_export_timeout(self, mock_run, mock_find):
        mock_run.side_effect = subprocess.TimeoutExpired(cmd="fake", timeout=120)
        ok, msg = export_docx_to_pdf("test.docx", "output.pdf")
        self.assertFalse(ok)
        self.assertIn("Превышено время ожидания", msg)

    @patch("core.pdf_exporter._find_soffice", return_value="fake_soffice")
    @patch("subprocess.run")
    def test_export_returncode_error(self, mock_run, mock_find):
        mock_run.return_value.returncode = 1
        mock_run.return_value.stderr = "Some error"
        ok, msg = export_docx_to_pdf("test.docx", "output.pdf")
        self.assertFalse(ok)
        self.assertIn("LibreOffice вернул код 1", msg)
        self.assertIn("Some error", msg)


if __name__ == "__main__":
    unittest.main()