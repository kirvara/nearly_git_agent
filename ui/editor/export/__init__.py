"""Экспорт редактора NGA.

Пакет для вынесения логики экспорта из ui/editor/editable.py и
ui/editor/preview.py: Word, PDF, RTF.

Модули (появятся по мере рефакторинга):
    word.py  — export_to_word
    pdf.py   — export_to_pdf
    rtf.py   — _save_as_rtf, has_visual_formatting
"""