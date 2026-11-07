import os
import shutil
import subprocess
import tempfile


def _find_soffice() -> str | None:
    """Ищет soffice: сначала в PATH, затем в стандартных путях Windows."""
    for name in ("soffice", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found

    # Стандартные пути Windows
    candidates = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path

    return None


def export_docx_to_pdf(docx_path: str, pdf_path: str) -> tuple[bool, str]:
    """Конвертирует DOCX в PDF через LibreOffice headless.

    Возвращает (ok, message).
    """
    soffice = _find_soffice()
    if not soffice:
        return False, (
            "LibreOffice не найден. Установите LibreOffice "
            "(бесплатно): https://www.libreoffice.org/download/"
        )

    # Конвертация во временную папку, чтобы не засорять рабочую директорию
    with tempfile.TemporaryDirectory() as outdir:
        cmd = [
            soffice,
            "--headless",
            "--convert-to", "pdf",
            "--outdir", outdir,
            docx_path,
        ]
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=120
            )
        except subprocess.TimeoutExpired:
            return False, "Превышено время ожидания конвертации LibreOffice."
        except OSError as exc:
            return False, f"Не удалось запустить LibreOffice: {exc}"

        if result.returncode != 0:
            return False, (
                f"LibreOffice вернул код {result.returncode}: "
                f"{result.stderr.strip()}"
            )

        produced = os.path.join(
            outdir, os.path.splitext(os.path.basename(docx_path))[0] + ".pdf"
        )
        if not os.path.isfile(produced):
            return False, "LibreOffice не создал PDF-файл."

        shutil.move(produced, pdf_path)

    return True, ""