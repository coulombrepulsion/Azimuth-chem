"""«Файл → Найти кристалл в Materials Project или OQMD…»: calculated structures with their energies (optimade.py), the
chosen one opened in «Компас · Кристалл».

§1 PURPOSE
    The roadmap, «Дальше», 16: COD holds measured structures; Materials Project and OQMD hold structures relaxed by
    DFT with the formation energy, the distance to the convex hull and (OQMD) the band gap — what a student compares
    his own calculation with (the roadmap of 1.0, А2: Si, TiO₂, MgO, NiO, SrTiO₃ against Materials Project).
§2 ALGORITHM
    As «Найти кристалл в COD…» (cod_window.py): the search and the download in a worker thread, the answer through a
    queued signal; the CIF (P 1, optimade.cif) is saved into FOLDER (Documents/Azimuth/Materials/<id>.cif) and opened
    as any CIF. The entries come sorted by the distance to the hull; «только устойчивые» keeps those within
    STABLE eV/atom of it.
§4 SPECIFICATION
    show(studio) -> OptimadeWindow; OptimadeWindow(parent, studio): source (QComboBox: 'mp' | 'oqmd'), formula,
    elements (QLineEdit), exact, stable (QCheckBox), table, status; find() -> started; answer((kind, payload, error));
    open_entry(row=None) -> started; open_page(); shown() -> the entries in the table; folder() -> Path.
    search_function / fetch_function — optimade.search / optimade.fetch (replaced in the tests).
§7 TESTS tests/gui/test_optimade_window.py (a fake server).
"""

import json
import threading

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from azimuth.i18n import tr
from azimuth.ui import action_button, help_button
from modules.compass.chemistry import optimade

STABLE = 0.05  # eV/atom above the hull: stable or nearly (metastable phases made in practice lie within ~0.05–0.1)


def _number(value, digits=3):
    return '' if value is None else f'{value:.{digits}f}'.replace('-', '−')


class OptimadeWindow(QDialog):
    def __init__(self, parent, studio=None):
        super().__init__(parent)
        from modules.compass.actions.naming_actions import _Relay

        self.studio, self.entries, self.count, self.busy = studio, [], 0, False
        self.search_function, self.fetch_function = optimade.search, optimade.fetch
        self.relay = _Relay(self)
        self.relay.done.connect(self.answer)
        self.setWindowTitle(tr('Кристаллы из Materials Project и OQMD'))
        layout = QVBoxLayout(self)
        note = tr('Materials Project и OQMD — базы кристаллов, посчитанных методом DFT (PBE, PBE+U): у каждой '
                  'структуры энергия образования и расстояние до выпуклой оболочки (0 — устойчивая фаза, несколько '
                  'сотых эВ/атом — метастабильная), у OQMD ещё ширина запрещённой зоны. Удобно сравнивать со своим '
                  'расчётом. Нужен интернет; отправляются только формула и элементы (OPTIMADE, без ключа).')
        row = QHBoxLayout()
        self.source = QComboBox()
        for key in ('mp', 'oqmd'):
            self.source.addItem(optimade.PROVIDERS[key].name, key)
        row.addWidget(self.source)
        self.formula = QLineEdit()
        self.formula.setPlaceholderText(tr('формула: TiO2'))
        self.elements = QLineEdit()
        self.elements.setPlaceholderText(tr('элементы: Ti O'))
        for box in (self.formula, self.elements):
            box.returnPressed.connect(self.find)
        row.addWidget(self.formula, 2)
        row.addWidget(self.elements, 2)
        self.exact = QCheckBox(tr('только эти элементы'))
        row.addWidget(self.exact)
        self.find_button = action_button(tr('Найти'), self.find, 'search')
        row.addWidget(self.find_button)
        row.addWidget(help_button(note))
        layout.addLayout(row)
        self.stable = QCheckBox(tr('Только устойчивые (до {} эВ/атом над выпуклой оболочкой)').format(
            f'{STABLE:g}'.replace('.', ',')))
        self.stable.toggled.connect(lambda _on: self.fill())
        layout.addWidget(self.stable)
        self.status = QLabel('')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([tr('Номер'), tr('Формула'), tr('Группа'), tr('Атомов в ячейке'),
                                              tr('ΔHf, эВ/атом'), tr('Над оболочкой, эВ/атом'), tr('Щель, эВ')])
        tips = {4: tr('Энергия образования из простых веществ на атом (DFT)'),
                5: tr('Расстояние до выпуклой оболочки: 0 — устойчивая фаза; больше — распадается на соседние фазы'),
                6: tr('Ширина запрещённой зоны (PBE занижает её; есть только у OQMD)')}
        for column, tip in tips.items():
            self.table.horizontalHeaderItem(column).setToolTip(tip)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.cellDoubleClicked.connect(lambda r, _c: self.open_entry(r))
        layout.addWidget(self.table, 1)
        bottom = QHBoxLayout()
        self.open_button = action_button(tr('Открыть в Компасе'), lambda: self.open_entry(), 'import')
        self.open_button.setEnabled(False)
        bottom.addWidget(self.open_button)
        self.page_button = action_button(tr('Страница в базе'), self.open_page, 'link')
        self.page_button.setEnabled(False)
        bottom.addWidget(self.page_button)
        self.table.itemSelectionChanged.connect(self._selected)
        bottom.addStretch(1)
        bottom.addWidget(action_button(tr('Закрыть'), self.accept, 'close'))
        layout.addLayout(bottom)
        self.resize(900, 560)

    def folder(self):
        from azimuth import project_folders

        return project_folders.default_projects_root().parent / 'Materials'

    def shown(self):
        if not self.stable.isChecked():
            return list(self.entries)
        return [e for e in self.entries if e.hull is not None and e.hull <= STABLE + 1e-9]

    def _row(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        return rows[0] if rows else None

    def _selected(self):
        chosen = self._row() is not None
        self.open_button.setEnabled(chosen and not self.busy)
        self.page_button.setEnabled(chosen)

    def _run(self, kind, job):
        self.busy = True
        self.find_button.setEnabled(False)
        self.open_button.setEnabled(False)
        relay = self.relay

        def work():
            try:
                relay.done.emit((kind, job(), None))
            except Exception as exc:  # no network, a timeout, a busy server: said in the status line
                relay.done.emit((kind, None, exc))

        threading.Thread(target=work, daemon=True).start()
        return True

    def find(self):
        if self.busy:
            return False
        provider = self.source.currentData()
        formula, elements = self.formula.text(), self.elements.text().replace(',', ' ').split()
        exact = self.exact.isChecked()
        try:
            optimade.query(formula, elements, exact)
        except ValueError as exc:
            self.status.setText(str(exc))
            return False
        self.status.setText(tr('Ищу в {}…').format(optimade.PROVIDERS[provider].name))
        search = self.search_function
        return self._run('search', lambda: (provider, search(provider, formula, elements, exact)))

    def open_entry(self, row=None):
        row = self._row() if row is None else row
        shown = self.shown()
        if self.busy or row is None or not 0 <= row < len(shown):
            return False
        chosen = shown[row]
        self.status.setText(tr('Загружаю структуру {}…').format(chosen.id))
        fetch = self.fetch_function
        return self._run('cif', lambda: (chosen, fetch(chosen.provider, chosen.id)))

    def open_page(self):
        row = self._row()
        shown = self.shown()
        if row is None or not 0 <= row < len(shown):
            return False
        return QDesktopServices.openUrl(QUrl(shown[row].page))

    def answer(self, message):
        kind, payload, error = message
        self.busy = False
        self.find_button.setEnabled(True)
        self._selected()
        if error is not None:
            self.status.setText(self.problem(error))
            return None
        if kind == 'search':
            _provider, (self.entries, self.count) = payload
            self.fill()
            return self.entries
        chosen, text = payload
        folder = self.folder()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f'{chosen.id}.cif'
        path.write_text(text, encoding='utf-8')
        self.status.setText(tr('Открыт {} {} — файл в папке {}.').format(
            optimade.PROVIDERS[chosen.provider].name, chosen.id, str(folder)))
        if self.studio is not None:
            self.studio.opening_tool.open_path(str(path))
        return path

    def fill(self):
        shown = self.shown()
        if not self.entries:
            self.status.setText(tr('Ничего не найдено. Проверьте формулу (TiO2) или элементы.'))
        elif not shown:
            self.status.setText(tr('Найдено {}, но устойчивых среди них нет — снимите флажок.').format(len(self.entries)))
        elif self.count > len(self.entries):
            self.status.setText(tr('Найдено {}; показаны первые {} — уточните условия.').format(self.count, len(self.entries)))
        else:
            self.status.setText(tr('Найдено: {}. Сверху — устойчивые; двойной щелчок — открыть в Компасе.').format(self.count))
        self.table.setRowCount(len(shown))
        for k, e in enumerate(shown):
            cells = (e.id, e.formula, e.group, '' if e.sites is None else str(e.sites), _number(e.formation),
                     _number(e.hull), _number(e.gap, 2))
            if not e.group:  # Materials Project gives no space group through OPTIMADE (null, 2026-12-04)
                cells = cells[:2] + ('—',) + cells[3:]
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if c == 1 and e.prototype:
                    item.setToolTip(tr('Прототип: ') + e.prototype)
                if c == 2 and not e.group:
                    item.setToolTip(tr('База не сообщает группу; Компас определит симметрию при открытии'))
                self.table.setItem(k, c, item)
        self._selected()

    @staticmethod
    def problem(error):
        from modules.compass.chemistry import pubchem

        if isinstance(error, json.JSONDecodeError):
            return tr('База ответила не так, как ожидалось.')
        if isinstance(error, ValueError):
            return str(error)
        why = pubchem.reason(error)
        return {
            'certificate': tr('Не удалось проверить сертификат сервера. Python с python.org не знает корневых '
                              'сертификатов — запустите «Install Certificates.command» из папки Python в «Программах».'),
            'timeout': tr('База не ответила вовремя — попробуйте ещё раз или уточните условия.'),
            'server': tr('База ответила ошибкой: ') + str(getattr(error, 'code', '')) +
            tr(' — сервер может быть занят; попробуйте через минуту.'),
        }.get(why, tr('База недоступна — проверьте подключение к интернету.') + ' (' +
              str(getattr(error, 'reason', error))[:120] + ')')


def show(studio):
    window = OptimadeWindow(studio if isinstance(studio, QWidget) else None, studio)
    studio._optimade_window = window
    window.show()
    return window
