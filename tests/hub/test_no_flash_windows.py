"""No widget of the program opens as a window of its own for an instant while the window is built and its sections
are opened (the owner, 2026-12-03: «при открытии программы штук 10 маленьких окон открывается … и потом
закрывается», on a Mac and on the laptop of a student). The rows of the settings of Sextant and of the crystal were
shown (setVisible, setRowVisible) before their forms were on a widget — each a small window (azimuth/ui.set_shown).
The oracle: the windows shown — the main one only, or windows with a parent (dialogs, menus)."""

import time
import traceback
from pathlib import Path

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QWidget


class Spy(QObject):
    def __init__(self):
        super().__init__()
        self.seen = []

    def eventFilter(self, watched, event):
        if (event.type() == QEvent.Type.Show and isinstance(watched, QWidget) and watched.isWindow()
                and watched.parentWidget() is None):
            where = [f'{Path(f.filename).name}:{f.lineno}' for f in traceback.extract_stack()[:-1]
                     if 'site-packages' not in f.filename][-3:]
            self.seen.append((watched, f'{type(watched).__name__} {watched.width()}x{watched.height()} {where}'))
        return False


def test_no_widget_opens_as_a_window_of_its_own_at_the_start():
    from hub import places
    from hub.window import HubWindow

    app = QApplication.instance() or QApplication([])
    spy = Spy()
    app.installEventFilter(spy)
    window = None
    try:
        window = HubWindow()
        window.show()
        for section in places.SECTIONS:
            window.show_section(section, animate=False)
            end = time.monotonic() + 0.3
            while time.monotonic() < end:
                app.processEvents()
        stray = [text for widget, text in spy.seen if widget is not window]
        assert stray == [], stray
    finally:
        app.removeEventFilter(spy)
        if window is not None:
            window.close()
            window.deleteLater()
