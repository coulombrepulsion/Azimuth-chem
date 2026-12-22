"""The way of an azimuth:// link to the running program; the addresses themselves — azimuth/links.py.

§1 PURPOSE
    Windows starts a new copy of the program for every link opened. When the program already runs, the new copy
    hands the address to it and ends; macOS gives the address to the running program itself, as an event.
§2 RULES
    1. One local socket of the user (QLocalServer, name NAME + the name of the user): the copy that listens first
       receives the addresses. A copy started without a link listens when nobody does and otherwise simply works —
       several windows of the program stay possible as before.
    2. send(address) — connect (WAIT_MS), write the address in UTF-8 and a line feed, wait until it is written;
       True when it was handed over. A listener first asks whether somebody answers on the socket: if so it does not
       listen; if not — a socket left by a program that crashed refuses the connection — it removes what is left
       and takes the place.
    3. A line received is passed to the handler as text, at most LIMIT bytes; the rest of a longer one is dropped.
       The handler checks it (links.parse) — the channel carries text and trusts nothing.
    4. macOS: an event QEvent.FileOpen with an address of the scheme goes to the same handler; one with a file of this
       computer goes to file_handler (the types of documents of Azimuth.app/Contents/Info.plist).
    6. Early(app): made right after QApplication, before the window — macOS gives the address of the link that started
       the program as an event while the window is still being built, and that event was lost; the Listener made
       later (early=…) takes the addresses and files kept and passes them on, in order, on the next turn.
    5. Windows: before sending, the new copy lets the running one come to the front
       (AllowSetForegroundWindow) — a window may not raise itself there otherwise.
§3 INTERFACE
    send(address) -> bool; Early(app) — .kept: [(kind, text)]; Listener(app, handler, name=None, file_handler=None,
    early=None) — .listening: bool.
§4 TESTS
    tests/gui/test_link_channel.py — an address sent arrives at the handler of a listener of the same process, a
    second listener does not take the place of the first, nothing is sent when nobody listens, a long line is cut."""

import getpass
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QObject
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from azimuth import app_events, links

NAME = 'azimuth-links-'
WAIT_MS = 700
LIMIT = 1300  # an address of the manual may have 1200 characters (azimuth/links.py §2.6); 400 cut them on Windows


def _name():
    try:
        user = getpass.getuser()
    except Exception:  # no name of the user in the environment
        user = 'user'
    return NAME + ''.join(c if c.isalnum() else '_' for c in user)


def send(address, name=None):
    socket = QLocalSocket()
    socket.connectToServer(name or _name())
    if not socket.waitForConnected(WAIT_MS):
        return False
    if sys.platform == 'win32':  # §2.5
        try:
            import ctypes

            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        except Exception:
            pass
    socket.write((str(address).strip() + '\n').encode('utf-8'))
    socket.flush()
    # waitForBytesWritten answers False when nothing is left to write: a line already taken counts as handed over
    done = socket.bytesToWrite() == 0 or socket.waitForBytesWritten(WAIT_MS)
    socket.disconnectFromServer()
    return bool(done)


def _note(kind, text):
    """links.log in the folder of the logs: what came and how — the links of the manual gave only a beep on macOS and
    nothing told whether the program had received them (the owner, 2026-12-03). Kept short: the last 200 lines."""
    try:
        import time

        from azimuth.crash_report import log_dir

        path = log_dir() / 'links.log'
        lines = path.read_text(encoding='utf-8').splitlines()[-199:] if path.is_file() else []
        lines.append(f'{time.strftime("%Y-%m-%d %H:%M:%S")} {kind} {str(text)[:300]}')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    except Exception:  # a log that cannot be written stops nothing
        pass


def _opened(event):
    """(kind, text) of an event FileOpen: ('link', address) for the scheme, ('file', path), or None."""
    # fully encoded: a «pretty» address decodes the titles of a link of the manual (azimuth/links.py §2.6)
    address = bytes(event.url().toEncoded()).decode('ascii', 'replace')
    if links.link_in([address]) is not None:
        return ('link', address)
    path = event.file() or (event.url().toLocalFile() if event.url().isLocalFile() else '')
    return ('file', str(Path(path))) if path else None  # Qt gives «C:/…» on Windows: the separators of the system


class Early(QObject):
    """§2.6: the events FileOpen that come before the Listener, kept."""

    def __init__(self, app):
        super().__init__(app)
        self.kept = []
        app_events.listen(app, self, (QEvent.Type.FileOpen,))

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.FileOpen:
            found = _opened(event)
            if found is not None:
                _note('early ' + found[0], found[1])
                self.kept.append(found)
                return True
        return False


class Listener(QObject):
    def __init__(self, app, handler, name=None, file_handler=None, early=None):
        super().__init__(app)
        self.handler = handler
        self.file_handler = file_handler
        self.name = name or _name()
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self._connected)
        # the question «does somebody listen» comes first: with the access option set Qt on macOS and Linux puts a
        # new socket over the old one without a word, and listen() of a second copy took the place of the first
        self.listening = False
        if not self._alive():
            QLocalServer.removeServer(self.name)  # §2.2: left by a program that crashed, if anything is left
            self.listening = self.server.listen(self.name)
        app_events.listen(app, self, (QEvent.Type.FileOpen,))
        if early is not None:
            app_events.unlisten(early)
            kept, early.kept = list(early.kept), []
            if kept:
                from PySide6.QtCore import QTimer

                QTimer.singleShot(0, lambda: [self._pass(kind, text) for kind, text in kept])

    def _pass(self, kind, text):
        _note(kind, text)
        if kind == 'link':
            self.handler(text)
        elif self.file_handler is not None:  # §2.4: a document opened from Finder
            self.file_handler(text)

    def _alive(self):
        probe = QLocalSocket()
        probe.connectToServer(self.name)
        alive = probe.waitForConnected(WAIT_MS)
        probe.abort()
        return alive

    def _connected(self):
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            socket.setReadBufferSize(64 * 1024)  # a line without an end is not gathered without a bound
            socket.readyRead.connect(lambda s=socket: self._read(s))
            socket.disconnected.connect(socket.deleteLater)
            if socket.bytesAvailable():
                self._read(socket)

    def _read(self, socket):
        while socket.canReadLine():
            line = bytes(socket.readLine(LIMIT + 1).data())
            if not line.endswith(b'\n'):  # longer than LIMIT: the rest of it is dropped
                while socket.bytesAvailable() and not bytes(socket.readLine(LIMIT + 1).data()).endswith(b'\n'):
                    pass
                line = line[:LIMIT]
            text = line.decode('utf-8', 'replace').strip()
            if text:
                _note('socket', text)
                self.handler(text)

    def eventFilter(self, watched, event):  # §2.4
        if event.type() == QEvent.Type.FileOpen:
            found = _opened(event)
            if found is not None and (found[0] == 'link' or self.file_handler is not None):
                self._pass(*found)
                return True
        return False
