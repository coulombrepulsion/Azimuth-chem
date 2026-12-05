"""«Расчёт → Шаги расчёта → Анализ белка по траектории…» (0.333.0): the fluctuations of the residues (RMSF), the
occupancy of the hydrogen bonds, the secondary structure by DSSP and the clusters of the conformations of a protein
along the frames of the tab (md_protein.py); the data as CSV, the plot as a picture; a cluster double-clicked shows its
central frame.

§4 SPECIFICATION
    ProteinMdWindow(parent, frames, residues, show_frame=None, times=None, unit=''): tabs (RMSF, hbonds, secondary,
    clusters); rmsf() -> [(label, Å)]; find_hbonds() -> [(d, h, a, share)]; find_secondary() -> (keys, strings);
    find_clusters() -> [(centre, frames)]; save_csv(path=None).
§7 TESTS tests/gui/test_gui_files.py::test_protein_along_a_trajectory.
"""

from PySide6.QtWidgets import (QCheckBox, QDialog, QDoubleSpinBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
                               QPushButton, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from azimuth.i18n import tr
from modules.compass.actions.qe_plots import LINE, CurvesPlot
from modules.compass.chemistry import md_protein as mp
from modules.compass.chemistry import selection

HELIX, STRAND = '#c0504d', '#2a62b8'


def _table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels([tr(h) for h in headers])
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    return table


def _fill(table, rows):
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            table.setItem(r, c, QTableWidgetItem(str(value)))


class ProteinMdWindow(QDialog):
    def __init__(self, parent, frames, residues, show_frame=None, times=None, unit=''):
        super().__init__(parent)
        self.setWindowTitle(tr('Анализ белка по траектории'))
        self.frames, self.residues, self.show_frame = frames, residues, show_frame
        self.times, self.unit = times, unit
        self.symbols = [a.symbol for a in frames[0].atoms]
        self.xyz = mp.coordinates(frames)
        self.alpha = selection.select('атом CA и белок', frames[0], residues)
        self.protein = selection.select('белок', frames[0], residues)
        self.rows, self.header, self.name = [], [], 'protein.csv'
        lay = QVBoxLayout(self)
        self.note = QLabel(tr('{} кадров, {} атомов, остатков белка: {}.').format(
            len(frames), len(self.symbols), len({residues[k].key for k in self.protein})))
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)
        # RMSF
        page = QWidget()
        box = QVBoxLayout(page)
        self.rmsf_plot = CurvesPlot()
        self.rmsf_plot.setMinimumSize(560, 300)
        box.addWidget(self.rmsf_plot, 1)
        self.tabs.addTab(page, tr('RMSF остатков'))
        # hydrogen bonds
        page = QWidget()
        box = QVBoxLayout(page)
        row = QHBoxLayout()
        self.with_water = QCheckBox(tr('И с водой, ионами, лигандами'))
        row.addWidget(self.with_water)
        row.addStretch(1)
        find = QPushButton(tr('Найти связи'))
        row.addWidget(find)
        box.addLayout(row)
        self.hbond_table = _table(('Донор', 'Акцептор', 'Заселённость, %'))
        box.addWidget(self.hbond_table, 1)
        self.tabs.addTab(page, tr('Водородные связи'))
        find.clicked.connect(self.find_hbonds)
        # secondary structure
        page = QWidget()
        box = QVBoxLayout(page)
        self.ss_plot = CurvesPlot()
        self.ss_plot.setMinimumSize(560, 260)
        box.addWidget(self.ss_plot, 1)
        self.ss_note = QLabel(' ')
        self.ss_note.setWordWrap(True)
        box.addWidget(self.ss_note)
        self.tabs.addTab(page, tr('Вторичная структура'))
        # clusters
        page = QWidget()
        box = QVBoxLayout(page)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr('Порог RMSD по Cα:')))
        self.cutoff = QDoubleSpinBox()
        self.cutoff.setRange(0.1, 10.0)
        self.cutoff.setDecimals(2)
        self.cutoff.setSuffix(' Å')
        self.cutoff.setValue(1.5)
        row.addWidget(self.cutoff)
        row.addStretch(1)
        group = QPushButton(tr('Найти кластеры'))
        row.addWidget(group)
        box.addLayout(row)
        self.cluster_table = _table(('Кластер', 'Кадров', 'Доля, %', 'Центральный кадр'))
        box.addWidget(self.cluster_table, 1)
        box.addWidget(QLabel(tr('Двойной щелчок по кластеру — его центральный кадр на модели.')))
        self.tabs.addTab(page, tr('Кластеры'))
        group.clicked.connect(self.find_clusters)
        self.cluster_table.cellDoubleClicked.connect(self.show_cluster)
        row = QHBoxLayout()
        row.addStretch(1)
        save = QPushButton(tr('Сохранить CSV…'))
        close = QPushButton(tr('Закрыть'))
        row.addWidget(save)
        row.addWidget(close)
        lay.addLayout(row)
        save.clicked.connect(lambda: self.save_csv())
        close.clicked.connect(self.close)
        self.tabs.currentChanged.connect(self.tab_changed)
        self.clusters = []
        self.resize(720, 560)
        self.rmsf()

    def tab_changed(self, index):
        if index == 2 and not self.ss_plot.series:
            self.find_secondary()

    def rmsf(self):
        if len(self.alpha) < 3:
            self.note.setText(self.note.text() + ' ' + tr('Атомов Cα белка меньше трёх — RMSF не считается.'))
            return []
        values = mp.rmsf(self.xyz, self.alpha)
        found = mp.residue_rmsf(values, tuple(self.residues[k] if k in set(self.protein) else None
                                              for k in range(len(self.residues))), self.symbols)
        points = [(float(self.residues[k].number), float(values[k])) for k in self.alpha]
        self.rmsf_plot.series = [(tr('RMSF'), LINE, [], points)]
        self.rmsf_plot.x_axis, self.rmsf_plot.y_axis = tr('остаток'), 'RMSF, Å'
        self.rmsf_plot.update()
        self.rows, self.header, self.name = [(label, f'{v:.3f}') for label, v in found], [tr('Остаток'), 'RMSF, Å'], \
            'rmsf.csv'
        return found

    def _name(self, k):
        return f'{selection.describe(self.residues, k)}'

    def find_hbonds(self):
        among = None if self.with_water.isChecked() else self.protein
        found = mp.hbonds(self.xyz, self.symbols, among=among)
        rows = [(self._name(d) + '–H', self._name(a), f'{100 * share:.0f}') for d, h, a, share in found[:300]]
        _fill(self.hbond_table, rows)
        self.rows, self.header, self.name = rows, [tr('Донор'), tr('Акцептор'), tr('Заселённость, %')], 'hbonds.csv'
        return found

    def find_secondary(self):
        keys, strings = mp.secondary(self.xyz, self.residues)
        if not keys:
            self.ss_note.setText(tr('Нет остатков белка с атомами N, CA, C, O — вторичная структура не определяется.'))
            return keys, strings
        shares = mp.shares(strings)
        numbers = [float(k[1]) for k in keys]
        self.ss_plot.series = [(tr('спираль (H, G)'), HELIX, [], list(zip(numbers, [h for h, _ in shares]))),
                               (tr('β-тяж (E, B)'), STRAND, [], list(zip(numbers, [e for _, e in shares])))]
        self.ss_plot.x_axis, self.ss_plot.y_axis = tr('остаток'), tr('доля кадров')
        self.ss_plot.update()
        helix = sum(h for h, _ in shares) / len(shares)
        strand = sum(e for _, e in shares) / len(shares)
        self.ss_note.setText(tr('В среднем: спираль {:.0f} %, β-тяжи {:.0f} % остатков. Первый кадр: {}').format(
            100 * helix, 100 * strand, strings[0]))
        labels = [mp._label(self.residues[selection.residues(self.residues)[k][0]]) for k in keys]
        self.rows = [(label, f'{h:.2f}', f'{e:.2f}') for label, (h, e) in zip(labels, shares)]
        self.header, self.name = [tr('Остаток'), tr('спираль'), tr('β-тяж')], 'secondary.csv'
        return keys, strings

    def find_clusters(self):
        if len(self.alpha) < 3:
            return []
        self.clusters = mp.clusters(self.xyz, self.alpha, self.cutoff.value())
        total = len(self.frames)
        step = max(1, -(-total // 2000))
        counted = max(1, len(range(0, total, step)))
        rows = [(k + 1, len(members), f'{100 * len(members) / counted:.0f}', centre + 1)
                for k, (centre, members) in enumerate(self.clusters)]
        _fill(self.cluster_table, rows)
        self.rows, self.header, self.name = rows, [tr('Кластер'), tr('Кадров'), tr('Доля, %'),
                                                   tr('Центральный кадр')], 'clusters.csv'
        return self.clusters

    def show_cluster(self, row, column=0):
        if self.show_frame is not None and 0 <= row < len(self.clusters):
            self.show_frame(self.clusters[row][0])

    def save_csv(self, path=None):
        import csv

        if not self.rows:
            return None
        if path is None:
            path, _ = QFileDialog.getSaveFileName(self, tr('Сохранить таблицу'), self.name, 'CSV (*.csv)')
            if not path:
                return None
        with open(path, 'w', encoding='utf-8-sig', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(self.header)
            writer.writerows(self.rows)
        return path
