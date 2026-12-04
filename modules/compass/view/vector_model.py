"""The model as vectors for SVG and PDF (0.308.0): atoms as circles with a radial gradient, bonds as quadrilaterals
with a gradient across, back to front — instead of the picture of the renderer (raster.py), which became pixels when
the drawing was enlarged (the owner, 2026-12-04: «снимки делаются не очень хорошего качества, еще и растровые»).

§1 THEORY
    The shading of raster.py, sampled: a sphere lit from the upper left in front (LIGHT) — I = AMBIENT + DIFFUSE n·L
    with the plateau FLAT — as a radial gradient whose focus is where n = L (brightest), the centre the colour itself,
    the rim AMBIENT; a rod — the same across its width (the normal turns from −p to +p, p the screen perpendicular)
    with the highlight SPECULAR (n·H)^SHININESS, as stops of a linear gradient across. A thin darker edge (CONTOUR) as
    the contours of the renderer.
§2 ALGORITHM
    The scene of bond_depth.model_scene at the resolution 1 (pixels of the field): spheres (x, y, z, r, colour) and rods
    (a, b, ρ, colour a, colour b, stops; stops ('dashes', n) — a dashed one). A rod starts where it leaves the sphere of
    its atom in space (the point at √(r² − d²) from the centre along it, d the offset of a rod of a multiple bond),
    so the part inside the atom is not drawn over it; each half of a rod is one piece in the colour of its atom, a
    dashed rod — its dashes. The pieces and the atoms are drawn back to front by the depth of their middles (the
    painter's algorithm): a near atom covers the bonds behind it, a bond in front of an atom is drawn over it. Exact
    for ball-and-stick and sticks; where two spheres cut each other (spacefill) the circle of the nearer covers the
    other — the cut is not a circle arc as in the renderer.
§4 SPECIFICATION draw(painter, spheres, rods) — on any QPainter (QSvgGenerator, QPdfWriter, an image); shades(colour)
    — the stops of a sphere; rod_stops(colour, p) — of a rod across.
§7 TESTS tests/gui/test_vector_pictures.py.
"""

from math import sqrt

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainterPath, QPen, QPolygonF, QRadialGradient

from modules.compass.view.raster import AMBIENT, CONTOUR, DASH, DIFFUSE, FLAT, HALF, LIGHT, SHININESS, SPECULAR

ACROSS = (-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0)  # the stops across a rod


def _intensity(normal):
    shade = AMBIENT + DIFFUSE * max(0.0, float(np.dot(normal, LIGHT))) - 1.0
    shade = np.sign(shade) * max(abs(shade) - FLAT, 0.0)
    return 1.0 + shade


def _colour(base, factor, highlight=0.0):
    return QColor(*(int(max(0, min(255, round(c * factor + highlight)))) for c in base))


def shades(colour):
    """(position 0..1 from the focus, QColor) of a sphere: the brightest at the focus (n = L), the colour itself
    further, the rim of the ambient light."""
    return [(0.0, _colour(colour, _intensity(LIGHT))), (0.45, _colour(colour, 1.0)), (0.8, _colour(colour, 0.75)),
            (1.0, _colour(colour, AMBIENT))]


def rod_stops(colour, p):
    """(position 0..1 across, QColor) of a rod whose perpendicular on the screen is p (a unit 2-vector)."""
    out = []
    for t in ACROSS:
        normal = np.array([t * p[0], t * p[1], sqrt(max(0.0, 1.0 - t * t))])
        specular = 255.0 * SPECULAR * max(0.0, float(np.dot(normal, HALF))) ** SHININESS
        out.append(((t + 1) / 2, _colour(colour, _intensity(normal), specular)))
    return out


def _sphere(painter, x, y, r, colour):
    # the focus where the normal is the light, n = L: (Lx, Ly) r from the centre
    gradient = QRadialGradient(QPointF(x, y), r, QPointF(x + float(LIGHT[0]) * r, y + float(LIGHT[1]) * r))
    for position, shade in shades(colour):
        gradient.setColorAt(position, shade)
    painter.setBrush(QBrush(gradient))
    painter.setPen(QPen(_colour(colour, CONTOUR * AMBIENT), max(0.4, r * 0.04)))
    painter.drawEllipse(QPointF(x, y), r, r)


def _piece(painter, a, b, rho, colour):
    """A piece of a rod from a to b (screen x, y) of half-width rho, shaded across."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = sqrt(dx * dx + dy * dy)
    if length < 1e-6:
        return
    p = (-dy / length, dx / length)
    gradient = QLinearGradient(QPointF(a[0] - p[0] * rho, a[1] - p[1] * rho), QPointF(a[0] + p[0] * rho, a[1] + p[1] * rho))
    for position, shade in rod_stops(colour, p):
        gradient.setColorAt(position, shade)
    polygon = QPolygonF([QPointF(a[0] - p[0] * rho, a[1] - p[1] * rho), QPointF(b[0] - p[0] * rho, b[1] - p[1] * rho),
                         QPointF(b[0] + p[0] * rho, b[1] + p[1] * rho), QPointF(a[0] + p[0] * rho, a[1] + p[1] * rho)])
    path = QPainterPath()
    path.addPolygon(polygon)
    path.closeSubpath()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(gradient))
    painter.drawPath(path)


def _leave(end, other, spheres):
    """The parameter (0..1 from end towards other) where a rod leaves the sphere of the atom at end, or 0."""
    a, b = np.asarray(end, float), np.asarray(other, float)
    length = float(np.linalg.norm(b - a))
    if length < 1e-9:
        return 0.0
    best = 0.0
    for x, y, z, r, _ in spheres:
        d = float(np.linalg.norm(a - (x, y, z)))  # 0 for its own atom, the offset for a rod of a multiple bond
        if d < r * 0.999:
            best = max(best, sqrt(r * r - d * d) / length)
    return min(best, 0.5)


def draw(painter, spheres, rods):
    items = []  # (depth, kind, data)
    for x, y, z, r, colour in spheres:
        items.append((z, 0, (x, y, r, colour)))
    for a, b, rho, ca, cb, stops in rods:
        a, b = np.asarray(a, float), np.asarray(b, float)
        t0, t1 = _leave(a, b, spheres), 1.0 - _leave(b, a, spheres)
        if t1 <= t0:
            continue
        point = lambda t: a + (b - a) * t  # noqa: E731
        if stops and stops[0] == 'dashes':
            count = int(stops[1])
            for n in range(count):
                u0, u1 = (n + (1 - DASH) / 2) / count, (n + (1 + DASH) / 2) / count
                u0, u1 = max(u0, t0), min(u1, t1)
                if u1 <= u0:
                    continue
                middle = (u0 + u1) / 2
                colour = ca if (n + 0.5) / count < 0.5 else cb
                items.append((float(point(middle)[2]), 1, (point(u0), point(u1), rho, colour)))
        else:
            for u0, u1, colour in ((t0, 0.5, ca), (0.5, t1, cb)):
                if u1 > u0:
                    items.append((float(point((u0 + u1) / 2)[2]), 1, (point(u0), point(u1), rho, colour)))
    painter.save()
    painter.setRenderHint(painter.RenderHint.Antialiasing)
    for _, kind, data in sorted(items, key=lambda item: (item[0], -item[1])):
        if kind == 0:
            _sphere(painter, *data)
        else:
            a, b, rho, colour = data
            _piece(painter, (a[0], a[1]), (b[0], b[1]), rho, colour)
    painter.restore()
