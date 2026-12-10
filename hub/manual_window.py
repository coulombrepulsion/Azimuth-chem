"""The manual (its PDF) in a window of Azimuth, its links into the program followed (0.374.2).

§1 PURPOSE
    The owner, 2026-12-09: «ссылки из мануала не работают, просто звук ошибки». The book opened in Preview of macOS;
    Preview no longer opens addresses of its own schemes from a PDF (azimuth://… — the system beeps; `open
    azimuth://…` from the Terminal reaches the program, links.log shows it). Here the PDF is shown by the viewer of
    Qt WebEngine (Chromium) in a window of the program: a link azimuth:// goes to the window of the program
    (HubWindow.open_link) — the section opened, the item shown; http(s) and mailto go to the browser of the system.
    The window has an owner: it stays over the main window (azimuth/polish.py).
§2 ALGORITHM
    available() — Qt WebEngine importable; ManualWindow(parent, path, follow) — a QWebEngineView with the plugins and
    the PDF viewer on; its page (_Page) refuses every navigation to another scheme than file/data/blob/chrome-extension
    and hands it to route(url): azimuth → follow(address), http(s)/mailto → QDesktopServices; a link opened in a new
    window (createWindow) gets a page of its own that routes the first address it is asked for the same way.
    route(url, follow, external) — that decision without Qt WebEngine (the tests).
§4 SPECIFICATION available() -> bool; route(url_text, follow, external) -> 'program' | 'browser' | 'here';
    ManualWindow(parent, path, follow, language) — .view; show_when_ready(wait_ms) — shown when the book is loaded (a
    window shown before its WebEngine widget exists is recreated by Qt: the windows under it blinked);
    open_outside() — the PDF in the reader of the system.
§7 TESTS tests/hub/test_manual_window.py (route; the window with WebEngine where it is installed).
"""

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QVBoxLayout

from azimuth.i18n import tr

HERE = ('file', 'data', 'blob', 'chrome-extension', 'chrome', 'qrc', 'about')


def available():
    try:
        import PySide6.QtWebEngineWidgets  # noqa: F401
    except ImportError:
        return False
    return True


def route(address, follow, external):
    """Where a link of the PDF goes: a place of the program, the browser, or the viewer itself. A place is written in
    the book as https://azimuth-chem.com/go/… (azimuth/links.py §2.8: the viewer of Chromium follows no azimuth://)."""
    from azimuth import links

    inner = links.from_web(address)
    if inner is not None:
        follow(inner)
        return 'program'
    scheme = address.split(':', 1)[0].lower() if ':' in address else ''
    if scheme == 'azimuth':
        follow(address)
        return 'program'
    if scheme in ('http', 'https', 'mailto'):
        external(address)
        return 'browser'
    return 'here'


def _external(address):
    QDesktopServices.openUrl(QUrl(address))


class ManualWindow(QDialog):
    def __init__(self, parent, path, follow, title=''):
        from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
        from PySide6.QtWebEngineWidgets import QWebEngineView

        super().__init__(parent)
        self.path = path
        self.follow = follow
        self.setWindowTitle(title or tr('Руководство'))
        self.resize(980, 860)
        window = self

        class _Page(QWebEnginePage):
            def acceptNavigationRequest(self, url, kind, main_frame):
                address = url.toString()
                if url.scheme().lower() in HERE:
                    return True
                route(address, window.follow, _external)
                return False

            def createWindow(self, kind):  # a link opened «in a new window»: its address routed, nothing opened
                catcher = _Page(self.profile(), window)
                catcher.urlChanged.connect(lambda url: route(url.toString(), window.follow, _external)
                                           if url.scheme().lower() not in HERE else None)
                window._catchers.append(catcher)
                return catcher

        self._catchers = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 8)
        self.view = QWebEngineView(self)
        page = _Page(self.view)
        self.view.setPage(page)
        settings = page.settings()
        for attribute in (QWebEngineSettings.WebAttribute.PluginsEnabled,
                          QWebEngineSettings.WebAttribute.PdfViewerEnabled):
            settings.setAttribute(attribute, True)
        self.view.setUrl(QUrl.fromLocalFile(str(path)))
        layout.addWidget(self.view, 1)
        row = QHBoxLayout()
        row.setContentsMargins(8, 0, 8, 0)
        row.addStretch(1)
        outside = QPushButton(tr('Открыть в программе просмотра'))
        outside.clicked.connect(self.open_outside)
        row.addWidget(outside)
        layout.addLayout(row)

    def show_when_ready(self, wait_ms=4000):
        """Shown once the book is loaded (0.374.3, the owner: «при нажатии на руководство окно информации о программе
        закрывается и открывается»): the page of WebEngine makes its widget of drawing on loading; added to a window
        already shown it makes Qt recreate that window (another kind of surface), and on macOS the window over which
        it stands (О программе) blinks. Shown at the latest after wait_ms (a book that never loads still shows)."""
        from PySide6.QtCore import QTimer

        def show(*_):
            if not self.isVisible() and not getattr(self, '_closed', False):
                self.show()
                self.raise_()
                self.activateWindow()

        self.view.loadFinished.connect(show)
        QTimer.singleShot(wait_ms, show)
        return self

    def closeEvent(self, event):
        self._closed = True
        super().closeEvent(event)

    def open_outside(self):
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path)))
