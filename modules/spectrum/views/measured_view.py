"""«Опыт» of Spectrum: the result of a molecule next to its measured values (analysis/measured.py, analysis/cccbdb.py).

MeasuredPanel.load(output, level='') -> bool — True (the tab shown) for a molecule of up to measured.LARGEST atoms.
The 30 molecules of the course are known without the network; another molecule found before is read from the folder
of the user (cccbdb.cached); else «Найти в CCCBDB» looks for it on the network (PubChem → CAS → the page of CCCBDB,
cccbdb.find) in a worker thread, the answer by a queued signal (as «Найти в NIST…»); search_function is replaced in
the tests (no network there). Two cards side by side: the frequencies (the computed ones paired in order with the
measured fundamentals, the differences, the factor that brings them together and the factor of CCCBDB for the level of
the result; against the harmonic frequencies of experiment too where CCCBDB has them) and the structure and the
properties (the bonds, the dipole moment; the ionization energy and the enthalpy of formation as measured). The
source of the values and the page of the molecule in CCCBDB under them.
0.310.0 (the owner, 2026-12-04: «при открытии вкладки Опыт чтоб автоматически запускался поиск по соответствующей
молекуле», «надпись об отсутствии данных была в центре», «картинку добавить, и анимацию поиска опытных данных» — in
the style of the pictures of states, not Quill): the tab opened (showEvent) starts the search of a molecule not known
yet by itself — once per result; while it looks, the middle of the tab shows the lens gliding over the computed
spectrum and finding the measured lines (_Scan, drawn in the thin lines of azimuth/state_icons.py); nothing found —
the picture «measured-none», the line «Опытных данных нет» and «Искать снова», in the middle; the network failed —
«offline» and «Повторить». A page of CCCBDB without a single measured value (ferrocene: only its connectivity) is
said so (has_values).
§7 TESTS tests/spectrum/test_measured.py, tests/spectrum/test_cccbdb.py (the numbers), tests/gui/test_gui_spectrum.py
(the tab, the search).
"""

import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from azimuth.i18n import tr
from azimuth.ui import card


def _table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.verticalHeader().hide()
    return table


def _fill(table, rows):
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            item = QTableWidgetItem(value)
            if c:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(r, c, item)


def _signed(value, digits):
    return '—' if value is None else f'{value:+.{digits}f}'


class _Relay(QObject):
    done = Signal(object)


def has_values(entry):
    """A page of CCCBDB with something measured on it (ferrocene has a page with its connectivity only)."""
    return bool(entry.get('fundamentals') or entry.get('harmonic') or entry.get('bonds')
                or any(entry.get(k) is not None for k in ('dipole_debye', 'ie_ev', 'hf298_kj')))


class _Scan(QWidget):
    """The picture of the search: the computed spectrum in the thin lines of the pictures of states, the lens gliding
    over it and the measured lines (gold) found where it has passed; still — the picture as it is (state_icons)."""

    SIDE = 132
    LINES = ((18, 23), (31, 13), (38, 27))  # x, the top (in the 48 × 48 of the drawings)
    PERIOD = 2600  # ms there and back

    def __init__(self):
        from PySide6.QtCore import QEasingCurve, QVariantAnimation

        super().__init__()
        self.setFixedSize(self.SIDE, self.SIDE)
        self.name, self.phase = 'measured', 0.0
        self.motion = QVariantAnimation(self)
        self.motion.setStartValue(0.0)
        self.motion.setEndValue(1.0)
        self.motion.setDuration(self.PERIOD)
        self.motion.setLoopCount(-1)
        self.motion.setEasingCurve(QEasingCurve.Type.Linear)
        self.motion.valueChanged.connect(self._step)

    def _step(self, value):
        self.phase = float(value)
        self.update()

    def set_picture(self, name, moving=False):
        self.name = name
        if moving:
            self.motion.start()
        else:
            self.motion.stop()
            self.phase = 0.0
        self.update()

    def moving(self):
        from PySide6.QtCore import QAbstractAnimation

        return self.motion.state() == QAbstractAnimation.State.Running

    def lens_x(self):
        """The x of the lens (in 48): from 12 to 40 and back, slowing at the ends."""
        import math

        return 12 + 28 * (0.5 - 0.5 * math.cos(2 * math.pi * self.phase))

    def paintEvent(self, event):  # noqa: N802 — Qt's name
        from PySide6.QtCore import QByteArray, QPointF, QRectF
        from PySide6.QtGui import QColor, QPainter, QPen
        from PySide6.QtSvg import QSvgRenderer

        from azimuth import state_icons

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.moving():
            QSvgRenderer(QByteArray(state_icons.svg(self.name).encode('utf-8'))).render(painter, QRectF(self.rect()))
            painter.end()
            return
        text = state_icons.svg('measured')
        body = text.replace('<path d="M18 40V23M31 40V13M38 40V27" stroke="#c99a3a" stroke-dasharray="1.6 2"/>', '')
        QSvgRenderer(QByteArray(body.encode('utf-8'))).render(painter, QRectF(self.rect()))
        scale = self.SIDE / 48
        painter.scale(scale, scale)
        x = self.lens_x()
        going = self.phase < 0.5
        gold = QColor('#c99a3a')
        for line_x, top in self.LINES:  # found where the lens has passed (on its way there; all of them on the way back)
            passed = x >= line_x if going else True
            if passed:
                pen = QPen(gold, 1.0)  # in the 48 of the drawings, as their lines
                pen.setDashPattern([1.6, 2.0])
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(pen)
                fade = 1.0 if going else max(0.25, 1.0 - 2 * (self.phase - 0.5))
                painter.setOpacity(fade)
                painter.drawLine(QPointF(line_x, 40), QPointF(line_x, top))
                painter.setOpacity(1.0)
        ink = QColor(state_icons.INK)
        pen = QPen(ink, 1.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(QColor(255, 255, 255, 40))
        painter.drawEllipse(QPointF(x, 22), 6.2, 6.2)
        painter.drawLine(QPointF(x + 4.4, 26.4), QPointF(x + 8.5, 30.5))
        painter.end()


class _Empty(QWidget):
    """The middle of the tab while there is nothing to compare: the picture, a headline, the explanation and a button,
    all centred."""

    def __init__(self, act):
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(24, 24, 24, 24)
        column.setSpacing(10)
        column.addStretch(1)
        self.picture = _Scan()
        column.addWidget(self.picture, 0, Qt.AlignmentFlag.AlignHCenter)
        self.headline = QLabel()
        self.headline.setObjectName('cardtitle')
        self.headline.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        column.addWidget(self.headline)
        self.text = QLabel()
        self.text.setObjectName('subtitle')
        self.text.setWordWrap(True)
        self.text.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.text.setMaximumWidth(520)
        column.addWidget(self.text, 0, Qt.AlignmentFlag.AlignHCenter)
        self.button = QPushButton()
        self.button.clicked.connect(act)
        column.addSpacing(4)
        column.addWidget(self.button, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addStretch(2)
        self.kind = ''
        self.dots = 0
        from PySide6.QtCore import QTimer

        self.ticker = QTimer(self)
        self.ticker.setInterval(450)
        self.ticker.timeout.connect(self._tick)

    def _tick(self):
        self.dots = (self.dots + 1) % 4
        self.headline.setText(tr('Ищу опытные данные') + '.' * self.dots)

    BUTTONS = {'ready': 'Найти в CCCBDB', 'none': 'Искать снова', 'empty': 'Искать снова', 'error': 'Повторить'}

    def show_state(self, kind, text, button=''):
        """'ready', 'searching', 'none', 'empty' (a page without values), 'error'; the button of the state (BUTTONS) with
        its icon set here — the icon of a button is given once, by its first text (azimuth/polish.give_icon)."""
        from PySide6.QtCore import QSize

        from azimuth.button_icons import icon_name
        from azimuth.icons import icon

        key = self.BUTTONS.get(kind, '')
        button = tr(key) if key else ''
        name = icon_name(key, 'ru') if key else None
        self.button.setProperty('azimuthIconChecked', True)
        if name:
            self.button.setIcon(icon(name))
            self.button.setIconSize(QSize(16, 16))
        self.kind = kind
        pictures = {'ready': 'measured', 'searching': 'measured', 'none': 'measured-none', 'empty': 'measured-none',
                    'error': 'offline'}
        headlines = {'ready': tr('Опыт из CCCBDB'), 'searching': tr('Ищу опытные данные…'),
                     'none': tr('Опытных данных нет'), 'empty': tr('Опытных данных нет'),
                     'error': tr('Нет связи с CCCBDB')}
        self.picture.set_picture(pictures[kind], moving=kind == 'searching')
        self.headline.setText(headlines[kind])
        self.text.setText(text)
        self.button.setText(button)
        self.button.setVisible(bool(button))
        if kind == 'searching':
            self.dots = 3
            self.ticker.start()
        else:
            self.ticker.stop()
        self.show()


class MeasuredPanel(QWidget):
    def __init__(self):
        super().__init__()
        from modules.spectrum.analysis import cccbdb

        self.comparison, self.output, self.level, self.busy = None, None, '', False
        self.search_function = cccbdb.find
        self.cached_function = cccbdb.cached
        self.relay = _Relay(self)
        self.relay.done.connect(self.answer)
        self.searched = None  # the result searched for by itself (once per result, when the tab is opened)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 8, 0, 0)
        head = QHBoxLayout()
        self.title = QLabel()
        self.title.setObjectName('cardtitle')
        self.title.setWordWrap(True)
        head.addWidget(self.title, 1)
        column.addLayout(head)
        # the middle of the tab while there is nothing to compare (0.310.0); its button searches (again)
        self.empty = _Empty(lambda: self.search())
        self.search_button = self.empty.button
        self.search_button.setToolTip(tr('Опытные данные молекулы из NIST CCCBDB: номер CAS — по SMILES из PubChem, затем '
                                         'страница молекулы. Нужен интернет; отправляется только SMILES.'))
        column.addWidget(self.empty, 1)
        self.empty.hide()
        self.state = QLabel()
        self.state.setObjectName('subtitle')
        self.state.setWordWrap(True)
        column.addWidget(self.state)
        self.cards = QWidget()
        cards = QHBoxLayout(self.cards)
        cards.setContentsMargins(0, 0, 0, 0)
        cards.setSpacing(12)
        modes_card, modes_box = card(tr('Частоты · см⁻¹'))
        modes_box.setContentsMargins(14, 12, 14, 14)
        self.modes = _table([tr('Симметрия'), tr('Расчёт'), tr('Опыт'), tr('Δ')])
        modes_box.addWidget(self.modes, 1)
        self.modes_note = QLabel()
        self.modes_note.setObjectName('subtitle')
        self.modes_note.setWordWrap(True)
        modes_box.addWidget(self.modes_note)
        first_card = modes_card
        props_card, props_box = card(tr('Строение и свойства'))
        props_box.setContentsMargins(14, 12, 14, 14)
        self.properties = _table([tr('Величина'), tr('Расчёт'), tr('Опыт'), tr('Δ')])
        props_box.addWidget(self.properties, 1)
        from azimuth.ui import side_split

        cards.addWidget(side_split('spectrum.measured', first_card, props_card), 1)  # widths kept (0.249.33)
        column.addWidget(self.cards, 1)
        self.source = QLabel()
        self.source.setObjectName('subtitle')
        self.source.setWordWrap(True)
        self.source.setOpenExternalLinks(True)
        self.source.setTextFormat(Qt.TextFormat.RichText)
        column.addWidget(self.source)

    @staticmethod
    def _geometry(output):
        return getattr(output, 'geometry', None) or getattr(output, 'vibration_geometry', None)

    def load(self, output, level=''):
        from modules.spectrum.analysis import measured

        self.output, self.level, self.comparison = output, level, None
        geometry = self._geometry(output) if output is not None else None
        if not measured.searchable(geometry):
            return False
        entry = measured.identify(geometry)
        if entry is None:
            try:
                entry = self.cached_function(geometry)
            except Exception:  # noqa: BLE001 — a kept file of another version: searched anew
                entry = None
        if entry is not None and (entry.get('online') is not True or has_values(entry)):
            self.show_entry(entry)
            return True
        self.title.setText(tr('{} — опыт из CCCBDB').format(geometry.formula))
        self.state.hide()
        self.cards.hide()
        self.source.clear()
        self.empty.show_state('ready', tr('Этой молекулы нет среди 30 молекул курса — её опытные данные ищутся в сети, в '
                                          'NIST CCCBDB (около двух тысяч молекул), как только открыта эта вкладка.'),
                              tr('Найти в CCCBDB'))
        self.search_button.setEnabled(not self.busy)
        if self.isVisible():  # the tab is open: at once
            self.auto_search()
        return True

    def auto_search(self):
        """The search started by itself — once per result, for a molecule not known yet."""
        if self.output is None or self.searched is self.output or self.comparison is not None or self.busy:
            return False
        if self.empty.isHidden() or self.empty.kind != 'ready':
            return False
        self.searched = self.output
        return self.search()

    def showEvent(self, event):  # noqa: N802 — Qt's name
        super().showEvent(event)
        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, self.auto_search)  # the tab drawn first, then the search

    def search(self):
        geometry = self._geometry(self.output)
        if self.busy or geometry is None:
            return False
        self.busy = True
        self.search_button.setEnabled(False)
        self.empty.show_state('searching', tr('{}: номер CAS — по SMILES из PubChem, затем страница молекулы в NIST '
                                              'CCCBDB.').format(geometry.formula))
        asked = self.output

        def work():
            try:
                found = ('entry', self.search_function(geometry))
            except ValueError as exc:
                found = ('error', str(exc))
            except Exception as exc:  # noqa: BLE001 — never an exception in the window
                found = ('error', f'{type(exc).__name__}: {exc}')
            try:
                self.relay.done.emit((asked, found))
            except RuntimeError:  # the window was closed meanwhile
                pass

        threading.Thread(target=work, name='azimuth-cccbdb', daemon=True).start()
        return True

    def answer(self, message):
        asked, (kind, value) = message
        self.busy = False
        self.search_button.setEnabled(True)
        if asked is not self.output:  # another result was opened meanwhile
            return
        if kind == 'error':
            self.empty.show_state('error', value, tr('Повторить'))
        elif value is None:
            self.empty.show_state('none', tr('В NIST CCCBDB нет этой молекулы (или PubChem не знает её номер CAS) — '
                                             'расчёт сравнить не с чем.'), tr('Искать снова'))
        elif not has_values(value):
            from modules.spectrum.analysis import measured

            self.empty.show_state('empty', tr('У {} есть страница в NIST CCCBDB, но измерений на ней нет — ни частот, ни '
                                              'геометрии, ни энергий.').format(value.get('formula') or tr('молекулы')),
                                  tr('Искать снова'))
            self.source.setText(tr('<a href="{}">Страница молекулы в CCCBDB</a>').format(measured.url(value)))
        else:
            self.show_entry(value)

    def show_entry(self, entry):
        from modules.spectrum.analysis import measured

        self.comparison = found = measured.compare(entry, self.output)
        self.empty.hide()
        self.empty.picture.set_picture('measured')
        self.empty.ticker.stop()
        self.state.hide()
        self.cards.show()
        formula = entry.get('formula') or ''
        self.title.setText(tr('{} ({}) — расчёт и опыт').format(measured.name(entry).capitalize(), formula))
        vib = found.vibrations
        if vib is not None and vib.pairs:
            _fill(self.modes, [(label, f'{w:.0f}', f'{nu:.0f}', f'{w - nu:+.0f}') for w, nu, label in vib.pairs])
            lines = [tr('Средняя разница {:.0f} см⁻¹: гармонические частоты выше наблюдаемых.').format(vib.mean_abs),
                     tr('Множитель для этой молекулы {:.3f} (после него — {:.0f} см⁻¹).').format(vib.factor,
                                                                                         vib.mean_abs_scaled)]
            from modules.spectrum.analysis import scaling

            known = scaling.recommended(self.level) if self.level else None
            if known is not None:
                lines.append(tr('Множитель CCCBDB для {}/{}: {:.3f}.').format(known.method, known.basis, known.factor)
                             + ('' if known.exact else ' ' + tr('(такого базиса в CCCBDB нет — взят базис того же '
                                                                'размера)')))
            if found.harmonic is not None:
                lines.append(tr('С гармоническими частотами опыта средняя разница {:.0f} см⁻¹ — это ошибка самого метода, '
                                'без ангармоничности.').format(found.harmonic.mean_abs))
            lines.append(tr('Пары составлены по порядку частот, без симметрии: две близкие моды могут поменяться.'))
            self.modes_note.setText(' '.join(lines))
        else:
            _fill(self.modes, [])
            self.modes_note.setText(vib.reason if vib is not None else tr('В результате нет частот.'))
        rows = []
        for row in found.bonds:
            rows.append((tr('Длина {}, Å').format(row.pair), '—' if row.computed is None else f'{row.computed:.3f}',
                         f'{row.measured:.3f}', _signed(row.delta, 3)))
        if found.dipole is not None:
            computed, measured_value = found.dipole
            rows.append((tr('Дипольный момент, Д'), '—' if computed is None else f'{computed:.2f}',
                         f'{measured_value:.2f}', '—' if computed is None else f'{computed - measured_value:+.2f}'))
        if entry.get('ie_ev') is not None:
            rows.append((tr('Энергия ионизации, эВ'), '—', f"{entry['ie_ev']:.2f}", '—'))
        if entry.get('hf298_kj') is not None:
            rows.append((tr('ΔfH°(298 К), газ, кДж/моль'), '—', f"{entry['hf298_kj']:.1f}", '—'))
        _fill(self.properties, rows)
        if found.hints:  # far from experiment: another conformer, most likely
            self.state.setText('⚠ ' + ' '.join(found.hints))
            self.state.show()
        notes = ' '.join(tr(n) for n in found.notes)
        self.source.setText(
            (notes + ' ' if notes else '')
            + tr('Опыт: {} — <a href="{}">страница молекулы</a>; ΔfH — {}.').format(measured.SOURCE, measured.url(entry),
                                                                              entry.get('hf_source') or 'CCCBDB')
            + (' ' + tr('Найдено в сети и сохранено на этом компьютере.') if entry.get('online') else '')
            + ' ' + tr('Энергия ионизации и ΔfH даны для расчётов, которые их считают (ΔSCF, термохимический '
                       'рецепт); полная энергия одной молекулы с ними не сравнивается.'))
        return True
