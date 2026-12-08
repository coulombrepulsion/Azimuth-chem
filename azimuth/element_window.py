"""«Справка → Таблица Менделеева»: the periodic table and the isotopes; a click on an element shows a
small animation of its atom — the nucleus of protons and neutrons, the electrons going round it by shells — its mass,
how many protons, neutrons and electrons, its electron configuration, its electronegativity and radii, and its isotopes
(azimuth/elements.py, azimuth/isotope_table.py). «Окраска» colours the table by the families or by a property
(elements.PROPERTIES): lighter — smaller, darker — larger, grey — no value; the trends along a period and down a group
seen at once. colour_by(key) -> {symbol: colour} of the buttons; speed(z, shell) -> v/c of an electron of that shell.
The electrons go round as fast as Bohr's v/c = Z_eff/(137·n) has it (0.368.0, the owner: «можно ли увеличивать скорость
с ростом Z?»), Z_eff by Slater's rules over the shells: the K electrons of gold at 0.57 c, of hydrogen at 0.007 c — on
the picture as √(v/c), so that both are seen; the K electrons faster than 0.3 c are drawn in another colour (the
relativistic effects), and the card says v/c and γ of a 1s electron. A property colours in its own colours (PALETTES)
and a bar under the legend shows its scale, least to greatest (0.368.0, the owner: «какая-нибудь шкала вместо описания …
пусть у разных окрасок хоть цвет отличается»). The card is short enough to show three rows of
the isotopes (0.368.0, the owner: «чтоб хотя бы 3 влезало строчки таблицы»)."""

from math import cos, pi, sin, sqrt

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QLabel, QLayout, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from azimuth import elements
from azimuth.core import SYMBOLS
from azimuth.i18n import tr
from azimuth.isotope_table import STABLE, SUPERSCRIPT

SHELLS = 'KLMNOPQ'
PROTON, NEUTRON, ELECTRON = '#d65454', '#8a9bb0', '#2a62b8'
FAST = '#d9822b'  # the electrons faster than RELATIVISTIC
ALPHA = 1 / 137.035999
RELATIVISTIC = 0.3  # v/c from which the relativistic effects matter


def speed(z, shell):
    """v/c of an electron of the shell (0 — K) of the atom z: Bohr's Z_eff·α/n, Z_eff by Slater's rules over whole
    shells (0.30 or 0.35 for each other electron of the same shell, 0.85 of the shell below, 1 deeper)."""
    counts = elements.shells(z)
    if not 0 <= shell < len(counts) or not counts[shell]:
        return 0.0
    screen = (0.30 if shell == 0 else 0.35) * (counts[shell] - 1)
    if shell >= 1:
        screen += 0.85 * counts[shell - 1] + sum(counts[:shell - 1])
    return min(0.999, max(0.0, z - screen) * ALPHA / (shell + 1))


def gamma(v):
    return 1 / sqrt(1 - v * v)
GOLDEN = pi * (3 - sqrt(5))
LIGHT, DARK, NONE = QColor('#fbf1dc'), QColor('#b4521f'), '#e3e5ea'  # the scale of a property; no value
PALETTES = {  # each property its own colours, the least light, the greatest dark
    'electronegativity': (LIGHT, DARK),
    'covalent': (QColor('#e6f0fb'), QColor('#1f4f9a')),
    'vdw': (QColor('#e5f5ee'), QColor('#16725a')),
}


def _mix(t, key='electronegativity'):
    """The colour of the share t (0 — the least, 1 — the greatest) of the scale of the property key."""
    light, dark = PALETTES.get(key, (LIGHT, DARK))
    t = min(1.0, max(0.0, t))
    return QColor.fromRgbF(*(a + (b - a) * t for a, b in zip(light.getRgbF()[:3], dark.getRgbF()[:3]))).name()


class ColourScale(QWidget):
    """The scale of a colouring: its title, a bar light → dark with the least and the greatest value under its ends,
    and the grey of «нет значения». show_scale(key); text() — what it says, for the tests."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.key, self.title, self.least, self.greatest, self.unit = 'electronegativity', '', 0.0, 1.0, ''
        self.setMinimumHeight(64)
        self.setMinimumWidth(260)

    def show_scale(self, key):
        title, unit = elements.PROPERTIES[key]
        self.key, self.title, self.unit = key, tr(title), unit
        self.least, self.greatest = elements.span(key)
        self.setToolTip(tr('{}: светлее — меньше, темнее — больше; серые — нет значения.').format(self.title))
        self.update()

    def _number(self, value):
        return f'{value:.2f} {self.unit}'.strip()

    def text(self):
        return f'{self.title}: {self._number(self.least)} … {self._number(self.greatest)}'

    def paintEvent(self, event):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QLinearGradient

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ink = self.palette().windowText().color()
        font = p.font()
        font.setPixelSize(12)
        p.setFont(font)
        line = p.fontMetrics().height()
        left, right = 6.0, self.width() - 6.0
        p.setPen(ink)
        p.drawText(QRectF(left, 0, right - left, line), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   self.title + (f', {self.unit}' if self.unit else ''))
        none = tr('нет значения')
        gap = p.fontMetrics().horizontalAdvance(none) + 28
        bar = QRectF(left, line + 4, max(40.0, right - left - gap), 14)
        light, dark = PALETTES.get(self.key, (LIGHT, DARK))
        gradient = QLinearGradient(bar.topLeft(), bar.topRight())
        gradient.setColorAt(0, light)
        gradient.setColorAt(1, dark)
        p.setPen(QPen(dark.darker(115), 1))
        p.setBrush(gradient)
        p.drawRoundedRect(bar, 3, 3)
        p.setPen(ink)
        under = QRectF(bar.left(), bar.bottom() + 2, bar.width(), line)
        p.drawText(under, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, self._number(self.least))
        p.drawText(under, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop, self._number(self.greatest))
        swatch = QRectF(bar.right() + 12, bar.top(), 14, 14)
        p.setPen(QPen(QColor(NONE).darker(120), 1))
        p.setBrush(QColor(NONE))
        p.drawRoundedRect(swatch, 3, 3)
        p.setPen(ink)
        p.drawText(QRectF(swatch.right() + 4, bar.top() - 2, right - swatch.right(), 18),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, none)
        p.end()


class AtomView(QWidget):
    """The atom drawn: the nucleus (protons red, neutrons grey, packed as a disc), the shells K, L … as circles with
    their electrons going round as fast as speed(z, shell) has it (as √(v/c)). set_atom(z, a)."""

    FRAME_MS = 33

    def __init__(self, parent=None):
        super().__init__(parent)
        self.z, self.a, self.t = 1, 1, 0.0
        self.setMinimumSize(280, 280)
        self.timer = QTimer(self)
        self.timer.setInterval(self.FRAME_MS)
        self.timer.timeout.connect(self._step)

    def set_atom(self, z, a):
        self.z, self.a = int(z), max(int(a), int(z))
        self.update()

    def _step(self):
        self.t += self.FRAME_MS / 1000
        self.update()

    def showEvent(self, event):
        self.timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    @staticmethod
    def turn(v):
        """Radians a second on the picture of an electron at v/c: H 1s 1.3, Au 1s 5.3 — √ of the speed, so that the
        eighty times between them are seen and the fastest is not a blur."""
        return 0.8 + 6.0 * sqrt(v)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark = self.palette().window().color().lightnessF() < 0.5
        ink = QColor('#e7eaf0' if dark else '#1b2230')
        centre = QPointF(self.width() / 2, self.height() / 2)
        room = min(self.width(), self.height()) / 2 - 16
        counts = elements.shells(self.z)
        nucleus = min(room * 0.28, 7 + 2.4 * self.a ** (1 / 3))
        # the shells
        step = (room - nucleus - 10) / max(1, len(counts))
        faint = QColor(ink)
        faint.setAlpha(60)
        for k, count in enumerate(counts):
            radius = nucleus + 10 + step * (k + 0.8)
            p.setPen(QPen(faint, 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(centre, radius, radius)  # no K 2, L 8 … on the picture: they ran into one another
            v = speed(self.z, k)
            turn = self.turn(v)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(FAST if v >= RELATIVISTIC else ELECTRON if not dark else '#6ea2f0'))
            for e in range(count):
                angle = self.t * turn + 2 * pi * e / count + k * 0.7
                p.drawEllipse(QPointF(centre.x() + radius * cos(angle), centre.y() + radius * sin(angle)), 3.2, 3.2)
        # the nucleus: A balls on a disc (sunflower), Z of them protons spread evenly
        count = self.a
        ball = max(1.2, nucleus / sqrt(count) * 0.95)
        wobble = 0.6 * sin(self.t * 3)
        edge = QColor('#10151c' if dark else '#ffffff')
        protons = {int((i + 0.5) * count / self.z) for i in range(self.z)} if self.z else set()
        for i in range(count):
            r = (nucleus - ball) * sqrt((i + 0.5) / count)
            angle = i * GOLDEN
            point = QPointF(centre.x() + r * cos(angle) + wobble * cos(i),
                            centre.y() + r * sin(angle) + wobble * sin(i))
            p.setPen(QPen(edge, 0.6))
            p.setBrush(QColor(PROTON if i in protons else NEUTRON))
            p.drawEllipse(point, ball, ball)
        p.end()


class ElementsDialog(QDialog):
    """The periodic table in its frame — the groups 1–18 above, the periods 1–7 at the side, the lanthanides and the
    actinides below it with their names. A click on an element widens the window by a second frame: the atom, its
    numbers and the table of its isotopes (a row — the atom with that isotope). Every fact is a line of its own
    that never wraps, the atom is of a fixed size and the card of a fixed width — so no element makes it taller."""

    CARD_WIDTH = 450
    # the atom and the counts side by
    # side, the configuration and the shells in full lines under them; the mass and the share of the isotope are in its
    # table (its row chosen) — not repeated
    FACTS = ('Атомная масса', 'Изотоп', 'Протонов', 'Нейтронов', 'Электронов', 'Всего частиц', 'Скорость 1s-электрона')
    ATOM = 176  # px: the picture of the atom (200 before 0.368.0 — three rows of isotopes under it now)
    # the radii one per line (0.365.0: «Ван-дер-ваальсов радиус не влезает» — the owner, 2026-12-07)
    WIDE = ('Электронная конфигурация', 'Электроны по оболочкам', 'Электроотрицательность (Полинг)',
            'Ковалентный радиус, Å', 'Ван-дер-ваальсов радиус, Å')

    def __init__(self, parent=None, symbol=None):
        super().__init__(parent)
        from modules.compass.panels.periodic import ROWS

        self.setWindowTitle(tr('Таблица Менделеева'))
        outer = QHBoxLayout(self)
        outer.setSpacing(14)
        table = QGroupBox(tr('Периодическая система'))
        grid = QGridLayout(table)
        grid.setSpacing(3)
        self.buttons = {}

        def caption(text, tip, align):
            label = QLabel(text)
            label.setAlignment(align)
            label.setToolTip(tip)
            label.setStyleSheet('color: #7a8394;')
            return label

        centre = Qt.AlignmentFlag.AlignCenter
        for group in range(1, 19):
            grid.addWidget(caption(str(group), tr('Группа {}').format(group), centre | Qt.AlignmentFlag.AlignBottom),
                           0, group)
        for period in range(1, 8):
            grid.addWidget(caption(str(period), tr('Период {}').format(period), centre), period, 0)
        grid.setRowMinimumHeight(8, 12)  # a gap between the table and the f-block below it
        for row, entries in enumerate(ROWS):
            place = row + 1 if row < 7 else row + 2
            if row >= 7:
                name = tr('Лантаниды') if row == 7 else tr('Актиниды')
                grid.addWidget(caption(name + ':', tr('57–71') if row == 7 else tr('89–103'),
                                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), place, 0, 1, 3)
            for col, item in enumerate(entries):
                if not item:
                    continue
                if item in ('*', '**'):
                    grid.addWidget(caption('57–71' if item == '*' else '89–103',
                                           tr('Лантаниды') if item == '*' else tr('Актиниды'), centre), place, col + 1)
                    continue
                button = QPushButton(f'{SYMBOLS.index(item) + 1}\n{item}')
                button.setFixedSize(40, 43)
                button.setCheckable(True)
                button.setProperty('azimuthNoIcon', True)
                button.clicked.connect(lambda checked=False, s=item: self.click(s))
                grid.addWidget(button, place, col + 1)
                self.buttons[item] = button
        # in the gap above the transition metals, as tables have it: the switch of the colouring and its legend
        above = QWidget()
        stack = QVBoxLayout(above)
        stack.setContentsMargins(6, 0, 6, 0)
        stack.setSpacing(4)
        line = QHBoxLayout()
        line.addWidget(QLabel(tr('Окраска:')))
        self.colouring = QComboBox()
        self.colouring.addItem(tr('Семейства элементов'), 'family')
        for key, (title, _) in elements.PROPERTIES.items():
            self.colouring.addItem(tr(title), key)
        self.colouring.currentIndexChanged.connect(lambda _: self.colour_by(self.colouring.currentData()))
        line.addWidget(self.colouring)
        line.addStretch(1)
        stack.addLayout(line)
        self.legend = self._legend()
        stack.addWidget(self.legend)
        self.scale = ColourScale()
        self.scale.hide()
        stack.addWidget(self.scale)
        grid.addWidget(above, 1, 3, 3, 10)
        self.colour_by('family')
        outer.addWidget(table, 0, Qt.AlignmentFlag.AlignTop)

        self.card = QGroupBox()
        self.card.setFixedWidth(self.CARD_WIDTH)
        card = QGridLayout(self.card)
        card.setHorizontalSpacing(12)
        card.setVerticalSpacing(6)
        card.setContentsMargins(8, 6, 8, 8)
        self.atom = AtomView()
        self.atom.setFixedSize(self.ATOM, self.ATOM)
        card.addWidget(self.atom, 0, 0)
        facts = QGridLayout()
        facts.setVerticalSpacing(3)
        facts.setHorizontalSpacing(10)
        wide = QGridLayout()
        wide.setVerticalSpacing(2)
        wide.setHorizontalSpacing(10)
        self.facts = {}
        for layout, keys in ((facts, self.FACTS), (wide, self.WIDE)):
            for k, key in enumerate(keys):
                name = QLabel(tr(key) + ':')
                name.setStyleSheet('color: #5b6474;')
                value = QLabel()
                value.setWordWrap(layout is wide)  # a long configuration on two lines rather than cut — the names on one
                value.setStyleSheet('font-weight: 600;')
                value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                layout.addWidget(name, k, 0)
                layout.addWidget(value, k, 1)
                self.facts[key] = value
            layout.setColumnStretch(1, 1)
        card.addLayout(facts, 0, 1, Qt.AlignmentFlag.AlignVCenter)
        card.addLayout(wide, 1, 0, 1, 2)
        self.isotopes = QTableWidget(0, 3)
        self.isotopes.setHorizontalHeaderLabels([tr('Изотоп'), tr('Масса, а. е. м.'), tr('Доля')])
        self.isotopes.verticalHeader().hide()
        self.isotopes.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.isotopes.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.isotopes.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.isotopes.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.isotopes.verticalHeader().setDefaultSectionSize(24)
        self.isotopes.setMinimumHeight(self.isotopes.horizontalHeader().sizeHint().height() + 3 * 24 + 6)
        self.isotopes.currentCellChanged.connect(lambda row, *_: self.show_isotope(row))
        card.addWidget(self.isotopes, 2, 0, 1, 2)
        card.setRowStretch(2, 1)
        self.card.hide()  # until an element is chosen
        outer.addWidget(self.card, 0, Qt.AlignmentFlag.AlignTop)
        # the window as large as what it shows: the table alone, or the table and the card — the card as tall as the
        # table, so no element changes the height
        outer.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self.table = table
        self.symbol, self.rows = None, []
        if symbol in self.buttons:
            self.show_element(symbol)

    def colour_by(self, key):
        """The buttons coloured by the families or by a property of elements.PROPERTIES; returns {symbol: colour}."""
        colours = {}
        if key != 'family':
            least, greatest = elements.span(key)
            title, unit = elements.PROPERTIES[key]
        for symbol, button in self.buttons.items():
            name = tr(elements.NAMES[symbol])
            if key == 'family':
                family, colour = elements.CATEGORY[symbol]
                tip = f'{name} — {tr(family).lower()}'
            else:
                found = elements.value(key, symbol)
                colour = NONE if found is None else _mix((found - least) / (greatest - least), key)
                tip = f'{name} — {tr(title).lower()}: ' + ('—' if found is None else f'{found:.2f} {unit}'.strip())
            dark = key != 'family' and colour != NONE and QColor(colour).lightnessF() < 0.55
            button.setToolTip(tip)
            ink = 'white' if dark else '#1b2230'
            button.setStyleSheet(f'QPushButton {{padding: 0; background: {colour}; color: {ink}; '
                                 f'border: 1px solid {QColor(colour).darker(118).name()};}} '
                                 f'QPushButton:hover {{border: 2px solid #e2bf78;}} '
                                 'QPushButton:checked {background: #2a62b8; color: white; border-color: #2a62b8;}')
            colours[symbol] = colour
        self.legend.setVisible(key == 'family')
        self.scale.setVisible(key != 'family')
        if key != 'family':
            self.scale.show_scale(key)
        return colours

    def click(self, symbol):
        """A click on an element — its card; a second click on the same one hides the card again."""
        if symbol == self.symbol and not self.card.isHidden():
            self.hide_element()
        else:
            self.show_element(symbol)

    def hide_element(self):
        """The card hidden, the window narrower by it, no element chosen — and back where it was before the card
        (0.365.0, the owner: «после закрытия атома возвращалась в то же положение»)."""
        for button in self.buttons.values():
            button.setChecked(False)
        self.symbol = None
        self.card.hide()  # the window narrower by it (its fixed-size layout)
        before, self._before = getattr(self, '_before', None), None
        if before is not None and self.isVisible():
            self.adjustSize()
            self.move(before)

    def _legend(self):
        """The families and their colours, two columns."""
        legend = QWidget()
        rows = QGridLayout(legend)
        rows.setContentsMargins(6, 4, 6, 4)
        rows.setHorizontalSpacing(6)
        rows.setVerticalSpacing(3)
        half = (len(elements.CATEGORIES) + 1) // 2
        for k, (name, colour, _) in enumerate(elements.CATEGORIES):
            swatch = QLabel()
            swatch.setFixedSize(14, 14)
            swatch.setStyleSheet(f'background: {colour}; border: 1px solid {QColor(colour).darker(125).name()}; '
                                 'border-radius: 3px;')
            label = QLabel(tr(name))
            label.setStyleSheet('font-size: 12px;')
            rows.addWidget(swatch, k % half, 3 * (k // half))
            rows.addWidget(label, k % half, 3 * (k // half) + 1)
        rows.setColumnMinimumWidth(2, 18)
        rows.setColumnStretch(5, 1)
        return legend

    def _keep_on_screen(self, centre=None):
        """The window wider by the card — moved so that its middle stays where the middle of the table alone was (0.365.0,
        the owner: «чтоб целиком она оставалась по центру ровно»), and kept inside the screen."""
        screen = self.screen()
        if screen is None or not self.isVisible():
            return
        room, frame = screen.availableGeometry(), self.frameGeometry()
        x = self.x() if centre is None else self.x() + centre - frame.center().x()
        x = min(x, self.x() + room.right() - frame.right())  # the right edge inside
        x = max(x, self.x() + room.left() - frame.left())  # the left edge inside (wins)
        self.move(x, self.y())

    def fact(self, key):
        return self.facts[key].text()

    def _widen(self):
        """The card shown: the window grows by it (its fixed-size layout), kept on the screen."""
        if self.card.isHidden():
            self.card.setFixedHeight(self.table.height() if self.isVisible() else self.table.sizeHint().height())
            self._before = self.pos() if self.isVisible() else None
            centre = self.frameGeometry().center().x()
            self.card.show()
            if self.isVisible():
                self.adjustSize()  # the fixed-size layout grows now, not at the next turn
                self._keep_on_screen(centre)

    def show_element(self, symbol):
        """The card of the element: its most abundant isotope first (or its most stable one)."""
        for key, button in self.buttons.items():
            button.setChecked(key == symbol)
        self.symbol = symbol
        z = SYMBOLS.index(symbol) + 1
        self.card.setTitle(f'{tr(elements.NAMES[symbol])} · {symbol} · Z = {z}')
        self.rows = list(STABLE.get(symbol, ()))
        self.isotopes.blockSignals(True)
        self.isotopes.setRowCount(len(self.rows) or 1)
        if self.rows:
            for k, (number, mass, share) in enumerate(self.rows):
                for j, value in enumerate((str(number).translate(SUPERSCRIPT) + symbol, f'{mass:.6f}',
                                           f'{share * 100:.4g} %')):
                    self.isotopes.setItem(k, j, QTableWidgetItem(value))
            main = max(range(len(self.rows)), key=lambda k: self.rows[k][2])
        else:
            longest = elements.LONGEST.get(symbol, round(2.5 * z))
            self.isotopes.setItem(0, 0, QTableWidgetItem(str(longest).translate(SUPERSCRIPT) + symbol))
            self.isotopes.setItem(0, 1, QTableWidgetItem('—'))
            self.isotopes.setItem(0, 2, QTableWidgetItem(tr('нет в природе')))
            main = 0
        for k in range(self.isotopes.rowCount()):
            for j in range(3):
                self.isotopes.item(k, j).setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.isotopes.blockSignals(False)
        self.isotopes.setCurrentCell(main, 0)
        self.show_isotope(main)
        self._widen()
        return z

    @staticmethod
    def _number(key, symbol):
        found = elements.value(key, symbol)
        return '—' if found is None else f'{found:.2f}'

    def show_isotope(self, row):
        """The atom and the numbers of the isotope of that row."""
        symbol = self.symbol
        z = SYMBOLS.index(symbol) + 1
        if self.rows and 0 <= row < len(self.rows):
            number = self.rows[row][0]
        else:
            number = elements.LONGEST.get(symbol, round(2.5 * z))
        average = elements.mean_mass(symbol)
        self.atom.set_atom(z, number)
        values = {
            'Атомная масса': f'{average:.4f}' if average is not None else f'[{number}]',
            'Изотоп': str(number).translate(SUPERSCRIPT) + symbol,
            'Протонов': str(z), 'Нейтронов': str(number - z), 'Электронов': str(z), 'Всего частиц': str(number + z),
            'Скорость 1s-электрона': f'{speed(z, 0):.3g} c',
            'Электронная конфигурация': elements.text(z),
            'Электроны по оболочкам': ' '.join(f'{SHELLS[k]}{c}' for k, c in enumerate(elements.shells(z))),
            'Электроотрицательность (Полинг)': self._number('electronegativity', symbol),
            'Ковалентный радиус, Å': self._number('covalent', symbol),
            'Ван-дер-ваальсов радиус, Å': self._number('vdw', symbol),
        }
        for key, value in values.items():
            self.facts[key].setText(value)
        v = speed(z, 0)
        self.facts['Скорость 1s-электрона'].setToolTip(
            tr('По Бору: v/c = Z_eff/(137·n); γ = {:.3f} — во столько раз электрон «тяжелее»; с v/c > 0.3 '
               'нужны релятивистские методы (DKH, ZORA, ECP).').format(gamma(v)))
        return number
