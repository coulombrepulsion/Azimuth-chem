"""hub/manual_window.py: the links of the manual in a window of the program (0.374.2, the owner: «ссылки из мануала
не работают, просто звук ошибки» — Preview of macOS refuses azimuth:// in a PDF)."""

import os

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('PySide6')

from hub import manual_window  # noqa: E402


def test_a_link_goes_to_the_program_to_the_browser_or_stays():
    followed, opened = [], []
    place = 'azimuth://menu/compass/%D0%A4%D0%B0%D0%B9%D0%BB'
    assert manual_window.route(place, followed.append, opened.append) == 'program' and followed == [place]
    assert manual_window.route('https://azimuth-chem.com', followed.append, opened.append) == 'browser'
    assert manual_window.route('mailto:a@b.c', followed.append, opened.append) == 'browser'
    assert opened == ['https://azimuth-chem.com', 'mailto:a@b.c']
    assert manual_window.route('file:///x.pdf#page=3', followed.append, opened.append) == 'here'
    assert followed == [place]


def test_without_webengine_the_book_opens_as_before(monkeypatch):
    from PySide6.QtGui import QDesktopServices

    from hub import about

    if about.manual_pdf('ru') is None:
        pytest.skip('no PDF of the manual')
    opened = []
    monkeypatch.setattr(manual_window, 'available', lambda: False)
    monkeypatch.setattr(QDesktopServices, 'openUrl', staticmethod(lambda url: opened.append(url.toLocalFile()) or True))
    assert about.open_manual(None, 'ru') is None and opened and opened[0].endswith('Azimuth-manual-ru.pdf')



def test_the_window_is_shown_when_the_book_is_there():
    # 0.374.3, the owner: «при нажатии на руководство окно информации о программе закрывается и открывается» — the
    # window is not shown before WebEngine has the book (its widget of drawing added to a shown window made Qt
    # recreate it); shown at the latest after the wait; closed before that, it stays closed. A stand-in window with
    # the signal loadFinished: Qt WebEngine itself crashes the offscreen tests.
    from PySide6.QtCore import QElapsedTimer, QObject, Signal
    from PySide6.QtWidgets import QApplication, QDialog

    app = QApplication.instance() or QApplication([])

    class View(QObject):
        loadFinished = Signal(bool)

    class Window(QDialog):
        show_when_ready = manual_window.ManualWindow.show_when_ready

        def __init__(self):
            super().__init__()
            self.view = View()

        def closeEvent(self, event):
            self._closed = True
            super().closeEvent(event)

    def wait(ms):
        clock = QElapsedTimer()
        clock.start()
        while clock.elapsed() < ms:
            app.processEvents()

    loaded = Window().show_when_ready(wait_ms=60000)
    wait(50)
    assert not loaded.isVisible()  # not before the book
    loaded.view.loadFinished.emit(True)
    assert loaded.isVisible()
    loaded.close()
    late = Window().show_when_ready(wait_ms=100)
    wait(400)
    assert late.isVisible()  # a book that never loads: shown after the wait
    late.close()
    closed = Window().show_when_ready(wait_ms=100)
    closed.close()
    wait(400)
    closed.view.loadFinished.emit(True)
    assert not closed.isVisible()  # closed before it was ready: it stays closed
