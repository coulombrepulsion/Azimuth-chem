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


def test_a_place_of_the_book_is_a_web_address_the_window_gives_to_the_program():
    # 0.374.4, the owner: «ссылки не реагируют при нажатии в руководстве» — the PDF viewer of Chromium follows only
    # http(s), ftp, file and mailto: the book writes a place as https://azimuth-chem.com/go/…
    from azimuth import links

    place = links.menu_address('sextant', 'Расчёт/Установить программы для расчёта…')
    web = links.web_address(place)
    assert web.startswith('https://azimuth-chem.com/go/menu/sextant/') and links.from_web(web) == place
    assert links.from_web('https://azimuth-chem.com/atlas/') is None and links.from_web(links.WEB) is None
    with pytest.raises(ValueError):
        links.web_address('https://azimuth-chem.com')
    followed, opened = [], []
    assert manual_window.route(web, followed.append, opened.append) == 'program'
    assert followed == [place] and opened == [] and links.parse(followed[0]).action == 'menu'


def test_the_book_holds_web_addresses_of_the_places(tmp_path):
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location('manual_pdf', Path(__file__).parents[2] / 'tools' / 'manual_pdf.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    text = module.inline('[«Файл → Открыть»](azimuth://menu/compass/%D0%A4%D0%B0%D0%B9%D0%BB) и [сайт](https://a.b)')
    assert 'href="https://azimuth-chem.com/go/menu/compass/%D0%A4%D0%B0%D0%B9%D0%BB"' in text
    assert 'href="https://a.b"' in text and 'azimuth://' not in text


def test_the_about_window_closes_before_the_manual_opens(monkeypatch):
    # 0.374.4, the owner: «при открытии руководства из окна О программе, оно сначала мигает» — the window closes, the
    # manual belongs to the main window (whose places its links open)
    from PySide6.QtWidgets import QApplication, QWidget

    from hub import about

    QApplication.instance() or QApplication([])
    if about.manual_pdf('ru') is None:
        pytest.skip('no PDF of the manual')
    main = QWidget()
    dialog = about.AboutDialog(main, 'ru')
    dialog.show()
    owners = []
    monkeypatch.setattr(manual_window, 'available', lambda: True)
    monkeypatch.setattr(about, 'open_manual', lambda parent, language: owners.append(parent) or 'window')
    assert dialog.show_manual() == 'window' and owners == [main] and not dialog.isVisible()
    assert main.manual_window == 'window'
    dialog.close()
    main.close()


def test_the_manual_has_no_owner_so_the_program_comes_over_it(monkeypatch):
    # 0.374.5, the owner: «при нажатии именно из мануала чтобы азимут открывался поверх мануала. Иначе меню появляются,
    # но поверх руководства» — the window of the manual is no child of the main window (a child stays over it); the
    # main window keeps it and follows its links
    from PySide6.QtWidgets import QApplication, QWidget

    from hub import about

    QApplication.instance() or QApplication([])
    if about.manual_pdf('ru') is None:
        pytest.skip('no PDF of the manual')
    made = []

    class Window:
        def __init__(self, parent, path, follow, title=''):
            made.append((parent, follow))

        def show_when_ready(self):
            return self

    class Main(QWidget):
        def open_link(self, address):
            return address

    monkeypatch.setattr(manual_window, 'available', lambda: True)
    monkeypatch.setattr(manual_window, 'ManualWindow', Window)
    main = Main()
    child = QWidget(main)
    window = about.open_manual(child, 'ru')
    assert made[0][0] is None and made[0][1] == main.open_link and main.manual_window is window
    main.close()
