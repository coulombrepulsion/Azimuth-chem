"""MoleculeArt — the little line drawings of molecules and crystal cells (moved from hub/chrome.py, 0.314.0 — the
split of large files; the site draws the same, tests/hub/test_hub.py)."""

import math

from PySide6.QtCore import (
    QEvent,
    QPointF,
    QRectF,
    Qt,
)
from PySide6.QtGui import (
    QColor,
    QPen,
    QPainter,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QWidget,
)


class MoleculeArt(QWidget):
    """Molecules drawn in thin lines on the side panel, in the spirit of the scales on the pages.
    Since 0.245.0 the window does not show them (PanelGlass took their place); the class stays as the source of the
    same drawings of the site (tests/hub/test_hub.py compares the two).
    The background of the whole panel, under its buttons (a child of the panel
    that follows its size, not an item of its column): two columns — the rail (seen when the panel is narrow)
    and the wide part — from the line under the name to the bottom, scattered about a row every ROW px; twelve molecules
    and three cells of
    crystals, mixed once (ORDER) so that the picture is the same at every start; faint (alpha ART_ALPHA), transparent
    for the mouse."""

    ART_ALPHA = {False: 0.22, True: 0.19}
    # nothing above the line under the name (top() — set by the window, the bottom of that line); a row every ROW px
    # in each column (was 74 — a third fewer drawings), each moved from its place of the grid by up to ±JITTER_Y px
    # down or up and across its column (the rail ±RAIL px, the wide part ±WIDE px), turned by any angle (a cell — by
    # no more than CELL_TURN °, it must stay a cell)
    TOP, ROW, EDGE, REACH = 112, 104, 26, 30  # px: the line under the name, the step, the bottom margin, half a drawing
    JITTER_Y, RAIL, WIDE, CELL_TURN = 22, 9, 30, 28
    COLUMNS = ((34, 0.0, RAIL), (132, 0.5, WIDE))  # (x of the centre px, shift in rows, ± px across)
    # the order of the drawings (indices of drawings()), mixed by hand: no two alike next to each other, about every
    # sixth one a cell of a crystal («пару ячеек»)
    ORDER = ((0, 5, 12, 8, 2, 10, 6, 3, 14, 9, 1, 7, 11, 4, 13), (7, 3, 9, 1, 11, 13, 4, 6, 0, 8, 2, 10, 5, 12, 14))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setMinimumHeight(0)
        self.ink = QColor('#2a62b8')
        self.dark = False
        self.reserve = lambda: 0  # px taken from the bottom by a widget that comes and goes (none does)
        self.top = lambda: self.TOP  # y of the line under the name — nothing is drawn above it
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

    def drawings(self):
        return (self._benzene, self._water, self._chain, self._methane, self._ammonia, self._carbon_dioxide,
                self._ethene, self._naphthalene, self._pyridine, self._ethanol, self._cyclopentane, self._formaldehyde,
                self._cubic_cell, self._centred_cell, self._hexagonal_cell)

    @staticmethod
    def _scatter(row, column, salt):
        """A number 0 … 1 of that place — a fixed scatter (no random numbers: the picture never changes)."""
        n = (row * 374761393 + column * 668265263 + salt * 2246822519 + 3266489917) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 0xFFFF

    def places(self, height=None):
        """[(drawing index, x, y, turn °, scale)] for a panel of that height — the same for the same height."""
        height = self.height() if height is None else height
        try:
            top = float(self.top())
        except Exception:  # noqa: BLE001 — a background must not stop painting
            top = self.TOP
        cells = len(self.drawings()) - 3
        found = []
        for column, ((x, shift, across), order) in enumerate(zip(self.COLUMNS, self.ORDER)):
            row = 0
            while True:
                base = top + self.REACH + 8 + (row + shift) * self.ROW
                if base > height - self.EDGE:
                    break
                r = [self._scatter(row, column, salt) for salt in range(4)]
                index = order[row % len(order)]
                y = min(max(base + (2 * r[0] - 1) * self.JITTER_Y, top + self.REACH), height - self.EDGE)
                turn = (2 * r[2] - 1) * (self.CELL_TURN if index >= cells else 180)
                found.append((index, x + (2 * r[1] - 1) * across, y, turn, 0.74 + 0.30 * r[3]))
                row += 1
        return found

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        ink = QColor(self.ink)
        ink.setAlphaF(self.ART_ALPHA[self.dark])
        painter.setPen(QPen(ink, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        drawings = self.drawings()
        try:
            painter.setClipRect(QRectF(0, float(self.top()) + 2, self.width(), self.height()))  # never over the line
        except Exception:  # noqa: BLE001
            pass
        for index, x, y, turn, scale in self.places():
            painter.save()
            painter.translate(x, y)
            painter.rotate(turn)
            painter.scale(scale, scale)
            try:
                drawings[index](painter, QPointF(0, 0))
            except Exception:  # noqa: BLE001 — a background must not stop painting
                pass
            painter.restore()
        painter.end()

    @staticmethod
    def _atom(painter, centre, r):
        painter.drawEllipse(centre, r, r)

    def _benzene(self, painter, c):
        r = 17
        points = [c + QPointF(r * math.cos(math.radians(90 + 60 * k)), -r * math.sin(math.radians(90 + 60 * k))) for k in range(6)]
        painter.drawPolygon(QPolygonF(points))
        painter.drawEllipse(c, r * 0.58, r * 0.58)
        for p in points:  # the C–H bonds, short
            d = (p - c) / r
            painter.drawLine(p, p + d * 7)

    def _water(self, painter, c):
        o = c + QPointF(0, -6)
        self._atom(painter, o, 6)
        for sign in (-1, 1):
            a = math.radians(90 + sign * 52.25)
            d = QPointF(math.cos(a), math.sin(a))
            h = o + d * 21
            painter.drawLine(o + d * 6, h - d * 4)
            self._atom(painter, h, 4)

    def _chain(self, painter, c):
        points = [c + QPointF(-21 + 14 * k, (-6 if k % 2 else 6)) for k in range(4)]
        for p, q in zip(points, points[1:]):
            painter.drawLine(p, q)
        for p in points:
            self._atom(painter, p, 2.2)
        painter.drawLine(points[1] + QPointF(0, -2.2), points[1] + QPointF(0, -14))  # a substituent
        self._atom(painter, points[1] + QPointF(0, -17), 3)

    def _methane(self, painter, c):
        self._atom(painter, c, 5)
        ends = [QPointF(0, -20), QPointF(-18, 9), QPointF(15, 12), QPointF(15, -7)]
        for k, e in enumerate(ends):
            d = e / math.hypot(e.x(), e.y())
            pen = painter.pen()
            if k == 3:  # the bond behind the carbon: dashed
                dashed = QPen(pen)
                dashed.setStyle(Qt.PenStyle.DashLine)
                painter.setPen(dashed)
            painter.drawLine(c + d * 5, c + e)
            painter.setPen(pen)
            self._atom(painter, c + e + d * 3, 3)

    # more molecules and the cells of crystals -------------------------------------------------------
    def _bonded(self, painter, centre, r, ends, small=3):
        """An atom of radius r with bonds to the atoms at centre + e of `ends` (radius `small`)."""
        self._atom(painter, centre, r)
        for e in ends:
            d = e / math.hypot(e.x(), e.y())
            painter.drawLine(centre + d * r, centre + e - d * small)
            self._atom(painter, centre + e, small)

    def _ammonia(self, painter, c):
        self._bonded(painter, c + QPointF(0, -5), 5.5, [QPointF(-17, 13), QPointF(0, 20), QPointF(17, 13)])

    def _carbon_dioxide(self, painter, c):
        self._atom(painter, c, 4)
        for sign in (-1, 1):
            o = c + QPointF(sign * 21, 0)
            self._atom(painter, o, 5.5)
            for dy in (-2, 2):  # the double bonds
                painter.drawLine(c + QPointF(sign * 4.5, dy), o - QPointF(sign * 6, -dy))

    def _ethene(self, painter, c):
        left, right = c + QPointF(-9, 0), c + QPointF(9, 0)
        for dy in (-2, 2):
            painter.drawLine(left + QPointF(0, dy), right + QPointF(0, dy))
        for carbon, sign in ((left, -1), (right, 1)):
            for dy in (-13, 13):
                h = carbon + QPointF(sign * 11, dy)
                painter.drawLine(carbon, h)
                self._atom(painter, h + QPointF(sign * 2, dy / 6.5), 2.6)

    def _ring(self, c, r, n, start=90):
        return [c + QPointF(r * math.cos(math.radians(start + 360 / n * k)), -r * math.sin(math.radians(start + 360 / n * k)))
                for k in range(n)]

    def _naphthalene(self, painter, c):
        r = 13
        half = r * math.cos(math.radians(30))
        for sign in (-1, 1):
            centre = c + QPointF(sign * half, 0)
            painter.drawPolygon(QPolygonF(self._ring(centre, r, 6)))
            painter.drawEllipse(centre, r * 0.55, r * 0.55)

    def _pyridine(self, painter, c):
        r = 16
        points = self._ring(c, r, 6)
        for k in range(6):
            p, q = points[k], points[(k + 1) % 6]
            d = (q - p) / math.hypot((q - p).x(), (q - p).y())
            painter.drawLine(p + d * (5 if k == 0 else 0), q - d * (5 if k == 5 else 0))  # the gap of the nitrogen
        self._atom(painter, points[0], 5)
        painter.drawEllipse(c, r * 0.55, r * 0.55)

    def _ethanol(self, painter, c):
        points = [c + QPointF(-20, 6), c + QPointF(-6, -6), c + QPointF(8, 6)]
        for p, q in zip(points, points[1:]):
            painter.drawLine(p, q)
        for p in points[:2]:
            self._atom(painter, p, 2.2)
        self._atom(painter, points[2] + QPointF(4, 3), 5)  # the oxygen
        painter.drawLine(points[2] + QPointF(8.5, 0.5), points[2] + QPointF(18, -7))
        self._atom(painter, points[2] + QPointF(20.5, -9), 2.8)

    def _cyclopentane(self, painter, c):
        points = self._ring(c, 15, 5)
        painter.drawPolygon(QPolygonF(points))
        for p in points:
            self._atom(painter, p, 2.2)

    def _formaldehyde(self, painter, c):
        carbon, oxygen = c + QPointF(0, 4), c + QPointF(0, -17)
        self._atom(painter, oxygen, 5.5)
        for dx in (-2, 2):
            painter.drawLine(carbon + QPointF(dx, 0), oxygen + QPointF(dx, 5.5))
        for sign in (-1, 1):
            h = carbon + QPointF(sign * 14, 11)
            painter.drawLine(carbon, h)
            self._atom(painter, h + QPointF(sign * 2, 1.6), 2.8)

    def _cell(self, painter, c, a, shift, atoms=True):
        """A cube in projection: the front square of side a, the back one moved by `shift` and dashed where hidden."""
        front = [c + QPointF(-a / 2, -a / 2 + 4), c + QPointF(a / 2, -a / 2 + 4), c + QPointF(a / 2, a / 2 + 4), c + QPointF(-a / 2, a / 2 + 4)]
        back = [p + shift for p in front]
        painter.drawPolygon(QPolygonF(front))
        pen = painter.pen()
        dashed = QPen(pen)
        dashed.setStyle(Qt.PenStyle.DashLine)
        for k in range(4):
            hidden = k == 3  # the lower left corner of the back face is behind the cube
            painter.setPen(dashed if hidden else pen)
            painter.drawLine(front[k], back[k])
            painter.setPen(dashed if hidden or (k + 1) % 4 == 3 else pen)
            painter.drawLine(back[k], back[(k + 1) % 4])
        painter.setPen(pen)
        if atoms:
            for p in front + back:
                self._atom(painter, p, 2.4)
        return front, back

    def _cubic_cell(self, painter, c):
        """Rock salt in a line: the cube with atoms at the corners and the other ion on the middles of the front edges."""
        front, _back = self._cell(painter, c, 26, QPointF(11, -9))
        for k in range(4):
            self._atom(painter, (front[k] + front[(k + 1) % 4]) / 2, 1.5)

    def _centred_cell(self, painter, c):
        """A body-centred cube (CsCl, α-Fe): the atom in the middle, its dashed lines to two corners."""
        front, back = self._cell(painter, c, 26, QPointF(11, -9))
        centre = (front[0] + back[2]) / 2
        self._atom(painter, centre, 4)
        pen = painter.pen()
        dashed = QPen(pen)
        dashed.setStyle(Qt.PenStyle.DotLine)
        painter.setPen(dashed)
        painter.drawLine(centre, front[3])
        painter.drawLine(centre, back[1])
        painter.setPen(pen)

    def _hexagonal_cell(self, painter, c):
        """A hexagonal prism (graphite, hcp): two flattened hexagons and the vertical edges."""
        def hexagon(centre):
            return [centre + QPointF(17 * math.cos(math.radians(60 * k)), -7 * math.sin(math.radians(60 * k))) for k in range(6)]

        top, bottom = hexagon(c + QPointF(0, -11)), hexagon(c + QPointF(0, 13))
        painter.drawPolygon(QPolygonF(top))
        pen = painter.pen()
        dashed = QPen(pen)
        dashed.setStyle(Qt.PenStyle.DashLine)
        for k in range(6):
            behind = k in (1, 2)  # the far edges of the bottom and the far vertical ones
            painter.setPen(dashed if k in (0, 1, 2) else pen)
            painter.drawLine(bottom[k], bottom[(k + 1) % 6])
            painter.setPen(dashed if behind else pen)
            painter.drawLine(top[k], bottom[k])
        painter.setPen(pen)
        for p in top + bottom:
            self._atom(painter, p, 2.2)
