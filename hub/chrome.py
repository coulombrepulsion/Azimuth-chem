"""Hub window decorations: faint scales (Ornament), the side panel as glass (PanelGlass), the wordmark widget, the sidebar
scrim (moved from window.py).

0.245.0: the depth of the background — light, shadows of the panels, isolines of the home page, the gyroscope of the
azimuth, panels as glass (hub/backdrop.py holds the drawing; Ornament and PanelGlass put it on the window)."""

import math

from PySide6.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QColor,
    QRegion,
    QPen,
    QPainter,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractScrollArea,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStatusBar,
    QTabBar,
    QTabWidget,
    QWidget,
)


class Ornament(QWidget):
    """Very faint scales in every section: the azimuth dial in the upper right corner (an
    arc with marks every 5 deg, longer every 30 deg, two circles and the cardinal lines) and the sextant
    in the lower left corner (marks every 3 deg, longer every 15 deg, an inner arc, the index arm and
    the guide star). Drawn over the page but transparent for the mouse, with low alpha so that they
    never compete with the text.

    The scales lie on the background: wherever they pass under something with a filled surface they keep only THROUGH of
    their strength, as if seen through a not quite opaque layer. Full strength remains on the bare page; the
    section header is glass as the panels since 0.248.6. Surfaces (see is_surface): panels and blocks (cards, the optimization steps drawer, Quill's bubble,
    notices), buttons with a background (not the transparent icon buttons unless checked), combo and spin boxes, line
    edits, text and table views, tab bars and tab panes, the status bar, and the custom-drawn fields (the molecule,
    plots, the element tile). Text labels and layout containers are not surfaces. The area is a union of rectangles
    clipped to what is on screen, rebuilt on every paint (cheap: no path arithmetic)."""

    THROUGH = 0.65  # share of the scales seen through a surface (0.2 in 0.35–0.46, 0.45 until 0.248.6 — the owner: «левые
    # нижние картинки разделов пусть лучше немного просвечивают сквозь панели»)
    MARGIN = 240  # px left of the page the background is drawn for: what continues under the side panel (PanelGlass)
    TICK = 40  # ms between the frames of the gyroscope
    PULSE_TICK = 50  # ms between the frames of the pulsing stars of the home page
    INTRO = 2.6  # s: the picture of a section moves this long after the section opens (0.246.0)
    CORNER = 340  # px: the square of the lower left corner a frame of that motion repaints
    PANEL = (120, 60)  # px: a surface at least this large throws a shadow
    PANEL_NAMES = {'card', 'trajectoryDrawer', 'projectPane', 'bubble', 'notice', 'error', 'code'}
    ROUND = {'card': 12, 'projectPane': 12, 'densityDrawer': 12, 'resultCard': 12, 'resultGroup': 14, 'bubble': 12,
             'sideSearchPanel': 10}  # px: the radius of the corners of a surface (0.248.0: its corners are page)
    PANEL_THROUGH = 0.9  # how strongly the side panel shows the background (0.248.0: «Левая панель как-то слабо
    # прозрачная»; THROUGH until then)
    SURFACE_NAMES = {'card', 'trajectoryDrawer', 'projectPane', 'bubble', 'notice', 'error', 'toolRule', 'panelRule', 'code'}
    BACKGROUNDS = {'HomeBackdrop', 'Ornament', 'Scrim', 'BrandMark'}  # custom-drawn, but page or decoration
    DRAWN = {'MoleculeView', 'IRSpectrum', 'EnergyPlot', 'ElementTile'}  # custom-drawn fields

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.ink = QColor('#2a62b8')
        self.dark = False
        self.section = 'sextant'
        from hub.backdrop import Gyro

        self.gyro = Gyro()  # flat and still until the home page is shown
        self.intro = None  # s since the section opened while its picture moves; None — at rest
        self.panels = []  # the rectangles that throw shadows (surface_region fills it)
        self.listeners = []  # called when what lies on the background changed (PanelGlass redraws itself)
        self._glass = (None, None)  # (what it was drawn for, the picture seen under the panels)
        self._regions = None  # (surfaces, opaque) of the last whole painting: the frames of the gyroscope reuse them
        self._gyro_picture = (None, None, None)
        self._frame = False
        self._clock = None
        self.timer = QTimer(self)
        self.timer.setInterval(self.TICK)
        self.timer.timeout.connect(self._tick)
        # the stars of the nitro group pulse while the home page is seen (backdrop.draw_nitro_stars): their own slow
        # timer, a frame repaints their rectangle only
        self.pulse_timer = QTimer(self)
        self.pulse_timer.setInterval(self.PULSE_TICK)
        self.pulse_timer.timeout.connect(self._pulse_tick)
        self._pulse_start = None
        # a panel moved or resized (the drawer of the structure slid out, a splitter dragged): the whole background
        # again, its glass under the panels where they are now — not the regions of the last frame of the gyroscope
        # (0.249.4, the owner: «При открытии панели структуры» the glass stayed in strips where the panels had stood)
        self._layout_pending = False
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    LAYOUT_EVENTS = (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide)

    def eventFilter(self, watched, event):
        if event.type() in self.LAYOUT_EVENTS and not self._layout_pending and watched is not self \
                and isinstance(watched, QWidget) and QWidget.window(watched) is QWidget.window(self):
            self._layout_pending = True  # many widgets move at once: one painting after them
            QTimer.singleShot(0, self._relaid)
        return False

    def _relaid(self):
        self._layout_pending = False
        self._regions = None
        if self.isVisible():
            self.update()

    def set_color(self, ink, dark=None):
        self.ink = QColor(ink)
        self.dark = self.ink.lightnessF() > 0.6 if dark is None else bool(dark)  # the ink of the dark theme is light
        self._changed()

    def set_section(self, ident):
        """The picture in the lower left corner follows the section (the home page: the isolines); the gyroscope
        turns on the home page and comes to its flat position elsewhere."""
        changed = ident != self.section
        self.section = ident
        if ident == 'home':
            self.gyro.start()
        else:
            self.gyro.leave()
        if changed and ident in ('compass', 'crystal', 'sextant', 'spectrum'):
            self.intro = 0.0  # the needle swings and settles, the index arm too, the bands rise
        elif changed:
            self.intro = None
        self._run()
        self._changed()

    def phase(self):
        """The time of the motion of the picture of the section (large when it is at rest)."""
        return self.INTRO * 4 if self.intro is None else self.intro

    @staticmethod
    def swing(t, amplitude, decay, rate):
        """A swing that dies away: degrees at the time t s."""
        return amplitude * math.exp(-t / decay) * math.cos(t * rate)

    def corner_rect(self):
        return QRect(0, self.height() - self.CORNER, self.CORNER, self.CORNER)

    def _changed(self):
        self._glass = (None, None)
        self._gyro_picture = (None, None, None)
        self.update()
        for listener in self.listeners:
            listener()

    # the gyroscope: a timer while it moves and the layer is seen; a frame repaints its square only
    def gyro_rect(self):
        side = self.gyro.size()
        right, top = self.gyro.CENTRE
        return QRect(round(self.width() - right - side / 2), round(top - side / 2), side, side)

    def pulse_time(self):
        """s since the stars began to pulse (0 at rest: the stars as drawn still)."""
        import time

        return 0.0 if self._pulse_start is None else time.monotonic() - self._pulse_start

    def pulse_rect(self):
        """Where the pulsing stars are: on the bare page and as through the glass of a panel (moved, enlarged)."""
        from hub import backdrop

        rect = backdrop.nitro_rect(self.height())
        return (rect.toAlignedRect() | self._through_glass(rect).toAlignedRect()).adjusted(-2, -2, 2, 2)

    @staticmethod
    def _through_glass(rect):
        """A rectangle of the page as backdrop.draw_glass shows it under a panel: ×GROW, moved by SHIFT."""
        from hub import backdrop

        return QRectF(rect.left() * backdrop.GROW + backdrop.SHIFT[0], rect.top() * backdrop.GROW + backdrop.SHIFT[1],
                      rect.width() * backdrop.GROW, rect.height() * backdrop.GROW)

    def _pulse_tick(self):
        if self.section != 'home' or not self.isVisible():
            self.pulse_timer.stop()
            return
        self._frame = True
        try:
            self.repaint(self.pulse_rect())
        finally:
            self._frame = False

    def _run_pulse(self):
        from azimuth.polish import animations_allowed

        if self.section == 'home' and self.isVisible() and animations_allowed():
            if not self.pulse_timer.isActive():
                import time

                self._pulse_start = time.monotonic()
                self.pulse_timer.start()
        else:
            self.pulse_timer.stop()
            self._pulse_start = None

    def _run(self):
        self._run_pulse()
        if (self.gyro.moving or self.intro is not None) and self.isVisible():
            if not self.timer.isActive():
                import time

                self._clock = time.monotonic()
                self.timer.start()
        else:
            self.timer.stop()

    def _tick(self):
        import time

        now = time.monotonic()
        step = now - (self._clock or now)
        turning = self.gyro.moving
        moving = self.gyro.advance(step)
        self._clock = now
        corner = self.intro is not None
        if corner:
            self.intro += max(0.0, min(step, 0.1))
            if self.intro >= self.INTRO:
                self.intro = None  # the last frame draws the picture at rest
        self._frame = True
        try:
            if turning:
                self._gyro_picture = (None, None, None)
                self.repaint(self.gyro_rect())
            if corner:
                self.repaint(self.corner_rect())
                if self.intro is None:  # at rest: the glass shows the picture again (0.249.60: not every frame)
                    for listener in self.listeners:  # the side panel shows the corner through its glass
                        listener()
        finally:
            self._frame = False
        if not (moving or self.intro is not None) or not self.isVisible():
            self.timer.stop()

    def showEvent(self, event):
        super().showEvent(event)
        self._run()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.timer.stop()
        self.pulse_timer.stop()
        self._pulse_start = None

    @classmethod
    def is_surface(cls, widget):
        """True when the widget paints a filled surface of its own."""
        name, kind = QWidget.objectName(widget), type(widget).__name__  # see surface_region
        if name in cls.SURFACE_NAMES or kind in cls.DRAWN:
            return True
        if name == 'sectionHeader':  # glass as the panels (0.248.6: «шапка с меню тоже… частично прозрачная, как из стекла»)
            return True
        if kind in cls.BACKGROUNDS or name in ('nav', 'lang', 'scrim'):
            return False
        if isinstance(widget, QAbstractButton):
            if QWidget.property(widget, 'iconic'):
                return widget.isCheckable() and widget.isChecked()  # transparent unless checked
            return isinstance(widget, QPushButton) and not widget.isFlat()
        if isinstance(widget, (QComboBox, QAbstractSpinBox, QLineEdit, QTabBar, QStatusBar, QTabWidget)):
            return True
        if isinstance(widget, QAbstractScrollArea) and not isinstance(widget, QScrollArea):
            return True  # text edits, tables, lists (a QScrollArea is only a container)
        return False

    # the methods of QWidget called as QWidget.size(w), QWidget.window(w)…, not w.size(): a widget may have an
    # attribute of that name of its own — the list «size» of «Карты и профили», the render window «window» of the VTK
    # view of Compass («'QComboBox' / 'vtkWin32OpenGLRenderWindow' object is not callable» at every paint, the user's
    # reports from Windows)
    def surface_region(self):
        """The visible surfaces under the ornament, in its own coordinates."""
        region = QRegion()
        panels = self.panels = []
        shapes = self.shapes = []  # (the whole widget, the radius of its corners, the part seen): surface_mask
        host = self.parentWidget()
        if host is None:
            return region
        bounds = self.rect()
        for widget in host.findChildren(QWidget):
            through = QWidget.testAttribute(widget, Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            if not QWidget.isVisible(widget) or through:
                continue  # hidden pages, the ornament itself, the fading still of a section change
            if QWidget.window(widget) is not self.window() or not self.is_surface(widget):
                continue
            # Where it is on screen: the widget clipped by every ancestor up to the host; nothing inside
            # the section header (the scales stay at full strength there).
            seen = QRect(self.mapFrom(host, QWidget.mapTo(widget, host, QPoint(0, 0))), QWidget.size(widget))
            if isinstance(widget, QTabWidget):
                seen.setTop(seen.top() + widget.tabBar().height())  # the pane; the bar is a surface itself
            ancestor, header = QWidget.parentWidget(widget), False
            while ancestor is not None and ancestor is not host:
                header = header or QWidget.objectName(ancestor) == 'sectionHeader'
                place = self.mapFrom(host, QWidget.mapTo(ancestor, host, QPoint(0, 0)))
                seen = seen.intersected(QRect(place, QWidget.size(ancestor)))
                ancestor = QWidget.parentWidget(ancestor)
            seen = seen.intersected(bounds)
            if ancestor is not None and not header and not seen.isEmpty():
                radius = self.ROUND.get(QWidget.objectName(widget), 0)
                if radius:  # the rounded corners are not of the surface (they showed as square corners, 0.245.0)
                    whole = QRect(self.mapFrom(host, QWidget.mapTo(widget, host, QPoint(0, 0))), QWidget.size(widget))
                    region = region.united(self._rounded(whole, radius).intersected(QRegion(seen)))
                    shapes.append((QRectF(whole), radius, QRect(seen)))
                else:
                    region = region.united(seen)
                    shapes.append((QRectF(seen), 0, QRect(seen)))
                if seen.width() >= self.PANEL[0] and seen.height() >= self.PANEL[1] and self.is_panel(widget):
                    panels.append(seen)
        self.panels = [p for p in panels if not any(q is not p and q.contains(p) and q != p for q in panels)]
        return region

    @staticmethod
    def _rounded(rect, radius):
        from PySide6.QtGui import QPainterPath

        path = QPainterPath()
        path.addRoundedRect(QRectF(rect), radius, radius)
        return QRegion(path.toFillPolygon().toPolygon())

    @classmethod
    def is_panel(cls, widget):
        """A surface that lies on the page as a panel (it throws a shadow): a card or a drawer, a field drawn by the
        program, a table or a text, a pane of tabs — not a button or a field of one line."""
        name, kind = QWidget.objectName(widget), type(widget).__name__
        if name in cls.PANEL_NAMES or kind in cls.DRAWN or isinstance(widget, QTabWidget):
            return True
        return isinstance(widget, QAbstractScrollArea) and not isinstance(widget, QScrollArea)

    ZONE = 430  # px: the corner squares where the scales are drawn (dial R 330 top right, cards about 270 lower left)

    def scale_zone(self):
        """The parts of the ornament where scales are drawn: the top right and the lower left squares."""
        w, h, z = self.width(), self.height(), self.ZONE
        return QRegion(w - z, 0, z, z).united(QRegion(0, h - z, z, z))

    def _covering(self, host):
        """[(widget, cover)] of the widgets under the host that hide the scales: those with ornament_cover and the
        pictures of Quill. 0.286.3: kept while the number of the widgets stays the same — every frame looked at all
        of them (two thousand) for the one field of Compass."""
        widgets = host.findChildren(QWidget)
        kept = getattr(self, '_covers', None)
        if kept is not None and kept[0] is host and kept[1] == len(widgets):
            return kept[2]
        found = []
        for widget in widgets:
            cover = getattr(widget, 'ornament_cover', None)
            if cover is None and QWidget.property(widget, 'quill'):  # a picture of Quill hides the scales
                cover = lambda within, w=widget: QRegion(QWidget.contentsRect(w))  # noqa: E731
            if cover is not None:
                found.append((widget, cover))
        self._covers = (host, len(widgets), found)
        return found

    def opaque_region(self):
        """What hides the scales completely — the molecule drawn in Compass (MoleculeView.ornament_cover),
        in the ornament's coordinates, clipped to the visible part of the view. Also Quill — labels with the
        property 'quill' and her picture in the empty field of Compass."""
        region = QRegion()
        host = self.parentWidget()
        if host is None:
            return region
        for widget, cover in self._covering(host):
            try:
                if not QWidget.isVisible(widget) or QWidget.window(widget) is not self.window():
                    continue
            except RuntimeError:  # a widget deleted while another took its place in the count: looked at anew
                self._covers = None
                continue
            origin = self.mapFrom(host, QWidget.mapTo(widget, host, QPoint(0, 0)))
            seen = QRect(origin, QWidget.size(widget))
            ancestor = QWidget.parentWidget(widget)
            while ancestor is not None and ancestor is not host:  # clipped by every ancestor, as in surface_region
                place = self.mapFrom(host, QWidget.mapTo(ancestor, host, QPoint(0, 0)))
                seen = seen.intersected(QRect(place, QWidget.size(ancestor)))
                ancestor = QWidget.parentWidget(ancestor)
            if ancestor is None or seen.isEmpty():
                continue
            zone = QRegion(seen).intersected(self.scale_zone())
            if zone.isEmpty():
                continue
            part = cover(zone.translated(-origin).boundingRect()).translated(origin).intersected(zone)
            if not part.isEmpty():
                region = region.united(part)
        return region

    def freeze_ornament(self):
        """While a panel slides, the scales are two pictures taken at its start — the bare page and the page as seen
        through glass; each frame puts them by the surfaces where they are at that moment (0.249.6: one picture of the
        whole ornament kept the glass of the panels where they had stood — light rounded strips in the gaps between the
        columns while the panel of structures came out or went back, the owner: «возможно из-за теней»).
        thaw_ornament draws them anew when it has stopped."""
        if getattr(self, '_frozen', None) is not None or not self.isVisible() or self.width() <= 0:
            return
        from PySide6.QtGui import QPixmap

        ratio = self.devicePixelRatioF() or 1.0

        def blank():
            picture = QPixmap(max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio)))
            picture.setDevicePixelRatio(ratio)
            picture.fill(Qt.GlobalColor.transparent)
            return picture

        bare, glass = blank(), blank()
        try:
            from hub import backdrop

            painter = QPainter(bare)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            try:
                backdrop.shade(painter, QRectF(self.rect()), self.dark)
                backdrop.edge_shadow(painter, self.height(), self.dark)
                self._art(painter)
                self._azimuth(painter)
            finally:
                painter.end()
            painter = QPainter(glass)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            try:
                painter.setOpacity(self.THROUGH)
                self.paint_glass(painter)
                self._azimuth(painter, glass=True)
            finally:
                painter.end()
        except Exception:  # noqa: BLE001 — drawn as usual then
            return
        self._frozen = (self.size(), bare, glass)

    def thaw_ornament(self):
        if getattr(self, '_frozen', None) is not None:
            self._frozen = None
            self._regions = None
            self.update()
            # once more on the next turn of the loop: the slide ends by setting the last width after thawing, and the
            # panels take it when their layout is done (0.249.5: strips of glass stayed where the panel had been)
            QTimer.singleShot(0, self._relaid)

    def paint_frozen(self, painter, frozen):
        """A frame of a slide: the bare page and the shadows round the surfaces where they are now, the glass under
        them (freeze_ornament)."""
        from hub import backdrop

        surfaces, opaque = self.surface_region(), self.opaque_region()
        outside = QRegion(self.rect()).subtracted(surfaces)
        painter.save()
        painter.setClipRegion(outside)
        backdrop.shadows(painter, self.panels, self.dark, (self.width(), self.height()))
        painter.setClipRegion(outside.subtracted(opaque))
        painter.drawPixmap(0, 0, frozen[1])
        painter.restore()
        under = surfaces.subtracted(opaque)
        if not under.isEmpty():
            painter.save()
            painter.setClipRegion(under)
            painter.drawPixmap(0, 0, frozen[2])
            painter.restore()

    def paintEvent(self, event):
        frozen = getattr(self, '_frozen', None)
        if frozen is not None and frozen[0] == self.size():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            try:
                self.paint_frozen(painter, frozen)
            except Exception:  # noqa: BLE001 — the background never stops the painting
                pass
            finally:
                painter.end()
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        try:
            if self._frame and self._regions is not None:  # a frame of the gyroscope: the window has not changed
                surfaces, opaque = self._regions
            else:
                surfaces, opaque = self._regions = (self.surface_region(), self.opaque_region())
            # what stands still is one picture, drawn again only when the window, the theme or the section changed
            # (0.248.10: a whole painting took 12–15 ms — the change of theme, whose ink uncovers the window frame by
            # frame, stuttered); the gyroscope is drawn over it
            moving = self.corner_moving()
            painter.drawPixmap(0, 0, self.still_picture(surfaces, opaque, corner=not moving))
            if moving:  # the still picture without it, built once; the picture of the section drawn over it
                self.paint_corner(painter, surfaces, opaque)
            self.paint_pulse(painter, surfaces, opaque)
            self.paint_gyro(painter, surfaces, opaque)
        except Exception as exc:  # noqa: BLE001 — 0.91.52: the background ornament never stops the painting
            if not getattr(self, '_paint_error', False):  # written once; no window «Что-то пошло не так» in a paint
                self._paint_error = True
                from azimuth.crash_report import format_exception, record

                record('exception', format_exception(type(exc), exc, exc.__traceback__))
        finally:  # ended even after an error (Qt warned «endPaint() called with active painter»)
            painter.end()

    def paint_depth(self, painter, surfaces):
        """The light and the shadows of the panels, on the bare page only (hub/backdrop.py)."""
        from hub import backdrop

        painter.save()
        painter.setClipRegion(QRegion(self.rect()).subtracted(surfaces))
        backdrop.shade(painter, QRectF(self.rect()), self.dark)
        backdrop.edge_shadow(painter, self.height(), self.dark)
        backdrop.shadows(painter, self.panels, self.dark, (self.width(), self.height()))
        painter.restore()

    def paint_layers(self, painter, surfaces, opaque=None, gyro=True):
        """The scales at full strength on the background; under the surfaces — at THROUGH and as through glass
        (blurred and moved); none under `opaque`. The gyroscope too (gyro), from a small copy of its picture made each
        frame."""
        if opaque is not None and not opaque.isEmpty():
            painter.setClipRegion(QRegion(self.rect()).subtracted(opaque))
            surfaces = surfaces.subtracted(opaque)
        if surfaces.isEmpty():
            self._art(painter)
            if gyro:
                self._azimuth(painter)
            return
        painter.save()
        base = QRegion(self.rect()) if opaque is None else QRegion(self.rect()).subtracted(opaque)
        painter.setClipRegion(base.subtracted(surfaces))
        self._art(painter)
        if gyro:
            self._azimuth(painter)
        painter.restore()
        painter.save()
        painter.setClipRegion(surfaces if opaque is None else surfaces.intersected(base))
        painter.setOpacity(self.THROUGH)
        self.paint_glass(painter)
        if gyro:
            self._azimuth(painter, glass=True)
        painter.restore()

    def paint_pulse(self, painter, surfaces, opaque=None):
        """The stars of the nitro group on the home page, as they are now, on the bare page (under the panels the
        glass shows them at rest)."""
        if self.section != 'home':
            return
        from hub import backdrop

        base = QRegion(self.rect()) if opaque is None or opaque.isEmpty() else QRegion(self.rect()).subtracted(opaque)
        strength, t = self.STRENGTH[self.dark], self.pulse_time()
        painter.save()
        painter.setClipRegion(base.subtracted(surfaces))
        backdrop.draw_nitro_stars(painter, self.height(), strength, t, self.dark)
        painter.restore()
        under = surfaces.intersected(base)
        if under.isEmpty():
            return
        # under a panel: as the glass shows the background — drawn GLASS times smaller (blurred when enlarged), moved
        # and enlarged, at THROUGH (two of the three stars lie under the cards of the home page)
        import math

        rect = backdrop.nitro_rect(self.height())
        small = QPixmap(max(1, math.ceil(rect.width() / backdrop.GLASS)), max(1, math.ceil(rect.height() / backdrop.GLASS)))
        small.fill(Qt.GlobalColor.transparent)
        inner = QPainter(small)
        try:
            inner.setRenderHint(QPainter.RenderHint.Antialiasing)
            inner.scale(1 / backdrop.GLASS, 1 / backdrop.GLASS)
            inner.translate(-rect.left(), -rect.top())
            backdrop.draw_nitro_stars(inner, self.height(), strength, t, self.dark)
        finally:
            inner.end()
        painter.save()
        painter.setClipRegion(under)
        painter.setOpacity(self.THROUGH)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(self._through_glass(rect), small, QRectF(small.rect()))
        painter.restore()

    def paint_gyro(self, painter, surfaces, opaque=None):
        """The gyroscope alone: whole on the bare page, as through glass under the surfaces, none under `opaque`."""
        base = QRegion(self.rect()) if opaque is None or opaque.isEmpty() else QRegion(self.rect()).subtracted(opaque)
        surfaces = surfaces.intersected(base)
        painter.save()
        painter.setClipRegion(base.subtracted(surfaces))
        self._azimuth(painter)
        painter.restore()
        if not surfaces.isEmpty():
            painter.save()
            painter.setClipRegion(surfaces)
            painter.setOpacity(self.THROUGH)
            self._azimuth(painter, glass=True)
            painter.restore()

    def _blank(self):
        ratio = self.devicePixelRatioF() or 1.0
        picture = QPixmap(max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio)))
        picture.setDevicePixelRatio(ratio)
        picture.fill(Qt.GlobalColor.transparent)
        return picture

    def surface_mask(self):
        """The surfaces (surface_region, its shapes) drawn opaque with smoothed edges: the rounded corners exactly as
        the style sheet draws those of a card. A QRegion of them is of whole pixels — its corner went past the smoothed
        one of the card, the shadow of the page lay on the card and the glass on the page: the corners looked cut, with
        a second edge (the owner, 2026-11-28, on Windows and on the Mac: «плохо скругленные углы»)."""
        mask = self._blank()
        painter = QPainter(mask)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0))
        try:
            for whole, radius, seen in getattr(self, 'shapes', ()):
                if radius:
                    painter.setClipRect(seen)
                    painter.drawRoundedRect(whole, radius, radius)
                else:
                    painter.setClipping(False)
                    painter.fillRect(seen, QColor(0, 0, 0))
        finally:
            painter.end()
        return mask

    def still_picture(self, surfaces, opaque, corner=True):
        """The light, the shadows and the background without the gyroscope, kept as one picture (0.248.10). The page
        and what lies under the surfaces are drawn apart and cut by surface_mask (0.249.32): smoothed corners."""
        ratio = self.devicePixelRatioF() or 1.0
        key = (self.width(), self.height(), ratio, self.ink.rgba(), self.dark, self.section, corner,
               tuple(r.getRect() for r in surfaces), tuple(r.getRect() for r in opaque))
        cached = getattr(self, '_still', (None, None))
        if cached[0] != key:
            from hub import backdrop

            base = QRegion(self.rect()) if opaque is None or opaque.isEmpty() else QRegion(self.rect()).subtracted(opaque)
            mask = self.surface_mask()
            # the page straight into the picture (a copy through a second picture lost the colour of its faint pixels:
            # 8 bits premultiplied), what lies under the surfaces apart, then put where the page was cut away
            picture, under = self._blank(), self._blank()
            painter = QPainter(picture)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            try:
                backdrop.shade(painter, QRectF(self.rect()), self.dark)
                backdrop.edge_shadow(painter, self.height(), self.dark)
                backdrop.shadows(painter, self.panels, self.dark, (self.width(), self.height()))
                painter.setClipRegion(base)
                self._art(painter, nitro=False, corner=corner)
                painter.setClipping(False)
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
                painter.drawPixmap(0, 0, mask)
            finally:
                painter.end()
            painter = QPainter(under)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            try:
                painter.setClipRegion(base)
                painter.setOpacity(self.THROUGH)
                self.paint_glass(painter)
                painter.setOpacity(1.0)
                painter.setClipping(False)
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
                painter.drawPixmap(0, 0, mask)
            finally:
                painter.end()
            painter = QPainter(picture)
            try:
                painter.drawPixmap(0, 0, under)
            finally:
                painter.end()
            cached = self._still = (key, picture)
        return cached[1]

    def glass(self):
        """The picture of the background seen under the panels (kept until the size, the section or the ink changes)."""
        from hub import backdrop

        moving = self.corner_moving()  # the moving picture of the section is drawn apart (paint_corner), not here
        key = (self.width(), self.height(), self.ink.rgba(), self.section, moving)
        if self._glass[0] != key:
            # the stars of the nitro group pulse under the panels too (paint_pulse draws them as through the glass)
            self._glass = (key, backdrop.glass_picture(lambda painter: self._art(painter, nitro=False, corner=not moving),
                                                       self.width(), self.height(), self.MARGIN))
        return self._glass[1]

    def paint_glass(self, painter):
        """The background as through a panel, in the coordinates of this layer (PanelGlass draws it on the side panel)."""
        from hub import backdrop

        backdrop.draw_glass(painter, self.glass(), self.MARGIN)

    def _scales(self, painter):
        self._art(painter)
        self._azimuth(painter)  # top right, in every section

    STRENGTH = {False: 1.6, True: 1.5}  # of the isolines and the stars of the home page, by the theme (dark)

    def corner_moving(self):
        """The picture of the section is moving (INTRO s after the section opened)."""
        return self.intro is not None and self.section in ('sextant', 'compass', 'crystal', 'spectrum')

    def paint_corner(self, painter, surfaces, opaque=None):
        """The moving picture of the section, a frame of its motion: on the bare page and at THROUGH under the
        surfaces (0.249.60: each frame built the still picture of the whole window again — up to 2.6 s of frames
        that were each as costly as a change of a section, on a Retina screen the motion «не такая плавная»)."""
        base = QRegion(self.corner_rect())
        if opaque is not None and not opaque.isEmpty():
            base = base.subtracted(opaque)
        under = surfaces.intersected(base)
        painter.save()
        painter.setClipRegion(base.subtracted(surfaces))
        self._art(painter, nitro=False)
        if not under.isEmpty():
            # under a surface as through its glass, as the still picture shows it at rest: drawn GLASS times smaller
            # (blurred when enlarged), moved by SHIFT and enlarged by GROW (0.249.60, the owner: «анимации слева снизу
            # накрываются стеклом только после окончания анимации, а до этого прозрачны и хорошо видны, и не смещены»)
            import math

            from hub import backdrop

            rect = QRectF(self.corner_rect())
            small = QPixmap(max(1, math.ceil(rect.width() / backdrop.GLASS)), max(1, math.ceil(rect.height() / backdrop.GLASS)))
            small.fill(Qt.GlobalColor.transparent)
            inner = QPainter(small)
            try:
                inner.setRenderHint(QPainter.RenderHint.Antialiasing)
                inner.scale(1 / backdrop.GLASS, 1 / backdrop.GLASS)
                inner.translate(-rect.left(), -rect.top())
                self._art(inner, nitro=False)
            finally:
                inner.end()
            painter.setClipRegion(under)
            painter.setOpacity(self.THROUGH)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(self._through_glass(rect), small, QRectF(small.rect()))
        painter.restore()

    def _art(self, painter, nitro=True, corner=True):
        """What lies still on the background: the isolines of the home page or the picture of the section (corner —
        False: without the picture of the section, drawn apart while it moves)."""
        if self.section == 'home':
            from hub import backdrop

            # the still picture leaves the stars of the nitro group to paint_pulse; the glass keeps them at rest
            backdrop.draw_isolines(painter, self.height(), self.ink, self.STRENGTH[self.dark], nitro=nitro)
        picture = {
            'sextant': self._sextant,
            'compass': self._compass,
            'crystal': self._compass,  # both Compasses have the compass card
            'spectrum': self._spectrum,
        }.get(self.section) if corner else None  # the book of the Atlas went with the Atlas (it is drawn on the site)
        if picture is not None:
            picture(painter)

    def _pen(self, alpha, width=1.0, style=Qt.PenStyle.SolidLine):
        color = QColor(self.ink)
        color.setAlphaF(alpha)
        return QPen(color, width, style)

    STAR_ALPHA = 0.75  # the guide star in gold — drawn stronger than the faint ink of the pictures (0.22)

    def star_colour(self, alpha=STAR_ALPHA):
        """The gold of the guide stars of Compass, Sextant and Spectrum (0.249.55, the owner: «у компаса, секстанта и
        спектра пусть звезда золотой будет на фоновой анимации») — the gold of the stars and the gyroscope of the home
        page: deep on the light page, light on the dark one."""
        from hub import backdrop

        color = QColor(backdrop.STAR if self.dark else backdrop.STAR_LIGHT)
        color.setAlphaF(alpha)
        return color

    def _star(self, painter, sx, sy, r1=7.0, alpha=STAR_ALPHA):
        color = self.star_colour(alpha)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        r2 = r1 * 0.3
        pts = [
            QPointF(sx + (r1 if k % 2 == 0 else r2) * math.sin(math.radians(k * 45)), sy - (r1 if k % 2 == 0 else r2) * math.cos(math.radians(k * 45)))
            for k in range(8)
        ]
        painter.drawPolygon(QPolygonF(pts))
        painter.setBrush(Qt.BrushStyle.NoBrush)

    def _compass(self, painter):
        """Компас: a quarter of a compass card — marks every 5°, longer every 45°, two rings, the needle to the north-east."""
        h = self.height()
        cx, cy, R = -36.0, h + 36.0, 236.0
        for deg in range(270, 361, 5):
            a = math.radians(deg)
            long = deg % 45 == 0
            painter.setPen(self._pen(0.20 if long else 0.10, 1.4 if long else 0.9))
            r0 = R - (20 if long else 9)
            painter.drawLine(QPointF(cx + R * math.cos(a), cy + R * math.sin(a)), QPointF(cx + r0 * math.cos(a), cy + r0 * math.sin(a)))
        painter.setPen(self._pen(0.11, 1.1))
        for r in (R, R * 0.74, R * 0.3):
            painter.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), 0, 90 * 16)
        turn = -45 + self.swing(self.phase(), 34.0, 1.0, 4.4)  # 0.246.0: it swings when the section opens
        a = math.radians(turn)  # the needle: a long thin diamond from the centre to the north-east
        tip = QPointF(cx + R * 0.92 * math.cos(a), cy + R * 0.92 * math.sin(a))
        side = math.radians(turn + 90)
        w = 9.0
        mid = QPointF(cx + R * 0.38 * math.cos(a), cy + R * 0.38 * math.sin(a))
        left = mid + QPointF(w * math.cos(side), w * math.sin(side))
        right = mid - QPointF(w * math.cos(side), w * math.sin(side))
        painter.setPen(self._pen(0.14, 1.1))
        painter.drawPolygon(QPolygonF([QPointF(cx, cy), left, tip, right]))
        painter.setPen(self._pen(0.08, 1.0, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(cx, cy), tip)
        north_east = math.radians(-45)  # the star stays where the needle comes to rest
        self._star(painter, cx + R * 1.12 * math.cos(north_east), cy + R * 1.12 * math.sin(north_east))

    def _spectrum(self, painter):
        """Спектр: an axis with marks and a few bands of a spectrum rising from it. Its start outside the corner, as the
        centres of the compass and of the sextant (tools/site_scales.py SPECTRUM_X0, SPECTRUM_DY)."""
        h = self.height()
        x0, y0, width = -100.0, h - 14.0, 380.0
        painter.setPen(self._pen(0.14, 1.2))
        painter.drawLine(QPointF(x0, y0), QPointF(x0 + width, y0))
        painter.drawLine(QPointF(x0, y0), QPointF(x0, y0 - 190))
        for k in range(0, 21):
            long = k % 5 == 0
            painter.setPen(self._pen(0.16 if long else 0.09, 1.0))
            x = x0 + k * width / 20
            painter.drawLine(QPointF(x, y0), QPointF(x, y0 + (9 if long else 5)))
        moment = self.phase()  # 0.246.0: on opening the bands rise one after another, from the left
        rise = [1 - (1 - max(0.0, min(1.0, (moment - 0.12 * k) / 0.8))) ** 3 for k in range(6)]
        bands = tuple((c, hgt * up, g) for (c, hgt, g), up in zip(
            ((0.18, 120, 9), (0.33, 62, 6), (0.47, 168, 7), (0.6, 40, 5), (0.74, 96, 11), (0.88, 54, 6)), rise))
        path = [QPointF(x0, y0)]
        for t in range(0, 381, 2):
            y = sum(hgt * g * g / ((t - c * width) ** 2 + g * g) for c, hgt, g in bands)
            path.append(QPointF(x0 + t, y0 - y))
        painter.setPen(self._pen(0.16, 1.2))
        painter.drawPolyline(QPolygonF(path))
        painter.setPen(self._pen(0.07, 1.0, Qt.PenStyle.DashLine))
        for c, hgt, _ in bands[::2]:
            painter.drawLine(QPointF(x0 + c * width, y0), QPointF(x0 + c * width, y0 - hgt - 12 * rise[2]))
        if rise[2] > 0:
            self._star(painter, x0 + 0.47 * width, y0 - (168 + 30) * rise[2], alpha=self.STAR_ALPHA * rise[2])

    def _sextant(self, painter):
        h = self.height()
        cx, cy, R = -36.0, h + 36.0, 236.0  # centre outside the corner: a quarter of the dial shows
        color = QColor(self.ink)
        for deg in range(270, 361, 3):
            a = math.radians(deg)
            long = deg % 15 == 0
            color.setAlphaF(0.20 if long else 0.10)
            painter.setPen(QPen(color, 1.4 if long else 0.9))
            r0 = R - (18 if long else 9)
            painter.drawLine(
                QPointF(cx + R * math.cos(a), cy + R * math.sin(a)),
                QPointF(cx + r0 * math.cos(a), cy + r0 * math.sin(a)),
            )
        color.setAlphaF(0.11)
        painter.setPen(QPen(color, 1.1))
        painter.drawArc(QRectF(cx - R, cy - R, 2 * R, 2 * R), 0, 90 * 16)
        inner = R * 0.70
        painter.drawArc(QRectF(cx - inner, cy - inner, 2 * inner, 2 * inner), 0, 90 * 16)
        color.setAlphaF(0.08)
        painter.setPen(QPen(color, 1.0, Qt.PenStyle.DashLine))
        a = math.radians(-38 + self.swing(self.phase(), -24.0, 0.9, 3.6))  # the index arm; 0.246.0: it swings
        painter.drawLine(QPointF(cx, cy), QPointF(cx + R * 1.06 * math.cos(a), cy + R * 1.06 * math.sin(a)))
        a = math.radians(-38)  # the guide star stays — gold, as in Compass and Spectrum
        self._star(painter, cx + R * 1.18 * math.cos(a), cy + R * 1.18 * math.sin(a))

    def _azimuth(self, painter, glass=False):
        """The azimuth as a gyroscope, top right, in every section: turning on the home page, flat and still elsewhere
        (hub.backdrop.Gyro). Drawn from a picture made once for each of its positions."""
        ratio = self.devicePixelRatioF() or 1.0
        key = (tuple(self.gyro.angles), self.ink.rgba(), ratio)
        if self._gyro_picture[0] != key:
            self._gyro_picture = (key, self.gyro.picture(self.ink, ratio), None)
        picture = self._gyro_picture[1]
        if not glass:
            painter.drawPixmap(self.gyro_rect().topLeft(), picture)
            return
        from hub import backdrop

        if self._gyro_picture[2] is None:  # under a panel: as the rest of the background — small, then enlarged
            side = max(1, round(self.gyro.size() / backdrop.GLASS))
            small = picture.scaled(side, side, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            small.setDevicePixelRatio(1.0)
            self._gyro_picture = (*self._gyro_picture[:2], small)
        place = QRectF(self.gyro_rect())
        grown = place.width() * backdrop.GROW
        target = QRectF(place.center().x() - grown / 2 + backdrop.SHIFT[0], place.center().y() - grown / 2 + backdrop.SHIFT[1], grown, grown)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(target, self._gyro_picture[2], QRectF(self._gyro_picture[2].rect()))
        painter.restore()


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
