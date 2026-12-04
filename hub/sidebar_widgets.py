"""The small widgets of the side panel and the window (moved from hub/chrome.py, 0.314.0 — the split of large files):
the wordmark appearing letter by letter (BrandMark), the veil over the page while the panel is open (Scrim), the side
panel as glass over the background of Ornament (PanelGlass), the arrow of a section that opens outside the window
(SiteArrow), the line joining the buttons of one section (NavGroup)."""

from PySide6.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import (
    QColor,
    QPen,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QWidget,
)


class BrandMark(QWidget):
    """The wordmark in the sidebar. While the panel opens it appears letter by letter (each letter fades
    in and rises 3 px); it never moves sideways, so nothing shakes during the slide."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = QPixmap()
        self._cuts = [0.0, 1.0]
        self.progress = 1.0

    def setPixmap(self, pixmap, cuts=None):
        self._pixmap = pixmap
        self._cuts = cuts or [0.0, 1.0]
        size = pixmap.deviceIndependentSize().toSize() if not pixmap.isNull() else QSize(0, 0)
        self.setFixedSize(size)
        self.update()

    def pixmap(self):
        return self._pixmap

    def set_progress(self, value):
        self.progress = max(0.0, min(1.0, value))
        self.update()

    def paintEvent(self, event):
        if self._pixmap.isNull() or self.progress <= 0:
            return
        painter = QPainter(self)
        ratio = self._pixmap.devicePixelRatio()
        width, height = self._pixmap.width() / ratio, self._pixmap.height() / ratio
        count = len(self._cuts) - 1
        moment = max(0.0, (self.progress - 0.18) / 0.82) * (count + 0.6)  # starts once the panel uncovers it
        for index in range(count):
            level = max(0.0, min(1.0, moment - index * 0.95))
            if level <= 0:
                break
            level = level * level * (3 - 2 * level)  # smoothstep
            left, right = self._cuts[index] * width, self._cuts[index + 1] * width
            painter.setOpacity(level)
            target = QRectF(left, (1 - level) * 3, right - left, height)
            source = QRectF(left * ratio, 0, (right - left) * ratio, height * ratio)
            painter.drawPixmap(target, self._pixmap, source)
        painter.end()


class Scrim(QWidget):
    """Light veil over the page while the panel is open; it darkens with the slide; a click closes."""

    def __init__(self, parent, on_press):
        super().__init__(parent)
        self.level = 0.0
        self.on_press = on_press
        self.setObjectName('scrim')

    def set_level(self, value):
        self.level = value
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(8, 12, 18, round(42 * self.level)))
        painter.end()

    def mousePressEvent(self, event):
        self.on_press()
        event.accept()


class PanelGlass(QWidget):
    """The side panel as glass (0.245.0, the owner: «нужно, чтоб панели имели прозрачность. В том числе левая панель.
    и убери у нее молекулы на бэкграунде, пусть она пропускает сквозь себя изолинии и картинки компаса/спектра»): the
    background of the page continued under the panel, blurred and moved as under the other panels. A child of the
    panel that follows its size and lies under its buttons; transparent for the mouse. source() gives the Ornament of
    the window (None: nothing is drawn)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setMinimumHeight(0)
        self.ink, self.dark = QColor('#2a62b8'), False
        self.reserve = lambda: 0  # px taken from the bottom by a widget that comes and goes (none does)
        self.source = lambda: None
        if parent is not None:
            parent.installEventFilter(self)
            self.setGeometry(parent.rect())
            self.lower()

    def eventFilter(self, watched, event):
        if watched is self.parent() and event.type() == QEvent.Type.Resize:
            self.setGeometry(watched.rect())
            self.lower()
        return False

    def set_color(self, ink, dark):
        self.ink, self.dark = QColor(ink), bool(dark)
        self.update()

    def offset(self):
        """Where the page begins, in the coordinates of this widget (None: the page is not in this window)."""
        ornament = self.source()
        if ornament is None or QWidget.window(ornament) is not self.window():
            return None
        window = self.window()
        return self.mapFrom(window, ornament.mapTo(window, QPoint(0, 0)))

    def paintEvent(self, event):
        ornament, offset = self.source(), self.offset()
        if offset is None or ornament.width() <= 0:
            return
        painter = QPainter(self)
        try:
            painter.setOpacity(ornament.PANEL_THROUGH)
            painter.translate(offset)
            ornament.paint_glass(painter)
        except Exception:  # noqa: BLE001 — a background never stops the painting of the panel
            pass
        finally:
            painter.end()


class SiteArrow(QWidget):
    """«↗» over the button of a section that opens outside the window — the Atlas of the site. At the right of
    the button in the open panel, in the top right corner of the icon on the narrow rail; transparent for the mouse.
    Drawn as two lines (not a character of the font: the typeface of the panel may have no arrows)."""

    def __init__(self, button):
        super().__init__(button)
        self.setObjectName('siteArrow')
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.color = QColor('#2a62b8')  # the accent of the panel (set_color follows the theme, as NavGroup)
        self.visible = None  # how much of the button is seen (place)
        button.installEventFilter(self)
        self.place()

    def set_color(self, ink):
        self.color = QColor(ink)
        self.update()

    def eventFilter(self, watched, event):
        if watched is self.parentWidget() and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.place()
        return False

    def narrow(self):
        """The rail: the panel shows less of the button than its width (the buttons keep the width of the open panel
        and the panel is cut to the rail — the arrow at the right of the button would be out of sight there)."""
        return self.visible is not None and self.visible < self.parentWidget().width()

    def place(self, visible=None):
        """visible: how much of the button the panel shows now (HubWindow._apply_progress, also while it slides)."""
        if visible is not None:
            self.visible = visible
        button = self.parentWidget()
        if self.narrow():  # in the top right corner of the icon (QPushButton#nav: padding 12 px, icon 22 px)
            self.setGeometry(35, 4, 11, 11)
        else:
            self.setGeometry(button.width() - 26, (button.height() - 14) // 2, 14, 14)
        self.raise_()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(self.color, 1.6 if self.narrow() else 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        m, w = 1.5, self.width() - 1.5
        painter.drawLine(QPointF(m, w), QPointF(w, m))  # the shaft, bottom left to top right
        head = w * 0.55
        painter.drawLine(QPointF(w - head, m), QPointF(w, m))  # the head: along the top
        painter.drawLine(QPointF(w, m), QPointF(w, m + head))  # and down the right side
        painter.end()


class NavGroup(QWidget):
    """Section buttons that belong together (Компас · Молекула and Компас · Кристалл), joined by a
    thin vertical line along their left edge (over the buttons, transparent for the mouse)."""

    def __init__(self, spacing=6, parent=None):
        from PySide6.QtWidgets import QFrame, QVBoxLayout

        super().__init__(parent)
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(spacing)
        self.line = QFrame(self)
        self.line.setObjectName('navGroupLine')
        self.line.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.set_color('#2a62b8')

    def add(self, button):
        self.column.addWidget(button)
        self.line.raise_()

    def set_color(self, ink, alpha=0.45):
        color = QColor(ink)
        self.line.setStyleSheet(
            f'QFrame#navGroupLine {{background: rgba({color.red()}, {color.green()}, {color.blue()}, {alpha}); border: none;}}'
        )

    def resizeEvent(self, event):
        self.line.setGeometry(1, 10, 1, max(0, self.height() - 20))
        self.line.raise_()
        super().resizeEvent(event)
