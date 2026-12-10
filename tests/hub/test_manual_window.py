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
