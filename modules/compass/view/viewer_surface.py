"""The surface on the model of Compass: its meshes in the pixels of the view, the triangles shaded, the veil of its
silhouette, the legend and the extrema of the ESP. Methods of ViewerDrawing (self is the view), kept here to make
viewer_drawing.py shorter.

Split off modules/compass/view/viewer_drawing.py (0.222.30).
"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from azimuth.i18n import tr


FINE_TRIANGLES = 400_000  # a surface drawn by VTK keeps up to this many triangles (QPainter: surfaces.TARGET)


SURFACE_MOVING = 2500  # the triangles of a surface drawn while the view moves (the rest when it stops)


def draw_surface_markers(self, p):
    """The extrema of the ESP of Multiwfn on its surface (surface['markers']: (xyz Å, colour, label,
    global)) — dots with the value in kcal/mol, while the surface belongs to the structure shown."""
    import numpy as np

    s = self.surface
    if not s or not s.get('markers') or not self.molecule or self.molecule.atoms != s['atoms']:
        return
    font = QFont(self.font())
    font.setPixelSize(11)
    p.save()
    p.setFont(font)
    edge = QColor('#10151c' if self.dark else '#ffffff')
    ink = QColor('#e6ebf2' if self.dark else '#1f2a36')
    for position, colour, label, top in s['markers']:
        x, y, _ = self.project_vertices(np.asarray(position, float)[None])[0]
        r = 5.5 if top else 3.8
        p.setPen(QPen(edge, 1.2))
        p.setBrush(QColor(colour))
        p.drawEllipse(QPointF(float(x), float(y)), r, r)
        if top or len(s['markers']) <= 8:
            p.setPen(ink)
            p.drawText(QPointF(float(x) + r + 3, float(y) + 4), label)
    p.restore()


# -- the surface for VTK -------------------------------------------------------------------------------
def surface_meshes(self, fine=True):
    """(meshes, opacity) of the surface while it belongs to the structure shown, else ([], None). fine: the
    meshes without decimation (built once on demand by surface_actions, 'build'), for drawing on the graphics
    card; the decimated ones (surfaces.TARGET) stay for QPainter."""
    s = self.surface
    if not s or not self.molecule or self.molecule.atoms != s['atoms']:
        return [], None
    meshes = s['meshes']
    if fine and s.get('build') is not None:
        if s.get('fine') is None:
            try:
                s['fine'] = s['build'](FINE_TRIANGLES) or meshes
            except Exception:  # noqa: BLE001 — the decimated surface is good enough
                s['fine'] = meshes
        meshes = s['fine']
    return meshes, s.get('opacity', 0.55)


def project_vertices(self, vertices, ratio=1.0):
    """(n, 3) points of the structure (Å) in output pixels as model_scene puts the atoms: x right, y down,
    z towards the viewer (z · scale · depth factor), all times ratio."""
    import numpy as np

    center, scale = self.camera()
    v = (np.asarray(vertices, float) - np.asarray(center, float)) @ self.view_matrix()
    if self.perspective:
        distance = max(8.0, min(self.width(), self.height()) / (scale / self.zoom) * 1.5)
        factor = distance / np.maximum(distance * 0.15, distance - v[:, 2])
    else:
        factor = np.ones(len(v))
    x = self.width() / 2 + self.pan.x() + v[:, 0] * scale * factor
    y = self.height() / 2 + self.pan.y() - v[:, 1] * scale * factor
    return np.column_stack((x, y, v[:, 2] * scale * factor)) * ratio


def coarse_mesh(mesh, target):
    """The surface with about target triangles, for the frames of a movement: its vertices gathered in cubes of a side
    chosen for that number (vertex clustering — each cube one vertex, the mean of its own; a triangle whose corners
    fell into fewer than three cubes goes). The coarse surface stays whole: it has no holes where the fine one had
    none. Before 0.309.3 a moving view drew every n-th fine triangle grown about its centre to cover the gaps — they
    lay over each other (darker, the colour twice) and left holes (lighter): spots on the orbital while the molecule
    turned (the owner, 2026-12-04: «при движении молекулы с орбиталью появляются какие-то артефакты на орбитали»)."""
    from types import SimpleNamespace

    import numpy as np

    vertices = np.asarray(mesh.vertices, float)
    triangles = np.asarray(mesh.triangles)
    if len(triangles) <= target or target <= 0:
        return mesh
    a, b, c = vertices[triangles[:, 0]], vertices[triangles[:, 1]], vertices[triangles[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum()
    side = float(np.sqrt(2.0 * area / target)) if area > 0 else 0.0
    if side <= 0:
        return mesh
    cubes = np.floor(vertices / side).astype(np.int64)
    _, label = np.unique(cubes, axis=0, return_inverse=True)
    label = label.reshape(-1)
    count = np.bincount(label).astype(float)
    merged = np.column_stack([np.bincount(label, weights=vertices[:, k]) for k in range(3)]) / count[:, None]
    corners = label[triangles]
    whole = (corners[:, 0] != corners[:, 1]) & (corners[:, 1] != corners[:, 2]) & (corners[:, 0] != corners[:, 2])
    corners = corners[whole]
    if not len(corners):
        return mesh
    _, first = np.unique(np.sort(corners, axis=1), axis=0, return_index=True)
    corners = corners[np.sort(first)]
    colours = getattr(mesh, 'colors', None)
    if colours is not None:
        colours = np.asarray(colours, float)
        colours = np.column_stack([np.bincount(label, weights=colours[:, k]) for k in range(colours.shape[1])]) \
            / count[:, None]
    return SimpleNamespace(vertices=merged, triangles=corners, colors=colours, color=getattr(mesh, 'color', None))


def moving_meshes(surface):
    """The coarse meshes of a surface (coarse_mesh), SURFACE_MOVING triangles shared by the meshes as their fine
    ones; made at the first frame of a movement and kept with the surface."""
    meshes = surface['meshes']
    kept = surface.get('_moving')
    if kept is not None and kept[0] is meshes:
        return kept[1]
    total = max(1, sum(len(m.triangles) for m in meshes))
    coarse = [coarse_mesh(m, max(1, round(SURFACE_MOVING * len(m.triangles) / total))) for m in meshes]
    surface['_moving'] = (meshes, coarse)
    return coarse


def surface_triangles(self):
    """[(screen polygon (3, 2), depth, shade, (r, g, b))] of the surface for this frame, or None.
    The surface belongs to one structure: drawn only while the atoms are those it was built for."""
    import numpy as np

    s = self.surface
    if not s or not self.molecule or self.molecule.atoms != s['atoms']:
        return None
    center, scale = self.camera()
    T = self.view_matrix()
    out = []
    meshes = s['meshes']
    if self.interactive() and sum(len(m.triangles) for m in meshes) > SURFACE_MOVING:
        meshes = moving_meshes(s)
    for mesh in meshes:
        v = (mesh.vertices - np.asarray(center, float)) @ T
        if self.perspective:
            factor = np.array([self.depth_factor(z) for z in v[:, 2]])
        else:
            factor = np.ones(len(v))
        sx = self.width() / 2 + self.pan.x() + v[:, 0] * scale * factor
        sy = self.height() / 2 + self.pan.y() - v[:, 1] * scale * factor
        tri = mesh.triangles
        a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
        n = np.cross(b - a, c - a)
        length = np.linalg.norm(n, axis=1)
        nz = np.abs(n[:, 2]) / np.maximum(length, 1e-12)
        shade = 0.45 + 0.55 * nz
        depth = (a[:, 2] + b[:, 2] + c[:, 2]) / 3
        if mesh.colors is not None:
            rgb = (mesh.colors[tri[:, 0]] + mesh.colors[tri[:, 1]] + mesh.colors[tri[:, 2]]) / 3
        else:
            base = QColor(mesh.color)
            rgb = np.tile((base.redF(), base.greenF(), base.blueF()), (len(tri), 1))
        xs = np.stack((sx[tri], sy[tri]), axis=2)  # (m, 3, 2)
        out.append((xs, depth, shade, rgb))
    if not out:
        return None
    polygons = np.concatenate([o[0] for o in out])
    depth = np.concatenate([o[1] for o in out])
    shade = np.concatenate([o[2] for o in out])
    rgb = np.concatenate([o[3] for o in out])
    order = np.argsort(depth)  # far (small z) first
    return polygons[order], depth[order], shade[order], rgb[order]


def draw_surface_veil(self, p, shown):
    """The silhouette of the surface in the colour of the field over the dot grid, once (a layer of its own:
    the triangles lying over each other do not darken it more), SURFACE_VEIL of it — the dots stay faintly seen."""
    from PySide6.QtGui import QImage, QPolygonF

    polygons = shown[0]
    if not len(polygons):
        return
    ratio = self.devicePixelRatioF()
    layer = QImage(max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio)),
                   QImage.Format.Format_ARGB32_Premultiplied)
    layer.setDevicePixelRatio(ratio)
    layer.fill(Qt.GlobalColor.transparent)
    q = QPainter(layer)
    q.setPen(Qt.PenStyle.NoPen)
    q.setBrush(self.field_color())
    for poly in polygons:
        q.drawPolygon(QPolygonF([QPointF(poly[0][0], poly[0][1]), QPointF(poly[1][0], poly[1][1]),
                                 QPointF(poly[2][0], poly[2][1])]))
    q.end()
    p.save()
    p.setOpacity(self.SURFACE_VEIL)
    p.drawImage(QPointF(0, 0), layer)
    p.restore()


def erase_under_surface(self, q):
    """SURFACE_VEIL of what the overlay image has under the silhouette of the surface is taken away."""
    from PySide6.QtGui import QImage, QPolygonF

    if self.interactive():  # while the view moves: the quick mask — the dots no longer shine through the surface
        return _erase_quickly(self, q)
    shown = self.surface_triangles()
    if not shown or not len(shown[0]):
        return
    device = q.device()
    ratio = device.devicePixelRatioF() if hasattr(device, 'devicePixelRatioF') else 1.0
    layer = QImage(max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio)),
                   QImage.Format.Format_ARGB32_Premultiplied)
    layer.setDevicePixelRatio(ratio)
    layer.fill(Qt.GlobalColor.transparent)
    m = QPainter(layer)
    m.setPen(Qt.PenStyle.NoPen)
    m.setBrush(QColor('black'))
    for poly in shown[0]:
        m.drawPolygon(QPolygonF([QPointF(poly[0][0], poly[0][1]), QPointF(poly[1][0], poly[1][1]),
                                 QPointF(poly[2][0], poly[2][1])]))
    m.end()
    q.save()
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
    q.setOpacity(self.SURFACE_VEIL)
    q.drawImage(QPointF(0, 0), layer)
    q.restore()


# the cell of the quick mask, device pixels, at least; larger when the triangles of the surface are larger on screen
QUICK_CELL = 4


def quick_mask(points, width, height, cell):
    """(rows, columns) bool of the cells of cell px a surface covers, from its vertices (n, 2) in device pixels: each
    vertex marks its cell, the marks are widened by one cell (the vertices of a mesh lie closer than a cell apart).
    numpy only — the triangles one by one in QPainter cost too much for a frame of a moving view."""
    import numpy as np

    rows, columns = max(1, -(-int(height) // cell)), max(1, -(-int(width) // cell))
    mask = np.zeros((rows, columns), bool)
    if not len(points):
        return mask
    ix, iy = (points[:, 0] // cell).astype(int), (points[:, 1] // cell).astype(int)
    inside = (ix >= 0) & (ix < columns) & (iy >= 0) & (iy < rows)
    mask[iy[inside], ix[inside]] = True
    grown = mask.copy()
    grown[1:, :] |= mask[:-1, :]
    grown[:-1, :] |= mask[1:, :]
    grown[:, 1:] |= mask[:, :-1]
    grown[:, :-1] |= mask[:, 1:]
    return grown


def _erase_quickly(self, q):
    """erase_under_surface of a moving view: the cells of quick_mask (the cell about as large as the long edges of
    the first triangles on screen), not the triangles themselves."""
    import numpy as np
    from PySide6.QtGui import QImage

    s = self.surface
    if not s or not self.molecule or self.molecule.atoms != s['atoms'] or not s.get('meshes'):
        return
    device = q.device()
    ratio = device.devicePixelRatioF() if hasattr(device, 'devicePixelRatioF') else 1.0
    points, cell = [], QUICK_CELL
    for mesh in s['meshes']:
        xy = self.project_vertices(mesh.vertices, ratio)[:, :2]
        points.append(xy)
        tri = mesh.triangles[:200]
        if len(tri):
            edge = np.percentile(np.linalg.norm(xy[tri[:, 0]] - xy[tri[:, 1]], axis=1), 90)
            cell = max(cell, int(np.ceil(edge)))
    width, height = round(self.width() * ratio), round(self.height() * ratio)
    mask = quick_mask(np.concatenate(points), width, height, cell)
    alpha = np.ascontiguousarray(np.where(mask, 255, 0).astype(np.uint8))
    layer = QImage(alpha.data, alpha.shape[1], alpha.shape[0], alpha.shape[1], QImage.Format.Format_Alpha8)
    q.save()
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
    q.setOpacity(self.SURFACE_VEIL)
    q.drawImage(QRectF(0, 0, alpha.shape[1] * cell / ratio, alpha.shape[0] * cell / ratio), layer)
    q.restore()


def draw_surface(self, p, shown, front):
    from PySide6.QtGui import QPolygonF

    polygons, depth, shade, rgb = shown
    alpha = int(255 * self.surface.get('opacity', 0.55))
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    # while the view moves the triangles are those of the coarse surface (moving_meshes): whole, not a share of the
    # fine ones grown over each other
    for k in range(len(depth)):
        if (depth[k] >= 0) != front:
            continue
        r, g, b = (min(1.0, c * shade[k]) for c in rgb[k])
        p.setBrush(QColor.fromRgbF(r, g, b, alpha / 255))
        poly = polygons[k]
        p.drawPolygon(QPolygonF([QPointF(poly[0][0], poly[0][1]), QPointF(poly[1][0], poly[1][1]), QPointF(poly[2][0], poly[2][1])]))
    p.restore()
    if front:
        self.draw_surface_legend(p)


def draw_surface_legend(self, p):
    s = self.surface
    text = s.get('legend', '')
    limit = s.get('limit')
    font = QFont(self.font())
    font.setPixelSize(11)
    p.setFont(font)
    ink = QColor('#b2c3cf' if self.dark else '#55667a')
    x = self.width() - 210
    y = self.height() - 54
    if limit is not None:  # the ESP scale: red − … white … blue +
        from PySide6.QtGui import QLinearGradient

        gradient = QLinearGradient(x, 0, x + 180, 0)
        gradient.setColorAt(0.0, QColor('#d7302f'))
        gradient.setColorAt(0.5, QColor('#ffffff'))
        gradient.setColorAt(1.0, QColor('#2c64c8'))
        p.setPen(QPen(ink, 1))
        p.setBrush(gradient)
        p.drawRect(QRectF(x, y, 180, 10))
        kcal = limit * 627.5094740631
        p.drawText(QRectF(x - 20, y + 12, 80, 16), Qt.AlignmentFlag.AlignLeft, f'−{kcal:.0f}')
        p.drawText(QRectF(x + 120, y + 12, 80, 16), Qt.AlignmentFlag.AlignRight, f'+{kcal:.0f}')
        p.drawText(QRectF(x, y + 12, 180, 16), Qt.AlignmentFlag.AlignHCenter, tr('ккал/моль'))
    if s.get('scale') == 'range' and s.get('range'):  # ALIE, LEA… — low blue, high red
        from PySide6.QtGui import QLinearGradient

        low, high, unit = s['range']
        gradient = QLinearGradient(x, 0, x + 180, 0)
        gradient.setColorAt(0.0, QColor('#2c64c8'))
        gradient.setColorAt(0.5, QColor('#ffffff'))
        gradient.setColorAt(1.0, QColor('#d7302f'))
        p.setPen(QPen(ink, 1))
        p.setBrush(gradient)
        p.drawRect(QRectF(x, y, 180, 10))
        p.drawText(QRectF(x - 20, y + 12, 80, 16), Qt.AlignmentFlag.AlignLeft, f'{low:.2f}')
        p.drawText(QRectF(x + 120, y + 12, 80, 16), Qt.AlignmentFlag.AlignRight, f'{high:.2f}')
        p.drawText(QRectF(x, y + 12, 180, 16), Qt.AlignmentFlag.AlignHCenter, unit)
    if s.get('scale') == 'nci':  # sign(λ₂)ρ, blue — green — red (surfaces.NCI_LOW … NCI_HIGH)
        from PySide6.QtGui import QLinearGradient

        from modules.compass.view import surfaces

        gradient = QLinearGradient(x, 0, x + 180, 0)
        for t, rgb in ((0.0, surfaces.NCI_BLUE), (0.5, surfaces.NCI_GREEN), (1.0, surfaces.NCI_RED)):
            gradient.setColorAt(t, QColor.fromRgbF(*rgb))
        p.setPen(QPen(ink, 1))
        p.setBrush(gradient)
        p.drawRect(QRectF(x, y, 180, 10))
        p.drawText(QRectF(x - 20, y + 12, 80, 16), Qt.AlignmentFlag.AlignLeft, f'{surfaces.NCI_LOW:g}'.replace('-', '−'))
        p.drawText(QRectF(x + 120, y + 12, 80, 16), Qt.AlignmentFlag.AlignRight, f'+{surfaces.NCI_HIGH:g}')
        p.drawText(QRectF(x, y + 12, 180, 16), Qt.AlignmentFlag.AlignHCenter, tr('sign(λ₂)ρ, а. е.'))
        p.drawText(QRectF(x - 40, y - 18, 260, 16), Qt.AlignmentFlag.AlignHCenter,
                   tr('Н-связь · ван-дер-Ваальс · отталкивание'))
    if s.get('scale') == 'gradient' and s.get('gradient'):  # the surface of a protein: (left, right, texts, unit)
        from PySide6.QtGui import QLinearGradient

        left, right, low, high, unit = s['gradient']
        gradient = QLinearGradient(x, 0, x + 180, 0)
        gradient.setColorAt(0.0, QColor.fromRgbF(*left))
        gradient.setColorAt(0.5, QColor('#ffffff'))
        gradient.setColorAt(1.0, QColor.fromRgbF(*right))
        p.setPen(QPen(ink, 1))
        p.setBrush(gradient)
        p.drawRect(QRectF(x, y, 180, 10))
        p.drawText(QRectF(x - 20, y + 12, 80, 16), Qt.AlignmentFlag.AlignLeft, low)
        p.drawText(QRectF(x + 120, y + 12, 80, 16), Qt.AlignmentFlag.AlignRight, high)
        p.drawText(QRectF(x, y + 12, 180, 16), Qt.AlignmentFlag.AlignHCenter, unit)
    if text:
        p.setPen(ink)
        p.drawText(QRectF(10, 8, self.width() - 20, 18), Qt.AlignmentFlag.AlignRight, text)
