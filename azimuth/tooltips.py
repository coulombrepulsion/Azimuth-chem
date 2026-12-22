"""Long tooltips in a column: a plain tooltip of Qt is one line as wide as its text — across the whole screen for a
long one (the owner, 2026-12-07, «Длины связей по CSD…»: «слишком длинная подсказка»).

§1 PURPOSE
    Every tooltip of the program — of a widget, of an item of a menu — longer than LONG characters is shown as a column
    WIDTH px wide, its paragraphs (an empty line between them) apart, as the panel of «?» (azimuth/ui_windows.py).
§2 ALGORITHM
    install(app): one event filter of the application. On QEvent.ToolTip it takes the text Qt would show (a menu: the
    tooltip of the action under the pointer, when the menu shows tooltips and the tooltip is not just the name of the
    item; any other widget: its own toolTip()). A plain text longer than LONG is shown by QToolTip.showText as rich
    text in a table of WIDTH, and the event is taken; rich text (it lays itself out) and short texts go on to Qt.
§4 SPECIFICATION LONG, WIDTH; column(text) -> str | None (None: leave it to Qt); install(app) -> the filter.
§7 TESTS tests/gui/test_tooltips.py.
"""

import re
from html import escape

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QMenu, QToolTip

RICH = re.compile(r'<(?:[a-zA-Z][a-zA-Z0-9]*|/[a-zA-Z][a-zA-Z0-9]*)(?:\s[^<>]*)?/?>')  # a tag: rich text
LONG = 90  # characters: a shorter tooltip stays one line
WIDTH = 420  # px: the column of a long tooltip


def column(text):
    text = str(text or '')
    if len(text) <= LONG or RICH.search(text):
        return None
    paragraphs = ''.join(f'<p style="margin: 0 0 6px 0;">{escape(part).replace(chr(10), "<br>")}</p>'
                         for part in text.split('\n\n'))
    return f'<table width="{WIDTH}"><tr><td>{paragraphs}</td></tr></table>'


class _Filter(QObject):
    def eventFilter(self, obj, event):
        try:
            if event.type() != QEvent.Type.ToolTip or not hasattr(obj, 'toolTip'):
                return False
            if isinstance(obj, QMenu):
                if not obj.toolTipsVisible():
                    return False
                action = obj.actionAt(event.pos())
                if action is None:
                    return False
                tip = action.toolTip()
                if tip.replace('&', '') == action.text().replace('&', ''):
                    return False  # Qt gives the name of the item when it has no tooltip
                where = obj.actionGeometry(action)
            else:
                tip, where = obj.toolTip(), obj.rect()
            wrapped = column(tip)
            if wrapped is None:
                return False
            QToolTip.showText(event.globalPos(), wrapped, obj, where)
            return True
        except RuntimeError:  # a widget being deleted
            return False


def install(app):
    if getattr(app, '_azimuth_tooltips', None) is None:
        from azimuth import app_events

        app._azimuth_tooltips = _Filter(app)
        app_events.listen(app, app._azimuth_tooltips, (QEvent.Type.ToolTip,))
    return app._azimuth_tooltips
