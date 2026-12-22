"""One filter of the application for the listeners of its events (azimuth/app_events.py)."""

import sys

import pytest

pytest.importorskip('PySide6')

from PySide6.QtCore import QCoreApplication, QEvent, QObject  # noqa: E402

from azimuth import app_events  # noqa: E402
from tests.gui_support import app  # noqa: E402,F401 — the application of the window tests


class Ear(QObject):
    def __init__(self, name, heard, answer=False):
        super().__init__()
        self.name, self.heard, self.answer = name, heard, answer

    def eventFilter(self, watched, event):  # noqa: N802
        self.heard.append((self.name, event.type()))
        if self.answer == 'error':
            raise ValueError(self.name)
        return self.answer


class Target(QObject):
    def __init__(self):
        super().__init__()
        self.got = 0

    def event(self, event):
        self.got += 1
        return True


def send(target, kind):
    QCoreApplication.sendEvent(target, QEvent(kind))


def test_a_listener_hears_its_kinds_only_and_the_last_is_asked_first(app):  # noqa: F811
    heard, target = [], Target()
    first, last = Ear('first', heard), Ear('last', heard)
    show, hide, other = QEvent.Type.User, QEvent.Type(QEvent.Type.User + 1), QEvent.Type(QEvent.Type.User + 2)
    app_events.listen(app, first, (show, hide))
    app_events.listen(app, last, (show,))
    try:
        for kind in (show, hide, other):
            send(target, kind)
        assert heard == [('last', show), ('first', show), ('first', hide)] and target.got == 3
        last.answer = True  # as with Qt: the event goes no further
        heard.clear()
        send(target, show)
        assert heard == [('last', show)] and target.got == 3
        app_events.listen(app, last, (hide,))  # again: the new kinds instead of the old
        heard.clear()
        send(target, show)
        assert heard == [('first', show)]
    finally:
        assert app_events.unlisten(first) and app_events.unlisten(last)
    assert not app_events.unlisten(first)
    heard.clear()
    send(target, show)
    assert heard == []


def test_an_error_and_a_deleted_listener_do_not_stop_the_others(app, monkeypatch):  # noqa: F811
    import shiboken6

    heard, said, target = [], [], Target()
    monkeypatch.setattr(sys, 'excepthook', lambda kind, *rest: said.append(kind))
    kind = QEvent.Type.User
    good, bad, gone = Ear('good', heard), Ear('bad', heard, 'error'), Ear('gone', heard)
    for ear in (good, bad, gone):
        app_events.listen(app, ear, (kind,))
    try:
        shiboken6.delete(gone)
        send(target, kind)
        assert [name for name, _ in heard] == ['bad', 'good'] and said == [ValueError] and target.got == 1
        del gone
        assert all(reference() is not None for reference, _ in app_events._dispatcher.listeners)
    finally:
        app_events.unlisten(good)
        app_events.unlisten(bad)


def test_an_error_kept_by_pyside_does_not_lose_the_event(app, monkeypatch):  # noqa: F811
    said, heard = [], []
    monkeypatch.setattr(sys, 'excepthook', lambda kind, value, trace: said.append(str(value)))

    class Event:
        def __init__(self, message):
            self.message = message

        def type(self):
            message, self.message = self.message, None
            if message:
                raise RuntimeError(message)
            return QEvent.Type.User

    ear = Ear('ear', heard)
    app_events.listen(app, ear, (QEvent.Type.User,))
    try:
        app_events._dispatcher.eventFilter(None, Event('Internal C++ object (QHeaderView) already deleted.'))
        assert len(heard) == 1 and said == []
        app_events._dispatcher.eventFilter(None, Event('another error'))
        assert len(heard) == 2 and said == ['another error']
    finally:
        app_events.unlisten(ear)


def test_no_python_filter_of_every_event_is_left_on_the_application():
    # each one costs ≈0.1 s of the start; the filters of a moment (a wait, Esc over a picker, a profile) are taken off
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    moments = {'azimuth/app_events.py', 'azimuth/tasks.py', 'azimuth/project_widgets.py',
               'modules/compass/actions/calculation_tools.py', 'modules/compass/actions/crystal_quick.py'}
    found = {path.relative_to(root).as_posix() for folder in ('azimuth', 'hub', 'modules')
             for path in (root / folder).rglob('*.py')
             if 'app.installEventFilter(' in (text := path.read_text(encoding='utf-8'))
             or 'instance().installEventFilter(' in text}
    assert found == moments
