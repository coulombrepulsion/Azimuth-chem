"""One event filter of the application for all that listen to the events of every widget.

§1 PURPOSE
    A filter installed on QApplication is asked about every event of every widget. Eight of them were written in Python,
    each waiting for one or two kinds (a menu polished, a header shown, a tooltip…), and each call crosses from Qt into
    Python: the style sheet set at the start sends ≈46 000 events — 0.65 s of 1.8 s went into filters that answered
    «not mine» (measured on the Mac of the owner, 2026-12-22). One filter looks at the kind once and calls only those
    that wait for it.
§2 RULES
    1. listen(app, listener, kinds): listener.eventFilter(watched, event) is called for events of these kinds only. Its
       answer means what it means to Qt: True — the event goes no further.
    2. The order is that of Qt: the listener that came last is asked first.
    3. A listener is held weakly, as Qt holds its filters: one that is deleted (an ornament with its window) drops out.
    4. An error in a listener goes to sys.excepthook and the others are still asked.
    5. PySide keeps an error of an override called by Qt and raises it at the next call from Python into Qt — which is
       often event.type() here, for an error of somebody else. It is said (not that of an object already deleted, usual
       while a window closes) and the kind is asked again: the event is not lost to its listeners.
    A filter of a moment that wants every event (azimuth/tasks.py, the counting of paint events) stays a filter of Qt.
§4 SPECIFICATION
    listen(app, listener, kinds) — again with other kinds: replaces; unlisten(listener) — True when it listened.
§7 TESTS
    tests/core/test_app_events.py.
"""

import sys
import weakref

from PySide6.QtCore import QObject

import shiboken6


class _Dispatcher(QObject):
    def __init__(self, app):
        super().__init__(app)
        self.listeners = []  # (weak reference, kinds), the oldest first
        self.table = {}  # kind: the references that wait for it, the one asked first in front

    def rebuild(self):
        table = {}
        for reference, kinds in reversed(self.listeners):
            for kind in kinds:
                table.setdefault(kind, []).append(reference)
        self.table = {kind: tuple(found) for kind, found in table.items()}

    def drop(self, listener=None):
        """The listener out, and with it those that are gone; True when it was there."""
        kept, found = [], False
        for reference, kinds in self.listeners:
            each = reference()
            if each is not None and each is listener:
                found = True
            elif each is not None and shiboken6.isValid(each):
                kept.append((reference, kinds))
        self.listeners = kept
        self.rebuild()
        return found

    def eventFilter(self, watched, event):
        try:
            kind = event.type()
        except RuntimeError as error:  # §2.5
            if 'already deleted' not in str(error):
                sys.excepthook(*sys.exc_info())
            kind = event.type()
        waiting = self.table.get(kind)
        if waiting is None:
            return False
        gone = False
        try:
            for reference in waiting:
                listener = reference()
                if listener is None or not shiboken6.isValid(listener):
                    gone = True
                    continue
                try:
                    if listener.eventFilter(watched, event):
                        return True
                except Exception:  # noqa: BLE001 — as Qt does with an error in one filter: said, the next one asked
                    sys.excepthook(*sys.exc_info())
            return False
        finally:
            if gone:
                self.drop()


_dispatcher = None


def listen(app, listener, kinds):
    global _dispatcher
    if _dispatcher is None or not shiboken6.isValid(_dispatcher):
        _dispatcher = _Dispatcher(app)
        app.installEventFilter(_dispatcher)
    _dispatcher.drop(listener)
    _dispatcher.listeners.append((weakref.ref(listener), tuple(kinds)))
    _dispatcher.rebuild()


def unlisten(listener):
    if _dispatcher is None or not shiboken6.isValid(_dispatcher):
        return False
    return _dispatcher.drop(listener)
