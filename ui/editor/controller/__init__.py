"""Контроллер режима редактирования, собранный из миксинов."""

from .delegates import DelegatesMixin
from .file_ops import FileOpsMixin
from .search import SearchMixin
from .syntax import SyntaxMixin
from .wiring import WiringMixin


class EditableController(
    WiringMixin,
    FileOpsMixin,
    SearchMixin,
    SyntaxMixin,
    DelegatesMixin,
):
    """Сборщик режима редактирования для вкладки «Редактор»."""

    def __init__(self, toolbar, panel, status, gui):
        self._toolbar = toolbar
        self._panel = panel
        self._status = status
        self._gui = gui
        self._wired = False
