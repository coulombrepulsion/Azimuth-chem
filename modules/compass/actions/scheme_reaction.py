"""«Инструменты → Схема реакции…» of Compass (0.342.0): several structures in a row with arrows and the
conditions over them, the arrows of a mechanism, and the picture of the whole for a paper or a handout.

§1 PURPOSE
    The owner (2026-12-05, «делай все»: ROADMAP, «Двумерные редакторы», 2). A scheme is how a reaction is written: the
    formulas of the starting materials, an arrow with the reagent and the conditions over and under it, the products;
    a mechanism adds the curved arrow of a pair of electrons (a full head) or of a single electron (a fishhook).
    The energy diagram of a reaction is another thing — it is in Spectrum («Профиль реакции»).
§2 ALGORITHM
    Scheme — the pieces in the order they are drawn: a formula (the Sketch of sketch_window, with its place and its
    caption under it), an arrow (two ends in the plane, a kind — 'reaction' →, 'equilibrium' ⇌, 'retro' ⇒, the texts
    over and under it, and the mechanism arrows 'pair' ↷ and 'single' ↿, drawn as a quarter of an ellipse through the
    middle bent aside), a text (a plus between the reagents, a label). The canvas draws them with
    sketch_window.draw_formula and QPainter; a piece is chosen by a click and dragged, its text typed in the window.
    «Из вкладок проекта» puts the structures of the tabs in a row (layout2d flattens each) with arrows between them.
    The picture — picture_export (SVG, PDF, PNG on white); the scheme itself — a JSON file .azscheme (0.345.0).
§4 SPECIFICATION
    Formula(sketch, x, y, caption), Arrow(kind, x1, y1, x2, y2, over, under), Text(words, x, y, size); Scheme(pieces)
    — place(piece), move(piece, dx, dy), remove(piece), bounds() -> (left, bottom, right, top), of_tabs(molecules,
    gap=2.0) -> Scheme; scheme_json(scheme) -> str, scheme_of_json(text) -> Scheme (0.345.0: the file .azscheme);
    SchemeCanvas(scheme) — .chosen, .changed; SchemeWindow(parent, tabs=None): add_formula(sketch | molecule),
    add_arrow(kind), add_text(words), save_picture(path=None), save_scheme(path=None), open_scheme(path=None),
    from_tabs(); SchemeTool(window).
§7 TESTS tests/gui/test_scheme_reaction.py — a scheme of two structures with an arrow and its conditions, the
    picture saved; the scheme of the tabs of the project.
"""

from dataclasses import dataclass, field, replace
from math import atan2, cos, hypot, pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from azimuth.i18n import tr
from azimuth.ui import button, help_button, label
from modules.compass.actions.sketch_window import Sketch, draw_formula, sketch_of

SCALE = 34.0  # pixels per Å at the start
FORMAT = 'azimuth-reaction-scheme'
SUFFIX = '.azscheme'
ARROW_KINDS = {'reaction': 'Стрелка реакции →', 'equilibrium': 'Равновесие ⇌', 'retro': 'Ретросинтез ⇒',
               'pair': 'Пара электронов ↷', 'single': 'Один электрон ↿'}
HELP = ('Схема реакции: формулы со стрелками и условиями, как в ChemDraw. «Из вкладок проекта» ставит структуры всех '
        'вкладок в ряд и соединяет их стрелками; «Формула из вкладки» добавляет одну, «Пустая формула» — чистое место '
        'для рисования (его правит двумерный редактор). Стрелка реакции несёт надписи над и под собой (реагент, '
        'растворитель, температура), равновесие — две встречные, ретросинтез — двойную. Стрелки механизма изогнуты: '
        '«пара электронов» с полным острием, «один электрон» — крючком, как принято для гомолиза. Выбранный кусок '
        'переносится мышью, его надписи вводятся в полях окна, «Удалить» убирает. «Сохранить рисунок…» даёт SVG, PDF '
        'или PNG на белом; «Сохранить схему…» — файл .azscheme, который «Открыть схему…» возвращает для правки. '
        'Энергетический профиль реакции — другое: он в Спектре.')


@dataclass
class Formula:
    sketch: object
    x: float = 0.0
    y: float = 0.0
    caption: str = ''

    def bounds(self):
        if not self.sketch.atoms:
            return (self.x - 1, self.y - 1, self.x + 1, self.y + 1)
        xs = [self.x + a[1] for a in self.sketch.atoms]
        ys = [self.y + a[2] for a in self.sketch.atoms]
        return (min(xs) - 0.8, min(ys) - 0.8, max(xs) + 0.8, max(ys) + 0.8)


@dataclass
class Arrow:
    kind: str = 'reaction'
    x1: float = 0.0
    y1: float = 0.0
    x2: float = 3.0
    y2: float = 0.0
    over: str = ''
    under: str = ''

    def bounds(self):
        return (min(self.x1, self.x2), min(self.y1, self.y2) - 0.8, max(self.x1, self.x2), max(self.y1, self.y2) + 0.8)


@dataclass
class Text:
    words: str = '+'
    x: float = 0.0
    y: float = 0.0
    size: float = 0.5

    def bounds(self):
        # the text is drawn from x (its left edge) at the height y of its middle; a character about 0.62 of the size
        # wide (0.368.0: the frame of a chosen «+» stood to the right of it — the text was drawn 120 px further left)
        half = 0.6 * self.size
        return (self.x - 0.08, self.y - half, self.x + 0.62 * self.size * max(1, len(self.words)) + 0.08, self.y + half)


@dataclass
class Scheme:
    pieces: list = field(default_factory=list)

    def place(self, piece):
        self.pieces.append(piece)
        return piece

    def remove(self, piece):
        if piece in self.pieces:
            self.pieces.remove(piece)

    def move(self, piece, dx, dy):
        if isinstance(piece, Arrow):
            piece.x1 += dx
            piece.y1 += dy
            piece.x2 += dx
            piece.y2 += dy
        else:
            piece.x += dx
            piece.y += dy

    def bounds(self):
        if not self.pieces:
            return (-4.0, -3.0, 4.0, 3.0)
        boxes = [p.bounds() for p in self.pieces]
        return (min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes))

    def copy(self):
        return Scheme([replace(p) if not isinstance(p, Formula) else Formula(p.sketch.copy(), p.x, p.y, p.caption)
                       for p in self.pieces])


def of_tabs(molecules, gap=2.5):
    """The structures in a row with arrows between them: [(title, Molecule)] -> Scheme."""
    scheme = Scheme()
    at = 0.0
    for n, (title, molecule) in enumerate(molecules):
        sketch = sketch_of(molecule)
        width = (max(a[1] for a in sketch.atoms) - min(a[1] for a in sketch.atoms)) if sketch.atoms else 1.0
        if n:
            scheme.place(Arrow('reaction', at, 0.0, at + gap, 0.0))
            at += gap + 0.6
        scheme.place(Formula(sketch, at + width / 2 + 0.6, 0.0, title))
        at += width + 1.6
    return scheme


def scheme_json(scheme):
    """The scheme as a file of its own (0.345.0): JSON {"format": FORMAT, "version": 1, "pieces": [...]} — a formula
    with its place, caption, atoms [symbol, x, y, charge] and bonds [i, j, order, wedge]; an arrow with its kind,
    ends and texts; a text with its words, place and size. Å of the drawing, y upwards."""
    import json

    pieces = []
    for p in scheme.pieces:
        if isinstance(p, Formula):
            pieces.append({'type': 'formula', 'x': p.x, 'y': p.y, 'caption': p.caption,
                           'atoms': [[s, float(x), float(y), int(q)] for s, x, y, q in p.sketch.atoms],
                           'bonds': [[int(i), int(j), 1.5 if o == 1.5 else int(o), w]
                                     for i, j, o, w in p.sketch.bonds]})
        elif isinstance(p, Arrow):
            pieces.append({'type': 'arrow', 'kind': p.kind, 'x1': p.x1, 'y1': p.y1, 'x2': p.x2, 'y2': p.y2,
                           'over': p.over, 'under': p.under})
        else:
            pieces.append({'type': 'text', 'words': p.words, 'x': p.x, 'y': p.y, 'size': p.size})
    return json.dumps({'format': FORMAT, 'version': 1, 'pieces': pieces}, ensure_ascii=False, indent=1)


def scheme_of_json(text):
    """scheme_json read back -> Scheme; ValueError for a file that is not a scheme of Azimuth."""
    import json

    try:
        data = json.loads(text)
        if not isinstance(data, dict) or data.get('format') != FORMAT:
            raise ValueError
        scheme = Scheme()
        for d in data.get('pieces', []):
            kind = d.get('type')
            if kind == 'formula':
                atoms = [(str(a[0]), float(a[1]), float(a[2]), int(a[3])) for a in d.get('atoms', [])]
                bonds = [(int(b[0]), int(b[1]), float(b[2]) if float(b[2]) == 1.5 else int(b[2]),
                          b[3] if len(b) > 3 and b[3] in ('up', 'down') else '') for b in d.get('bonds', [])]
                if any(not (0 <= i < len(atoms) and 0 <= j < len(atoms)) for i, j, *_r in bonds):
                    raise ValueError
                scheme.place(Formula(Sketch(atoms, bonds), float(d.get('x', 0)), float(d.get('y', 0)),
                                     str(d.get('caption', ''))))
            elif kind == 'arrow':
                scheme.place(Arrow(d.get('kind') if d.get('kind') in ARROW_KINDS else 'reaction',
                                   *(float(d.get(k, 0)) for k in ('x1', 'y1', 'x2', 'y2')),
                                   str(d.get('over', '')), str(d.get('under', ''))))
            elif kind == 'text':
                scheme.place(Text(str(d.get('words', '')), float(d.get('x', 0)), float(d.get('y', 0)),
                                  float(d.get('size', 0.5))))
        return scheme
    except (ValueError, TypeError, KeyError, IndexError):
        raise ValueError(tr('Это не схема реакции Азимута (или файл повреждён).')) from None


class SchemeCanvas(QWidget):
    changed = Signal()

    def __init__(self, scheme=None, parent=None):
        super().__init__(parent)
        self.scheme = scheme or Scheme()
        self.scale = SCALE
        self.chosen = None
        self.dragging = None
        self.setMinimumSize(520, 320)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def to_screen(self, x, y):
        left, bottom, right, top = self.scheme.bounds()
        cx, cy = (left + right) / 2, (bottom + top) / 2
        return QPointF(self.width() / 2 + (x - cx) * self.scale, self.height() / 2 - (y - cy) * self.scale)

    def to_plane(self, point):
        left, bottom, right, top = self.scheme.bounds()
        cx, cy = (left + right) / 2, (bottom + top) / 2
        return ((point.x() - self.width() / 2) / self.scale + cx, (self.height() / 2 - point.y()) / self.scale + cy)

    def fit(self):
        left, bottom, right, top = self.scheme.bounds()
        width, height = max(right - left, 1.0), max(top - bottom, 1.0)
        self.scale = max(8.0, min(60.0, min((self.width() - 40) / width, (self.height() - 40) / height)))
        self.update()

    def paintEvent(self, event):
        dark = self.palette().window().color().lightness() < 128
        ink = QColor('#e6edf3' if dark else '#1b2733')
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), self.palette().window())
        for piece in self.scheme.pieces:
            if piece is self.chosen:
                left, bottom, right, top = piece.bounds()
                a, b = self.to_screen(left, top), self.to_screen(right, bottom)
                p.setPen(QPen(QColor('#3f7fe0'), 1, Qt.PenStyle.DashLine))
                p.drawRect(QRectF(a, b))
            if isinstance(piece, Formula):
                draw_formula(p, piece.sketch, lambda x, y, piece=piece: self.to_screen(piece.x + x, piece.y + y),
                             self.scale, ink, self.palette().window(), self.font())
                if piece.caption:
                    self._words(p, piece.caption, (piece.bounds()[0] + piece.bounds()[2]) / 2, piece.bounds()[1],
                                ink, 0.42, Qt.AlignmentFlag.AlignHCenter)
            elif isinstance(piece, Arrow):
                self._arrow(p, piece, ink)
            else:
                self._words(p, piece.words, piece.x, piece.y, ink, piece.size, Qt.AlignmentFlag.AlignLeft)
        p.end()

    def _words(self, p, text, x, y, ink, size, align):
        font = QFont(self.font())
        font.setPixelSize(max(9, int(self.scale * size)))
        p.setFont(font)
        p.setPen(ink)
        point = self.to_screen(x, y)
        high = max(28.0, font.pixelSize() * 1.6)
        if align & Qt.AlignmentFlag.AlignHCenter:  # a caption under a formula: centred on x
            box = QRectF(point.x() - 240, point.y() - high / 2, 480, high)
        else:  # a text piece: it starts at x, as its frame (Text.bounds)
            box = QRectF(point.x(), point.y() - high / 2, 1000, high)
        p.drawText(box, align | Qt.AlignmentFlag.AlignVCenter, text)

    def _arrow(self, p, arrow, ink):
        a, b = self.to_screen(arrow.x1, arrow.y1), self.to_screen(arrow.x2, arrow.y2)
        width = max(1.6, self.scale * 0.045)
        p.setPen(QPen(ink, width))
        if arrow.kind in ('pair', 'single'):  # a curved arrow of a mechanism
            middle = QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)
            angle = atan2(b.y() - a.y(), b.x() - a.x())
            bend = hypot(b.x() - a.x(), b.y() - a.y()) * 0.42
            control = QPointF(middle.x() + bend * sin(angle), middle.y() - bend * cos(angle))
            path = QPainterPath(a)
            path.quadTo(control, b)
            p.drawPath(path)
            self._head(p, control, b, ink, width, full=arrow.kind == 'pair', half=arrow.kind == 'single')
            return
        p.drawLine(a, b)
        self._head(p, a, b, ink, width, full=True)
        if arrow.kind == 'equilibrium':  # the second line, back, a little aside
            angle = atan2(b.y() - a.y(), b.x() - a.x())
            step = 0.11 * self.scale
            shift = QPointF(step * sin(angle), -step * cos(angle))
            first = QPointF(b.x() - shift.x(), b.y() - shift.y())
            second = QPointF(a.x() - shift.x(), a.y() - shift.y())
            p.drawLine(first, second)
            self._head(p, first, second, ink, width, full=True)
        elif arrow.kind == 'retro':
            angle = atan2(b.y() - a.y(), b.x() - a.x())
            step = 0.09 * self.scale
            shift = QPointF(step * sin(angle), -step * cos(angle))
            p.drawLine(QPointF(a.x() + shift.x(), a.y() + shift.y()), QPointF(b.x() + shift.x(), b.y() + shift.y()))
        if arrow.over:
            self._words(p, arrow.over, (arrow.x1 + arrow.x2) / 2, max(arrow.y1, arrow.y2) + 0.45, ink, 0.4,
                        Qt.AlignmentFlag.AlignHCenter)
        if arrow.under:
            self._words(p, arrow.under, (arrow.x1 + arrow.x2) / 2, min(arrow.y1, arrow.y2) - 0.45, ink, 0.4,
                        Qt.AlignmentFlag.AlignHCenter)

    def _head(self, p, a, b, ink, width, full=True, half=False):
        angle = atan2(b.y() - a.y(), b.x() - a.x())
        size = max(6.0, self.scale * 0.26)
        left = QPointF(b.x() - size * cos(angle - pi / 7), b.y() - size * sin(angle - pi / 7))
        right = QPointF(b.x() - size * cos(angle + pi / 7), b.y() - size * sin(angle + pi / 7))
        if half:  # a fishhook: one barb only
            p.drawLine(b, left)
            return
        if full:
            p.setBrush(ink)
            p.drawPolygon(QPolygonF([b, left, right]))
            p.setBrush(Qt.BrushStyle.NoBrush)

    # -- the mouse ------------------------------------------------------------------------------------------
    def piece_at(self, x, y):
        for piece in reversed(self.scheme.pieces):
            left, bottom, right, top = piece.bounds()
            if left - 0.3 <= x <= right + 0.3 and bottom - 0.3 <= y <= top + 0.3:
                return piece
        return None

    def mousePressEvent(self, event):
        x, y = self.to_plane(event.position())
        self.chosen = self.piece_at(x, y)
        self.dragging = (x, y) if self.chosen is not None else None
        self.update()
        self.changed.emit()

    def mouseMoveEvent(self, event):
        if self.dragging is None or self.chosen is None:
            return
        x, y = self.to_plane(event.position())
        self.scheme.move(self.chosen, x - self.dragging[0], y - self.dragging[1])
        self.dragging = (x, y)
        self.update()

    def mouseReleaseEvent(self, event):
        self.dragging = None
        self.changed.emit()

    def wheelEvent(self, event):
        self.scale = max(8.0, min(80.0, self.scale * (1.1 if event.angleDelta().y() > 0 else 1 / 1.1)))
        self.update()


class SchemeWindow(QDialog):
    def __init__(self, parent, tabs=None):
        """tabs() -> [(title, Molecule)] of the tabs of the project with a structure."""
        super().__init__(parent)
        self.setWindowTitle(tr('Схема реакции'))
        self.tabs = tabs or (lambda: [])
        lay = QVBoxLayout(self)
        head = QHBoxLayout()
        hint = label(tr('Формулы со стрелками и условиями; кусок переносится мышью.'), 'subtitle')
        hint.setWordWrap(True)
        head.addWidget(hint, 1)
        head.addWidget(help_button(tr(HELP)))
        lay.addLayout(head)
        tools = QHBoxLayout()
        tools.addWidget(button(tr('Из вкладок проекта'), lambda: self.from_tabs()))
        self.which = QComboBox()
        # a long title of a tab no longer widens the window past the screen (0.368.0, the owner: «открывается по
        # ширине больше, чем мой экран»): the combos as wide as some 16 letters, the title whole in the list
        for combo in (self.which,):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(16)
        tools.addWidget(self.which)
        tools.addWidget(button(tr('Формула из вкладки'), lambda: self.add_from_tab()))
        tools.addWidget(button(tr('Пустая формула'), lambda: self.add_formula()))
        tools.addStretch(1)
        lay.addLayout(tools)
        # the arrows and the words a row of their own (0.368.0: all in one row made the window wider than a screen)
        tools = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.kind.setMinimumContentsLength(12)
        for key, name in ARROW_KINDS.items():
            self.kind.addItem(tr(name), key)
        tools.addWidget(self.kind)
        tools.addWidget(button(tr('Стрелку'), lambda: self.add_arrow()))
        tools.addWidget(button(tr('Подпись «+»'), lambda: self.add_text('+')))
        tools.addWidget(button(tr('Удалить'), lambda: self.remove_chosen()))
        tools.addStretch(1)
        lay.addLayout(tools)
        self.canvas = SchemeCanvas()
        lay.addWidget(self.canvas, 1)
        texts = QHBoxLayout()
        self.over = QLineEdit()
        self.over.setPlaceholderText(tr('над стрелкой (реагент)'))
        self.under = QLineEdit()
        self.under.setPlaceholderText(tr('под стрелкой (условия) или подпись формулы'))
        for item in (self.over, self.under):
            texts.addWidget(item)
            item.textChanged.connect(lambda _t: self.set_words())
        lay.addLayout(texts)
        self.note = label('', 'subtitle')
        lay.addWidget(self.note)
        row = QHBoxLayout()
        row.addWidget(button(tr('Вписать'), lambda: self.canvas.fit()))
        row.addWidget(button(tr('Открыть схему…'), lambda: self.open_scheme()))
        row.addWidget(button(tr('Сохранить схему…'), lambda: self.save_scheme()))
        row.addWidget(button(tr('Сохранить рисунок…'), lambda: self.save_picture()))
        row.addStretch(1)
        row.addWidget(button(tr('Закрыть'), self.close))
        lay.addLayout(row)
        self.canvas.changed.connect(self.refresh)
        self.resize(900, 640)
        self.refresh_tabs()
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.fit_screen()

    def fit_screen(self):
        """The window inside the free part of its screen (without the Dock and the menu bar), 24 px from its edges."""
        screen = self.screen()
        if screen is None:
            return
        room = screen.availableGeometry().adjusted(24, 24, -24, -24)
        frame = self.frameGeometry()
        extra_w, extra_h = frame.width() - self.width(), frame.height() - self.height()
        width = max(self.minimumSizeHint().width(), min(self.width(), room.width() - extra_w))
        height = max(self.minimumSizeHint().height(), min(self.height(), room.height() - extra_h))
        if (width, height) != (self.width(), self.height()):
            self.resize(width, height)
        frame = self.frameGeometry()
        x = min(max(frame.x(), room.left()), max(room.left(), room.right() - frame.width()))
        y = min(max(frame.y(), room.top()), max(room.top(), room.bottom() - frame.height()))
        if (x, y) != (frame.x(), frame.y()):
            self.move(x, y)

    @property
    def scheme(self):
        return self.canvas.scheme

    def refresh_tabs(self):
        self.which.clear()
        for title, molecule in self.tabs():
            self.which.addItem(title, molecule)

    def from_tabs(self):
        found = self.tabs()
        if not found:
            self.note.setText(tr('Нет вкладок со структурой.'))
            return None
        try:
            self.canvas.scheme = of_tabs(found)
        except ValueError as exc:
            self.note.setText(str(exc))
            return None
        self.canvas.chosen = None
        self.canvas.fit()
        self.refresh()
        return self.canvas.scheme

    def add_from_tab(self):
        molecule = self.which.currentData()
        if molecule is None:
            self.note.setText(tr('Нет вкладок со структурой.'))
            return None
        try:
            sketch = sketch_of(molecule)
        except ValueError as exc:
            self.note.setText(str(exc))
            return None
        return self.add_formula(sketch, self.which.currentText())

    def add_formula(self, sketch=None, caption=''):
        left, _bottom, right, _top = self.scheme.bounds()
        piece = self.scheme.place(Formula(sketch or Sketch(), right + 2.5, 0.0, caption))
        self.canvas.chosen = piece
        self.canvas.fit()
        self.refresh()
        return piece

    def add_arrow(self, kind=None):
        left, _bottom, right, _top = self.scheme.bounds()
        piece = self.scheme.place(Arrow(kind or self.kind.currentData(), right + 0.6, 0.0, right + 3.2, 0.0))
        self.canvas.chosen = piece
        self.canvas.fit()
        self.refresh()
        return piece

    def add_text(self, words='+'):
        left, _bottom, right, _top = self.scheme.bounds()
        piece = self.scheme.place(Text(words, right + 0.8, 0.0))
        self.canvas.chosen = piece
        self.canvas.fit()
        self.refresh()
        return piece

    def set_words(self):
        piece = self.canvas.chosen
        if isinstance(piece, Arrow):
            piece.over, piece.under = self.over.text(), self.under.text()
        elif isinstance(piece, Formula):
            piece.caption = self.under.text()
        elif isinstance(piece, Text) and self.over.text():
            piece.words = self.over.text()
        self.canvas.update()

    def remove_chosen(self):
        if self.canvas.chosen is None:
            return False
        self.scheme.remove(self.canvas.chosen)
        self.canvas.chosen = None
        self.canvas.update()
        self.refresh()
        return True

    def refresh(self):
        piece = self.canvas.chosen
        for item in (self.over, self.under):
            item.blockSignals(True)
        self.over.setText(piece.over if isinstance(piece, Arrow) else piece.words if isinstance(piece, Text) else '')
        self.under.setText(piece.under if isinstance(piece, Arrow) else
                           piece.caption if isinstance(piece, Formula) else '')
        for item in (self.over, self.under):
            item.blockSignals(False)
        kinds = {'formula': 0, 'arrow': 0, 'text': 0}
        for p in self.scheme.pieces:
            kinds['formula' if isinstance(p, Formula) else 'arrow' if isinstance(p, Arrow) else 'text'] += 1
        self.note.setText(tr('Формул: {}, стрелок: {}, подписей: {}.').format(kinds['formula'], kinds['arrow'],
                                                                             kinds['text']))

    def save_scheme(self, path=None):
        """«Сохранить схему…»: the scheme as a file of Azimuth (SUFFIX, JSON) to open and edit again."""
        from pathlib import Path

        if not path:
            from PySide6.QtWidgets import QFileDialog

            path, _ = QFileDialog.getSaveFileName(self, tr('Сохранить схему реакции'),
                                                  str(Path.home() / ('scheme' + SUFFIX)),
                                                  tr('Схема реакции Азимута') + f' (*{SUFFIX})')
        if not path:
            return None
        path = Path(path)
        if not path.suffix:
            path = path.with_suffix(SUFFIX)
        try:
            path.write_text(scheme_json(self.scheme), encoding='utf-8')
        except OSError as exc:
            self.note.setText(tr('Не сохранилось: {}').format(exc))
            return None
        self.note.setText(tr('Схема сохранена: {}').format(path.name))
        return path

    def open_scheme(self, path=None):
        """«Открыть схему…»: a scheme saved by «Сохранить схему…» instead of the one drawn now."""
        from pathlib import Path

        if not path:
            from PySide6.QtWidgets import QFileDialog

            path, _ = QFileDialog.getOpenFileName(self, tr('Открыть схему реакции'), str(Path.home()),
                                                  tr('Схема реакции Азимута') + f' (*{SUFFIX} *.json)')
        if not path:
            return None
        try:
            scheme = scheme_of_json(Path(path).read_text(encoding='utf-8'))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            self.note.setText(str(exc) if isinstance(exc, ValueError) else tr('Не открылось: {}').format(exc))
            return None
        self.canvas.scheme = scheme
        self.canvas.chosen = None
        self.canvas.fit()
        self.refresh()
        return scheme

    def save_picture(self, path=None):
        from azimuth import picture_export

        if not path:
            path = picture_export.ask(self, 'scheme.svg')
        if path:
            picture_export.save(self.canvas, path, '')
        return path


class SchemeReactionTool:
    """A part of the window of its own: it reaches the window only through the names of PORT."""

    PORT = ('current_document', 'document_title', 'documents', 'molecule', 'widget')

    def __init__(self, window):
        from azimuth.window_port import WindowPort

        self.w = WindowPort(window, self.PORT)
        self.window = None

    def tabs(self):
        out = []
        for k, d in enumerate(getattr(self.w, 'documents', [])):
            molecule = self.w.molecule if k == self.w.current_document else d.molecule
            if molecule is not None and molecule.atoms:
                out.append((self.w.document_title(k), molecule))
        return out

    def open_window(self):
        if self.window is None:
            self.window = SchemeWindow(self.w.widget, self.tabs)
        else:
            self.window.refresh_tabs()
        self.window.show()
        self.window.raise_()
        return self.window
