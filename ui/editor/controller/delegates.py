"""Тонкие делегаты: форматирование и экспорт."""


class DelegatesMixin:
    """Методы-обёртки над модулями formatting и export."""

    def apply_format(self, fmt_type):
        """Применить форматирование к выделенному тексту."""
        from ui.editor.formatting.markdown import apply_format
        apply_format(self, fmt_type)

    def apply_size(self, pt):
        """Размер шрифта для выделенного текста (.txt/.im)."""
        from ui.editor.formatting.helpers import apply_size
        apply_size(self, pt)

    def _apply_visual_format(self, fmt_type):
        """Наложить визуальный Tkinter-тег на выделенный текст."""
        from ui.editor.formatting.visual import apply_visual_format
        apply_visual_format(self, fmt_type)

    def export_to_word(self):
        """Экспортировать текущий открытый файл в Word (.docx)."""
        from ui.editor.export.word import run_export_to_word
        run_export_to_word(self)

    def export_to_pdf(self):
        """Экспортировать текущий открытый файл в PDF (.pdf)."""
        from ui.editor.export.pdf import run_export_to_pdf
        run_export_to_pdf(self)

    def apply_code_block(self):
        """Обернуть выделенный текст в блок кода (```) или вставить
        пустой."""
        from ui.editor.formatting.helpers import apply_code_block
        apply_code_block(self)

    def format_80_chars(self):
        """Разбить выделенные строки по 80 символов (по пробелу)."""
        from ui.editor.formatting.helpers import format_80_chars
        format_80_chars(self)
