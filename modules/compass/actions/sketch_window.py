"""«Построить → Двумерный редактор формул…» of Compass (0.341.0): a skeletal formula drawn on the plane,
raised into a 3D structure of a tab and saved as a picture.

§1 PURPOSE
    The owner (2026-12-05, «делай все»: ROADMAP, «Двумерные редакторы», 1). A flat drawing is how a chemist writes a
    molecule: bonds of one length, no H on carbon, charges where they are. Here it is drawn with the mouse, the
    structure of the tab can be flattened into it (chemistry/layout2d.py), and the drawing goes back as a 3D structure
    («Сделать 3D (RDKit)…» or the tidying of the program raises it) or as a picture for a paper (SVG, PDF, PNG).
§2 ALGORITHM
    Sketch — the atoms (symbol, x, y in Å of the drawing, charge) and the bonds (order 1, 1.5, 2, 3, and the wedge
    and the dash of a stereocentre: 'up', 'down'). The canvas draws them as a formula: a line per bond (two for a
    double, a ring bond's second line inside the ring), the label of every atom that is not a carbon of the skeleton
    and of a carbon with a charge, the hydrogens of a label counted by the usual valence (CH₃, NH, OH), a charge as
    ⁺ or ⁻. A click on nothing puts the atom of the element chosen at 1.45 Å from nothing (or the ring of the
    template); a drag from an atom draws a bond to where it ends (to the atom there, or a new one at the angle of the
    grid of 30°); a click on an atom sets the element of the tool, on a bond — the order of the tool (clicking the
    same order again cycles 1 → 2 → 3 → 1); the eraser takes an atom with its bonds, or a bond. «Отменить» keeps the
    last UNDO drawings. The structure of the drawing is made with the bonds as drawn: «В новую вкладку» opens it in a new
    tab, flat (z = 0) with the hydrogens completed, and the tidying of Compass or RDKit raises it.
§4 SPECIFICATION
    Sketch(atoms [(symbol, x, y, charge)], bonds [(i, j, order, wedge)]); Canvas(sketch) — tool ('bond', 'erase',
    element symbol, 'ring6' …), order, .changed; SketchWindow(parent, molecule=None, to_tab=None): .canvas, .sketch,
    from_tab(molecule), take_tab() («Из вкладки»), molecule_of() -> Molecule, to_compass() («В новую вкладку»),
    save_picture(path=None), save_cdxml(path=None), open_cdxml(path=None), undo(). ELEMENTS, TEMPLATES.
    0.345.0: molecule_of lifts the wide end of a wedge LIFT Å over the plane (a dash — under it); sketch_of(molecule,
    wedges=True) puts a wedge at every stereocentre of a 3D structure so that R/S come back the same; cdxml_of(sketch)
    -> str, sketch_of_cdxml(text) -> Sketch.
§7 TESTS tests/gui/test_sketch_window.py (a drawing made by its own methods: benzene from the template, an atom put,
    a bond drawn, the structure back; the structure of a tab flattened).
"""

from dataclasses import dataclass, field
from math import atan2, cos, pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QVBoxLayout, QWidget

from azimuth.i18n import tr
from azimuth.ui import button, help_button, label

HELP = ('Скелетная формула, как в двумерных редакторах. Клик по пустому месту — атом выбранного элемента (по '
        'умолчанию углерод), протянуть от атома — связь (её углы кратны 30°), клик по связи — её кратность (одна и та '
        'же кратность подряд перебирает одинарную → двойную → тройную → ароматическую), шаблон — кольцо на месте '
        'клика, у атома или на связи. Водороды у углерода не рисуются, у остальных атомов считаются по валентности и '
        'заряду. «Клин» и «штрих» помечают стереоцентр. Колесо мыши — масштаб, «Отменить» — последние шаги. «Из '
        'вкладки» берёт в редактор структуру вкладки, открытой сейчас; «В новую вкладку» делает из рисунка плоскую '
        'структуру в новой вкладке: её поднимает в 3D «Построить → Сделать 3D (RDKit)…» или оптимизация. «Сохранить '
        'рисунок…» даёт SVG, PDF или PNG на белом — для статьи или методички. «Сохранить CDXML…» и «Открыть '
        'CDXML…» обмениваются рисунком с ChemDraw, клинья сохраняются. Клин и штрих доходят до 3D: заместитель на '
        'клине встаёт над плоскостью, на штрихе — под неё, так что R/S, оптимизация и «Сделать 3D» получают '
        'нарисованную конфигурацию; «Из вкладки» сам ставит клинья у стереоцентров 3D-структуры. Мостиковые '
        'системы (адамантан, норборнан) рисуются с длинным мостиком: шаблонов, как в ChemDraw, здесь нет.')
LENGTH = 1.45  # Å, the bond of the drawing
SCALE = 42.0  # pixels per Å at the start
GRID = pi / 6  # the angles a new bond snaps to
NEAR = 0.5  # Å: nearer than this a click belongs to that atom
UNDO = 32
ELEMENTS = ('C', 'N', 'O', 'S', 'P', 'F', 'Cl', 'Br', 'I', 'Si', 'B', 'H')
TEMPLATES = {'ring3': 3, 'ring4': 4, 'ring5': 5, 'ring6': 6, 'benzene': 6, 'ring7': 7}
TOOL_NAMES = {'bond': 'Связь', 'erase': 'Стереть', 'chain': 'Цепь', 'charge+': 'Заряд +', 'charge-': 'Заряд −',
              'wedge': 'Клин (к нам)', 'hash': 'Штрих (от нас)'}
CDXML_BOND = 14.4  # pt, the bond of ChemDraw
LIFT = 0.8  # Å: the atom at the wide end of a wedge above the plane (below for a dash)
FLAT_Z = 0.05  # Å: a structure flatter than this has no wedges to draw
ALL_WEDGES = 8  # up to this many centres every choice of wedges is tried when one at a time does not do
STEREO_ATOMS = 400  # wedges are looked for in structures up to this size
VALENCE = {'C': 4, 'N': 3, 'O': 2, 'S': 2, 'P': 3, 'F': 1, 'Cl': 1, 'Br': 1, 'I': 1, 'B': 3, 'Si': 4, 'H': 1}


@dataclass
class Sketch:
    atoms: list = field(default_factory=list)  # [(symbol, x, y, charge)]
    bonds: list = field(default_factory=list)  # [(i, j, order, wedge '' | 'up' | 'down')]

    def copy(self):
        return Sketch(list(self.atoms), list(self.bonds))

    def add_atom(self, symbol, x, y, charge=0):
        self.atoms.append((symbol, float(x), float(y), int(charge)))
        return len(self.atoms) - 1

    def add_bond(self, i, j, order=1, wedge=''):
        if i == j:
            return None
        for k, (a, b, *_rest) in enumerate(self.bonds):
            if {a, b} == {i, j}:
                self.bonds[k] = (a, b, order, wedge)
                return k
        self.bonds.append((i, j, order, wedge))
        return len(self.bonds) - 1

    def remove_atom(self, k):
        self.atoms.pop(k)
        self.bonds = [(i - (i > k), j - (j > k), o, w) for i, j, o, w in self.bonds if k not in (i, j)]

    def near(self, x, y, reach=NEAR):
        found, best = None, reach
        for k, (_s, ax, ay, _c) in enumerate(self.atoms):
            d = ((ax - x) ** 2 + (ay - y) ** 2) ** 0.5
            if d < best:
                found, best = k, d
        return found

    def near_bond(self, x, y, reach=0.3):
        found, best = None, reach
        for k, (i, j, *_r) in enumerate(self.bonds):
            ax, ay = self.atoms[i][1], self.atoms[i][2]
            bx, by = self.atoms[j][1], self.atoms[j][2]
            dx, dy = bx - ax, by - ay
            length = dx * dx + dy * dy
            if length < 1e-9:
                continue
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / length))
            d = ((ax + t * dx - x) ** 2 + (ay + t * dy - y) ** 2) ** 0.5
            if d < best:
                found, best = k, d
        return found

    def neighbours(self, k):
        return [j if i == k else i for i, j, *_r in self.bonds if k in (i, j)]

    def hydrogens(self, k):
        """How many H the label of the atom k shows (by the usual valence and the charge)."""
        symbol, _x, _y, charge = self.atoms[k]
        used = sum(o if o != 1.5 else 1.5 for i, j, o, _w in self.bonds if k in (i, j))
        normal = VALENCE.get(symbol)
        if normal is None:
            return 0
        if symbol in ('N', 'O', 'S', 'P') and charge > 0:
            normal += charge
        elif charge:
            normal -= abs(charge)
        return max(0, int(round(normal - used)))


def sketch_of(molecule, length=LENGTH, wedges=True):
    """The drawing of a structure (layout2d): its flat places, its bonds, the H of carbons left out; wedges — every
    stereocentre of a 3D structure gets a wedge or a dash on one of its bonds, chosen so that the drawing raised again
    (molecule_of) has the same R/S (0.345.0)."""
    from modules.compass.chemistry import layout2d

    places, drawn = layout2d.layout(molecule, length)
    index = {k: n for n, k in enumerate(drawn)}
    sketch = Sketch()
    for k in drawn:
        a = molecule.atoms[k]
        sketch.add_atom(a.symbol, *places[k])
    graph = layout2d.Graph(molecule)
    for (i, j), o in sorted(graph.order.items()):
        if i in index and j in index:
            sketch.add_bond(index[i], index[j], o)
    if wedges:
        _wedges_of(molecule, sketch, index)
    return sketch


def _wedges_of(molecule, sketch, index, limit=STEREO_ATOMS):
    """A wedge from every stereocentre of a structure that is not flat: 'up' on a bond to a neighbour that is not a
    stereocentre itself (one with fewer bonds first), flipped to 'down' where molecule_of gives the other R/S."""
    from modules.compass.chemistry import stereo

    if len(molecule.atoms) > limit or max((abs(a.z) for a in molecule.atoms), default=0.0) < FLAT_Z:
        return
    try:
        real = stereo.assign(molecule).centres
    except Exception:  # noqa: BLE001 — no wedges then, the drawing itself stays
        return
    centres = {index[i]: c for i, c in real.items() if i in index}
    used = set()
    chosen = {}
    for n in sorted(centres):
        near = [j for j in sketch.neighbours(n) if j not in used and j not in centres]
        near = near or [j for j in sketch.neighbours(n) if j not in used]
        if not near:
            continue
        j = min(near, key=lambda m: (len(sketch.neighbours(m)), m))
        used.add(j)
        chosen[n] = j
        sketch.add_bond(n, j, 1, 'up')

    def wrong():
        try:
            got = stereo.assign(molecule_of(sketch)[0]).centres
        except Exception:  # noqa: BLE001
            return []
        return [n for n in chosen if got.get(n) != centres[n]]

    def flip(n):
        k = next(b for b, (a, c, *_r) in enumerate(sketch.bonds) if {a, c} == {n, chosen[n]})
        _a, _c, o, w = sketch.bonds[k]
        sketch.bonds[k] = (n, chosen[n], o, 'down' if w == 'up' else 'up')

    left = wrong()
    for _step in range(2 * len(chosen) + 2):  # one wedge at a time: r/s of a pseudo-asymmetric pair turn together
        if not left:
            return
        for n in left:
            flip(n)
            now = wrong()
            if len(now) < len(left):
                left = now
                break
            flip(n)
        else:
            break
    if left and len(chosen) <= ALL_WEDGES:  # a ring of pseudo-asymmetric centres (inositols): every choice
        from itertools import product

        order = sorted(chosen)
        for signs in product((False, True), repeat=len(order)):
            for n, turn in zip(order, signs):
                k = next(b for b, (a, c, *_r) in enumerate(sketch.bonds) if {a, c} == {n, chosen[n]})
                sketch.bonds[k] = (n, chosen[n], 1, 'down' if turn else 'up')
            if not wrong():
                return
        for n in order:  # none fits: the wedges as first chosen
            k = next(b for b, (a, c, *_r) in enumerate(sketch.bonds) if {a, c} == {n, chosen[n]})
            sketch.bonds[k] = (n, chosen[n], 1, 'up')


def molecule_of(sketch, title='Рисунок'):
    """The structure of the drawing, its hydrogens completed by the labels: flat (z = 0) but for the wedges — the atom
    at the wide end of a wedge stands LIFT Å above the plane, of a dash — below it, with its own hydrogens, and the
    hydrogens a wedged centre gets go the other way (0.345.0), so that R/S, the tidying and «Сделать 3D (RDKit)…»
    keep the configuration drawn (the y of the drawing goes up, the z — to the viewer)."""
    from azimuth.core import Atom, Molecule

    lift = [0.0] * len(sketch.atoms)
    pushed = [0.0] * len(sketch.atoms)  # the sum of the wedges of a centre
    for i, j, _o, w in sketch.bonds:
        if w in ('up', 'down'):
            sign = 1.0 if w == 'up' else -1.0
            lift[j] += sign * LIFT
            pushed[i] += sign
    atoms, bonds = [], []
    for k, (symbol, x, y, _charge) in enumerate(sketch.atoms):
        atoms.append(Atom(symbol, x, y, lift[k]))
    for i, j, o, _w in sketch.bonds:
        bonds.append((i, j, o))
    for k in range(len(sketch.atoms)):
        count = sketch.hydrogens(k)
        if not count:
            continue
        taken = [atan2(sketch.atoms[j][2] - sketch.atoms[k][2], sketch.atoms[j][1] - sketch.atoms[k][1])
                 for j in sketch.neighbours(k)]
        z = lift[k] - (LIFT if pushed[k] > 0 else -LIFT if pushed[k] < 0 else 0.0)
        for n in range(count):
            angle = (_free(taken) if taken else pi / 2) + (n * 2 * pi / 3 if count > 1 else 0.0)
            atoms.append(Atom('H', sketch.atoms[k][1] + 1.0 * cos(angle), sketch.atoms[k][2] + 1.0 * sin(angle), z))
            bonds.append((k, len(atoms) - 1, 1))
            taken.append(angle)
    formal = tuple(c for _s, _x, _y, c in sketch.atoms) + tuple(0 for _ in range(len(atoms) - len(sketch.atoms)))
    out = Molecule(title, tuple(atoms), tuple(bonds))
    return out, formal


def cdxml_of(sketch):
    """The drawing as ChemDraw XML (0.345.0): a page with one fragment, the bond CDXML_BOND pt long, y downwards;
    a node per atom (Element when not carbon, Charge, and the label with its hydrogens where the formula shows one),
    a bond per bond (Order 2, 3, 1.5; Display WedgeBegin for a wedge, WedgedHashBegin for a dash — narrow at B).
    ChemDraw, MarvinSketch and RDKit read it; «Открыть CDXML…» too."""
    from xml.sax.saxutils import escape

    from azimuth.core import SYMBOLS

    k = CDXML_BOND / LENGTH
    xs = [a[1] for a in sketch.atoms] or [0.0]
    ys = [a[2] for a in sketch.atoms] or [0.0]
    left, top = min(xs), max(ys)
    lines = ['<?xml version="1.0" encoding="UTF-8" ?>',
             '<!DOCTYPE CDXML SYSTEM "http://www.cambridgesoft.com/xml/cdxml.dtd" >',
             f'<CDXML CreationProgram="Azimuth" BondLength="{CDXML_BOND}" LabelFont="3" LabelSize="10" '
             'LabelFace="96" CaptionFont="3" CaptionSize="10">',
             '<fonttable><font id="3" charset="iso-8859-1" name="Arial"/></fonttable>',
             '<page id="1">', '<fragment id="2">']
    for n, (symbol, x, y, charge) in enumerate(sketch.atoms):
        px, py = 40.0 + (x - left) * k, 40.0 + (top - y) * k
        attrs = f'id="{100 + n}" p="{px:.2f} {py:.2f}"'
        number = SYMBOLS.index(symbol) + 1 if symbol in SYMBOLS else 6
        if number != 6:
            attrs += f' Element="{number}"'
        if charge:
            attrs += f' Charge="{int(charge)}"'
        if not label_of(sketch, n):
            lines.append(f'<n {attrs}/>')
            continue
        count = sketch.hydrogens(n)
        words = symbol + ('H' if count == 1 else f'H{count}' if count > 1 else '')
        lines.append(f'<n {attrs} NumHydrogens="{count}"><t p="{px - 3.5:.2f} {py + 3.5:.2f}" '
                     f'LabelJustification="Left"><s font="3" size="10" face="96">{escape(words)}</s></t></n>')
    for m, (i, j, order, wedge) in enumerate(sketch.bonds):
        attrs = f'id="{100 + len(sketch.atoms) + m}" B="{100 + i}" E="{100 + j}"'
        if order != 1:
            attrs += f' Order="{1.5 if order == 1.5 else int(order)}"'
        if wedge in ('up', 'down'):
            attrs += f' Display="{"WedgeBegin" if wedge == "up" else "WedgedHashBegin"}"'
        lines.append(f'<b {attrs}/>')
    lines += ['</fragment>', '</page>', '</CDXML>']
    return '\n'.join(lines) + '\n'


def sketch_of_cdxml(text):
    """A CDXML file (ChemDraw, Marvin …) as the drawing, its wedges kept; ValueError as formats.read_cdxml."""
    from modules.compass.chemistry import formats

    atoms, bonds = formats.cdxml_drawing(text)
    return Sketch([(s, x, y, int(q)) for s, x, y, q in atoms], list(bonds))


def _free(taken):
    angles = sorted(a % (2 * pi) for a in taken)
    if len(angles) == 1:
        return angles[0] + pi
    gaps = [(angles[(k + 1) % len(angles)] - angles[k]) % (2 * pi) for k in range(len(angles))]
    k = max(range(len(gaps)), key=lambda i: gaps[i])
    return angles[k] + gaps[k] / 2


def label_of(sketch, k):
    """The label of the atom k of the drawing — '' for a carbon of the skeleton (CH₃ … are not written)."""
    symbol, _x, _y, charge = sketch.atoms[k]
    if symbol == 'C' and not charge and sketch.neighbours(k):
        return ''
    count = sketch.hydrogens(k)
    text = symbol + ('H' if count == 1 else f'H{count}' if count > 1 else '')
    if charge:
        text += ('⁺' if charge > 0 else '⁻') if abs(charge) == 1 else f'{abs(charge)}' + ('⁺' if charge > 0 else '⁻')
    return text


def ring_sides(sketch):
    """{bond: +1 | −1} — the side the second line of a double bond of a ring goes to (towards the centre of
    the ring)."""
    near = {}
    for i, j, *_rest in sketch.bonds:
        near.setdefault(i, []).append(j)
        near.setdefault(j, []).append(i)
    out = {}
    for n, (i, j, order, _w) in enumerate(sketch.bonds):
        if order < 1.5:
            continue
        ring = _ring_through(i, j, near)
        if not ring:
            continue
        cx = sum(sketch.atoms[k][1] for k in ring) / len(ring)
        cy = sum(sketch.atoms[k][2] for k in ring) / len(ring)
        ax, ay = sketch.atoms[i][1], sketch.atoms[i][2]
        bx, by = sketch.atoms[j][1], sketch.atoms[j][2]
        out[n] = 1 if (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) > 0 else -1
    return out


def _ring_through(i, j, near, limit=8):
    parent = {j: None}
    level = [j]
    while level:
        following = []
        for x in level:
            for y in near.get(x, ()):
                if (x, y) in ((i, j), (j, i)):
                    continue
                if y == i:
                    way, at = [i], x
                    while at is not None:
                        way.append(at)
                        at = parent[at]
                    return way if len(way) <= limit else None
                if y not in parent:
                    parent[y] = x
                    following.append(y)
        level = following
    return None


def draw_formula(p, sketch, to_screen, scale, ink, ground, base_font):
    """The skeletal formula of the drawing with the painter p: to_screen(x, y) -> QPointF, scale — pixels per Å."""
    font = QFont(base_font)
    font.setPixelSize(max(11, int(scale * 0.34)))
    p.setFont(font)
    labels = {k: label_of(sketch, k) for k in range(len(sketch.atoms))}
    rings = ring_sides(sketch)
    for n, (i, j, order, wedge) in enumerate(sketch.bonds):
        a, b = to_screen(*sketch.atoms[i][1:3]), to_screen(*sketch.atoms[j][1:3])
        a, b = _shortened(a, b, bool(labels[i]), bool(labels[j]), scale)
        p.setPen(QPen(ink, max(1.4, scale * 0.038)))
        if wedge:
            _wedge(p, a, b, ink, wedge, scale)
        elif order >= 3:
            _parallel(p, a, b, (-1, 0, 1), 0.075, scale)
        elif order >= 1.5:
            inside = rings.get(n)
            if order == 1.5:
                p.drawLine(a, b)
                _parallel(p, a, b, (1,) if inside is None else (inside,), 0.09, scale, dashed=True)
            else:
                _parallel(p, a, b, (-0.5, 0.5) if inside is None else (0, inside), 0.085, scale)
        else:
            p.drawLine(a, b)
    p.setPen(ink)
    for k, text in labels.items():
        if not text:
            continue
        point = to_screen(*sketch.atoms[k][1:3])
        p.fillRect(QRectF(point.x() - 0.26 * scale, point.y() - 0.26 * scale, 0.52 * scale, 0.52 * scale), ground)
        p.drawText(QRectF(point.x() - 30, point.y() - 12, 60, 24), Qt.AlignmentFlag.AlignCenter, text)


def _shortened(a, b, left, right, scale):
    dx, dy = b.x() - a.x(), b.y() - a.y()
    length = (dx * dx + dy * dy) ** 0.5 or 1.0
    gap = 0.3 * scale
    if left:
        a = QPointF(a.x() + dx / length * gap, a.y() + dy / length * gap)
    if right:
        b = QPointF(b.x() - dx / length * gap, b.y() - dy / length * gap)
    return a, b


def _parallel(p, a, b, offsets, width, scale, dashed=False):
    dx, dy = b.x() - a.x(), b.y() - a.y()
    length = (dx * dx + dy * dy) ** 0.5 or 1.0
    nx, ny = -dy / length, dx / length
    for offset in offsets:
        step = offset * width * scale * 2
        first = QPointF(a.x() + nx * step, a.y() + ny * step)
        second = QPointF(b.x() + nx * step, b.y() + ny * step)
        if dashed or (offset and len(offsets) == 2 and offsets[0] == 0):  # the inner line of a ring: shorter
            first = QPointF(first.x() + dx * 0.12, first.y() + dy * 0.12)
            second = QPointF(second.x() - dx * 0.12, second.y() - dy * 0.12)
        p.drawLine(first, second)


def _wedge(p, a, b, ink, kind, scale):
    from PySide6.QtGui import QPolygonF

    dx, dy = b.x() - a.x(), b.y() - a.y()
    length = (dx * dx + dy * dy) ** 0.5 or 1.0
    nx, ny = -dy / length * scale * 0.11, dx / length * scale * 0.11
    if kind == 'up':
        p.setBrush(ink)
        p.drawPolygon(QPolygonF([a, QPointF(b.x() + nx, b.y() + ny), QPointF(b.x() - nx, b.y() - ny)]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        return
    steps = 6
    for t in range(1, steps + 1):
        share = t / steps
        middle = QPointF(a.x() + dx * share, a.y() + dy * share)
        p.drawLine(QPointF(middle.x() + nx * share, middle.y() + ny * share),
                   QPointF(middle.x() - nx * share, middle.y() - ny * share))



class Canvas(QWidget):
    changed = Signal()

    def __init__(self, sketch=None, parent=None):
        super().__init__(parent)
        self.sketch = sketch or Sketch()
        self.tool = 'bond'
        self.order = 1
        self.scale = SCALE
        self.shift = (0.0, 0.0)
        self.history = []
        self.dragging = None  # (atom, (x, y) now)
        self.setMinimumSize(420, 320)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    # -- the plane and the screen ---------------------------------------------------------------------------
    def to_screen(self, x, y):
        return QPointF(self.width() / 2 + (x + self.shift[0]) * self.scale,
                       self.height() / 2 - (y + self.shift[1]) * self.scale)

    def to_plane(self, point):
        return ((point.x() - self.width() / 2) / self.scale - self.shift[0],
                (self.height() / 2 - point.y()) / self.scale - self.shift[1])

    def keep(self):
        self.history.append(self.sketch.copy())
        del self.history[:-UNDO]

    def undo(self):
        if not self.history:
            return False
        self.sketch = self.history.pop()
        self.update()
        self.changed.emit()
        return True

    # -- the drawing ----------------------------------------------------------------------------------------
    def label_of(self, k):
        return label_of(self.sketch, k)

    def paintEvent(self, event):
        dark = self.palette().window().color().lightness() < 128
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), self.palette().window())
        draw_formula(p, self.sketch, self.to_screen, self.scale, QColor('#e6edf3' if dark else '#1b2733'),
                     self.palette().window(), self.font())
        if self.dragging is not None:
            start = self.to_screen(*self.sketch.atoms[self.dragging[0]][1:3])
            p.setPen(QPen(QColor('#3f7fe0'), 2, Qt.PenStyle.DashLine))
            p.drawLine(start, self.to_screen(*self.dragging[1]))
        p.end()

    # -- the mouse ------------------------------------------------------------------------------------------
    def mousePressEvent(self, event):
        x, y = self.to_plane(event.position())
        atom = self.sketch.near(x, y)
        bond = self.sketch.near_bond(x, y) if atom is None else None
        self.keep()
        if self.tool == 'erase':
            if atom is not None:
                self.sketch.remove_atom(atom)
            elif bond is not None:
                self.sketch.bonds.pop(bond)
            else:
                self.history.pop()
        elif self.tool in TEMPLATES:
            self._template(self.tool, atom, x, y)
        elif self.tool.startswith('charge'):
            if atom is not None:
                symbol, ax, ay, charge = self.sketch.atoms[atom]
                self.sketch.atoms[atom] = (symbol, ax, ay, charge + (1 if self.tool == 'charge+' else -1))
            else:
                self.history.pop()
        elif self.tool in ELEMENTS:
            if atom is not None:
                symbol, ax, ay, charge = self.sketch.atoms[atom]
                self.sketch.atoms[atom] = (self.tool, ax, ay, charge)
            else:
                self.sketch.add_atom(self.tool, x, y)
        elif atom is not None:  # a bond: dragged from this atom
            self.dragging = (atom, (x, y))
            self.history.pop()
        elif bond is not None:
            i, j, order, wedge = self.sketch.bonds[bond]
            if self.tool in ('wedge', 'hash'):
                self.sketch.bonds[bond] = (i, j, 1, 'up' if self.tool == 'wedge' else 'down')
            else:
                nxt = {1: 2, 2: 3, 3: 1.5, 1.5: 1}.get(order, 1) if order == self.order else self.order
                self.sketch.bonds[bond] = (i, j, nxt, '')
        else:
            self.sketch.add_atom('C', x, y)
        self.update()
        self.changed.emit()

    def mouseMoveEvent(self, event):
        if self.dragging is not None:
            self.dragging = (self.dragging[0], self.to_plane(event.position()))
            self.update()

    def mouseReleaseEvent(self, event):
        if self.dragging is None:
            return
        start, (x, y) = self.dragging
        self.dragging = None
        self.keep()
        self.draw_bond(start, x, y)
        self.update()
        self.changed.emit()

    def wheelEvent(self, event):
        self.scale = max(14.0, min(140.0, self.scale * (1.1 if event.angleDelta().y() > 0 else 1 / 1.1)))
        self.update()

    def draw_bond(self, start, x, y, order=None):
        """A bond from the atom start to (x, y): to the atom there, or to a new one at the nearest grid angle."""
        order = self.order if order is None else order
        wedge = 'up' if self.tool == 'wedge' else 'down' if self.tool == 'hash' else ''
        target = self.sketch.near(x, y)
        if target is None or target == start:
            ax, ay = self.sketch.atoms[start][1], self.sketch.atoms[start][2]
            far = ((x - ax) ** 2 + (y - ay) ** 2) ** 0.5
            taken = [atan2(self.sketch.atoms[j][2] - ay, self.sketch.atoms[j][1] - ax)
                     for j in self.sketch.neighbours(start)]
            angle = atan2(y - ay, x - ax) if far > 0.3 else _free(taken) if taken else pi / 6
            angle = round(angle / GRID) * GRID
            element = self.tool if self.tool in ELEMENTS else 'C'
            target = self.sketch.add_atom(element, ax + LENGTH * cos(angle), ay + LENGTH * sin(angle))
        self.sketch.add_bond(start, target, 1 if wedge else order, wedge)
        return target

    def _template(self, name, atom, x, y):
        """A ring of the template: on nothing — where the click is; on an atom — fused to it; on a bond — over it."""
        n = TEMPLATES[name]
        aromatic = name == 'benzene'
        if atom is not None:
            ax, ay = self.sketch.atoms[atom][1], self.sketch.atoms[atom][2]
            taken = [atan2(self.sketch.atoms[j][2] - ay, self.sketch.atoms[j][1] - ax)
                     for j in self.sketch.neighbours(atom)]
            angle = _free(taken) if taken else pi / 2
            radius = LENGTH / (2 * sin(pi / n))
            cx, cy = ax + radius * cos(angle), ay + radius * sin(angle)
            first = atom
        else:
            cx, cy = x, y
            radius = LENGTH / (2 * sin(pi / n))
            first = self.sketch.add_atom('C', cx + radius, cy)
            ax, ay = self.sketch.atoms[first][1], self.sketch.atoms[first][2]
        made = [first]
        for k in range(1, n):
            angle = 2 * pi * k / n
            dx, dy = ax - cx, ay - cy
            px = cx + dx * cos(angle) - dy * sin(angle)
            py = cy + dx * sin(angle) + dy * cos(angle)
            found = self.sketch.near(px, py, 0.4)
            made.append(found if found is not None else self.sketch.add_atom('C', px, py))
        for k in range(n):
            self.sketch.add_bond(made[k], made[(k + 1) % n], 1.5 if aromatic else 1)
        return made


class SketchWindow(QDialog):
    def __init__(self, parent, molecule=None, to_tab=None, of_tab=None):
        """to_tab(molecule, formal) — a new tab of the drawing; of_tab() -> the structure of the tab shown."""
        super().__init__(parent)
        self.setWindowTitle(tr('Двумерный редактор формул'))
        self.to_tab, self.of_tab = to_tab, of_tab
        lay = QVBoxLayout(self)
        head = QHBoxLayout()
        hint = label(tr('Клик — атом, протянуть от атома — связь, клик по связи — её кратность.'), 'subtitle')
        hint.setWordWrap(True)
        head.addWidget(hint, 1)
        head.addWidget(help_button(tr(HELP)))
        lay.addLayout(head)
        tools = QHBoxLayout()
        self.tool = QComboBox()
        for key, name in TOOL_NAMES.items():
            self.tool.addItem(tr(name), key)
        for element in ELEMENTS:
            self.tool.addItem(tr('Атом {}').format(element), element)
        for key in TEMPLATES:
            self.tool.addItem({'benzene': tr('Бензол')}.get(key, tr('Кольцо {}').format(TEMPLATES[key])), key)
        tools.addWidget(self.tool)
        self.order = QComboBox()
        for value, name in ((1, tr('одинарная')), (2, tr('двойная')), (3, tr('тройная')), (1.5, tr('ароматическая'))):
            self.order.addItem(name, value)
        tools.addWidget(self.order)
        tools.addStretch(1)
        tools.addWidget(button(tr('Отменить'), lambda: self.canvas.undo()))
        tools.addWidget(button(tr('Очистить'), lambda: self.clear()))
        lay.addLayout(tools)
        self.canvas = Canvas(sketch_of(molecule) if molecule is not None and molecule.atoms else Sketch())
        lay.addWidget(self.canvas, 1)
        self.note = label('', 'subtitle')
        lay.addWidget(self.note)
        row = QHBoxLayout()
        row.addWidget(button(tr('Из вкладки'), lambda: self.take_tab()))
        row.addWidget(button(tr('В новую вкладку'), lambda: self.to_compass()))
        row.addWidget(button(tr('Открыть CDXML…'), lambda: self.open_cdxml()))
        row.addWidget(button(tr('Сохранить CDXML…'), lambda: self.save_cdxml()))
        row.addWidget(button(tr('Сохранить рисунок…'), lambda: self.save_picture()))
        row.addStretch(1)
        row.addWidget(button(tr('Закрыть'), self.close))
        lay.addLayout(row)
        self.tool.currentIndexChanged.connect(lambda _i: setattr(self.canvas, 'tool', self.tool.currentData()))
        self.order.currentIndexChanged.connect(lambda _i: setattr(self.canvas, 'order', self.order.currentData()))
        self.canvas.changed.connect(self.refresh)
        self.resize(760, 620)
        self.refresh()

    @property
    def sketch(self):
        return self.canvas.sketch

    def from_tab(self, molecule):
        """The structure of the tab as the drawing (its own is replaced)."""
        try:
            self.canvas.keep()
            self.canvas.sketch = sketch_of(molecule)
        except ValueError as exc:
            self.note.setText(str(exc))
            return False
        self.canvas.update()
        self.refresh()
        return True

    def take_tab(self):
        """«Из вкладки»: the structure of the tab shown now as the drawing (the old one kept for «Отменить»)."""
        molecule = self.of_tab() if self.of_tab is not None else None
        if molecule is None or not molecule.atoms:
            self.note.setText(tr('Во вкладке нет структуры.'))
            return False
        return self.from_tab(molecule)

    def clear(self):
        self.canvas.keep()
        self.canvas.sketch = Sketch()
        self.canvas.update()
        self.refresh()

    def refresh(self):
        atoms, bonds = len(self.sketch.atoms), len(self.sketch.bonds)
        hydrogens = sum(self.sketch.hydrogens(k) for k in range(atoms))
        molecule, _formal = molecule_of(self.sketch)
        self.note.setText(tr('Атомов: {} (и {} H), связей: {}. {}').format(atoms, hydrogens, bonds,
                                                                          molecule.formula if atoms else ''))

    def molecule_of(self, title=None):
        return molecule_of(self.sketch, title or tr('Рисунок'))

    def to_compass(self):
        if not self.sketch.atoms or self.to_tab is None:
            return None
        molecule, formal = self.molecule_of()
        self.to_tab(molecule, formal)
        return molecule

    def save_cdxml(self, path=None):
        """«Сохранить CDXML…»: the drawing for ChemDraw and other editors (cdxml_of)."""
        from pathlib import Path

        if not self.sketch.atoms:
            self.note.setText(tr('Рисунок пуст.'))
            return None
        if not path:
            from PySide6.QtWidgets import QFileDialog

            path, _ = QFileDialog.getSaveFileName(self, tr('Сохранить CDXML'), str(Path.home() / 'formula.cdxml'),
                                                  'ChemDraw XML (*.cdxml)')
        if not path:
            return None
        path = Path(path)
        if path.suffix.lower() != '.cdxml':
            path = path.with_suffix('.cdxml')
        try:
            path.write_text(cdxml_of(self.sketch), encoding='utf-8')
        except OSError as exc:
            self.note.setText(tr('Не сохранилось: {}').format(exc))
            return None
        self.note.setText(tr('Сохранено: {}').format(path.name))
        return path

    def open_cdxml(self, path=None):
        """«Открыть CDXML…»: a drawing of ChemDraw into the editor, its wedges kept (the old one — for «Отменить»)."""
        from pathlib import Path

        if not path:
            from PySide6.QtWidgets import QFileDialog

            path, _ = QFileDialog.getOpenFileName(self, tr('Открыть CDXML'), str(Path.home()),
                                                  'ChemDraw XML (*.cdxml)')
        if not path:
            return None
        try:
            sketch = sketch_of_cdxml(Path(path).read_text(encoding='utf-8'))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            self.note.setText(str(exc) if isinstance(exc, ValueError) else tr('Не открылось: {}').format(exc))
            return None
        self.canvas.keep()
        self.canvas.sketch = sketch
        self.canvas.update()
        self.refresh()
        return sketch

    def save_picture(self, path=None):
        from azimuth import picture_export

        if not path:
            path = picture_export.ask(self, 'formula.svg')
        if path:
            picture_export.save(self.canvas, path, '')
        return path


class SketchTool:
    """A part of the window of its own: it reaches the window only through the names of PORT."""

    PORT = ('molecule', 'new_document', 'notify', 'widget')

    def __init__(self, window):
        from azimuth.window_port import WindowPort

        self.w = WindowPort(window, self.PORT)
        self.window = None

    def open_window(self):
        if self.window is None:
            molecule = self.w.molecule if self.w.molecule is not None and self.w.molecule.atoms else None
            self.window = SketchWindow(self.w.widget, molecule, self.put_in_tab, lambda: self.w.molecule)
        self.window.show()
        self.window.raise_()
        return self.window

    def put_in_tab(self, molecule, formal=()):
        document = self.w.new_document(molecule.title or tr('Рисунок'), molecule)
        if formal and document is not None:
            document.file_formal = tuple(formal)
        self.w.notify(tr('Рисунок — в новой вкладке, плоский. Поднять его в 3D: «Построить → Сделать 3D '
                         '(RDKit)…» или оптимизация.'), 10000)
        return document
