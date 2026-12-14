"""Hub window decorations: faint scales (Ornament), the side panel as glass (PanelGlass), the wordmark widget, the sidebar
scrim (moved from window.py).

0.245.0: the depth of the background — light, shadows of the panels, isolines of the home page, the gyroscope of the
azimuth, panels as glass (hub/backdrop.py holds the drawing; Ornament and PanelGlass put it on the window).
0.314.0: the widgets of the side panel moved to hub/sidebar_widgets.py (BrandMark, Scrim, PanelGlass, SiteArrow,
NavGroup), the drawings of molecules to hub/molecule_art.py (MoleculeArt) — this file keeps the scales."""

import math

from PySide6.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    QRect,
    QRectF,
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
    ICON_ROUND = 8  # px: the corners of a checked icon button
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
                if not radius and isinstance(widget, QAbstractButton) and QWidget.property(widget, 'iconic'):
                    # a checked icon button is a rounded ground (QPushButton[iconic="true"]: 8 px): as a square its
                    # corners showed light on the shadow of the side panel under «Молекулы проекта» (the owner,
                    # 2026-12-13)
                    radius = self.ICON_ROUND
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
