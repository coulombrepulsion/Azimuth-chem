"""The buttons that scroll the tabs of a QTabWidget, one at each side of the row.

Qt puts both scroll buttons at the right end of the tab bar, over the last tabs. The owner (2026-12-13): the one
that scrolls left stands at the left of the tabs, the other at the right, and neither lies on the tabs.
side_scroll_buttons(tabs) hides the two buttons of Qt (the scroller of the bar gets no width) and gives the tab widget
two corner buttons that press them; the corner buttons are shown only while the tabs do not fit, and each is grey at
its end of the row. Returns (left, right).
"""

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QToolButton

from azimuth.i18n import tr
from azimuth.icons import icon

HIDE_NATIVE = 'QTabBar::scroller {width: 0px;} QTabBar QToolButton {width: 0px; border: none; background: transparent;}'


class _Watch(QObject):
    def __init__(self, tabs, refresh):
        super().__init__(tabs)
        self.refresh = refresh

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.LayoutRequest, QEvent.Type.Wheel):
            QTimer.singleShot(0, self.refresh)
        return False


def native_buttons(bar):
    """(left, right) scroll buttons of Qt in the tab bar, or (None, None)."""
    found = {b.arrowType(): b for b in bar.findChildren(QToolButton)}
    return found.get(Qt.ArrowType.LeftArrow), found.get(Qt.ArrowType.RightArrow)


def side_scroll_buttons(tabs):
    bar = tabs.tabBar()
    bar.setUsesScrollButtons(True)
    tabs.setStyleSheet(tabs.styleSheet() + ' ' + HIDE_NATIVE)
    made = []
    for glyph, title, corner in (('pan-left', 'Вкладки левее', Qt.Corner.TopLeftCorner),
                                 ('pan-right', 'Вкладки правее', Qt.Corner.TopRightCorner)):
        b = QToolButton(tabs)
        b.setObjectName('tabScroll')
        b.setAutoRaise(True)
        b.setAutoRepeat(True)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setIcon(icon(glyph))
        b.setProperty('quail_icon', glyph)
        b.setToolTip(tr(title))
        b.setAccessibleName(tr(title))
        b.setStyleSheet('QToolButton#tabScroll {border: none; background: transparent; padding: 4px 5px;}')
        tabs.setCornerWidget(b, corner)
        made.append(b)
    left, right = made

    def refresh():
        try:
            first, second = native_buttons(bar)
        except RuntimeError:  # the window is gone
            return
        needed = first is not None and second is not None and not first.isHidden()
        for mine, theirs in ((left, first), (right, second)):
            if mine.isHidden() == needed:
                mine.setVisible(needed)
            mine.setEnabled(bool(needed and theirs.isEnabled()))

    def press(side):
        first, second = native_buttons(bar)
        target = first if side < 0 else second
        if target is not None and target.isEnabled():
            target.click()
        refresh()

    left.clicked.connect(lambda: press(-1))
    right.clicked.connect(lambda: press(1))
    watch = _Watch(tabs, refresh)
    tabs._tab_scroll_watch = watch
    bar.installEventFilter(watch)
    tabs.installEventFilter(watch)
    tabs.currentChanged.connect(lambda *_: QTimer.singleShot(0, refresh))
    tabs.refresh_tab_scroll = refresh
    refresh()
    return left, right
