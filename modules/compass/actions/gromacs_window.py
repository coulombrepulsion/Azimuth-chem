"""«Расчёт → Молекулярная динамика (GROMACS)…» of Compass: a molecular dynamics run of GROMACS from the program.

§1 PURPOSE
    The request of the owner (2026-12-05): GROMACS worked with from Azimuth — its input files, the run, the result
    read, the trajectory into the steps drawer and, later, an MP4 of it; GROMACS installed by «Установить программы»
    (.tools/gromacs, with ffmpeg). The first system is a box of water (the chain checked on it: SPC/E at 300 K gives
    a density of 0.9996 g/cm³); 0.320.0 — a protein of a PDB file (pdb2gmx, Na⁺ and Cl⁻, the RMSD of its backbone;
    the PDB file chosen in the window); 0.321.0 — the molecule of the tab in water (GAFF2 of acpype with AmberTools,
    AM1-BCC charges for the charge given; the force field of the water and ions an AMBER one).
§2 ALGORITHM
    The window takes the settings (water model, force field, box, T, P, the lengths of the stages, the frames, the
    threads), writes the files of modules/sextant/gromacs_inputs.files into a new folder of FOLDER under the folder of
    the calculations and runs «sh run.sh» there with QProcess (gmx of install_tools.gromacs_program: its folder first
    in PATH). The lines «[azimuth] <stage>» of run.sh move the stage shown; the output goes into the log (the last
    LOG_LINES lines). At the end (code 0) the result of the folder (gromacs_results.folder_result) is summed up —
    the averages with block errors — and drawn: one quantity of md_energy.xvg against the time (a combo box chooses
    it); «Открыть траекторию» opens md_whole.xtc (its atoms from md_whole.gro beside) in Compass — the steps drawer
    plays it. «Остановить» kills the run (the folder stays). A folder of an earlier run is opened by «Открыть папку
    расчёта…»: its result read the same way.
§4 SPECIFICATION
    GromacsWindow(parent, gmx=None, open_trajectory=None, root=None, structure='', acpype=None, tab_molecule=None):
    system (QComboBox 'water' | 'protein' | 'molecule' — tab_molecule() gives it, charge its net charge), structure (the PDB file; set_structure(path)), margin, salt; settings() -> gromacs_inputs.Settings;
    start() -> folder | None; stop(); stage (QLabel), log (QPlainTextEdit), summary (QLabel), plot (SeriesPlot),
    quantity (QComboBox), process (QProcess | None), folder (Path | None), finished_code; show_folder(folder) -> bool;
    open_trajectory_of_run() -> bool. SeriesPlot: set_series(time, values, title). STAGE_NAMES, FOLDER.
§7 TESTS tests/gui/test_gromacs_window.py (a fake gmx that writes the files of a run; the xvg of a real one).
§8' ROBUSTNESS
    No gmx: said in the window, «Запустить» off (Windows: no build of GROMACS). A run that fails: its code and the
    last lines of the log said; a run already going: a second start refused. Wrong settings: the ValueError of
    validate said.
"""

import os
import time
from pathlib import Path

from PySide6.QtCore import QPointF, QProcess, QProcessEnvironment, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QPlainTextEdit, QSpinBox, QVBoxLayout, QWidget)

from azimuth.i18n import tr
from azimuth.ui import button, help_button, label

FOLDER = 'GROMACS'
LOG_LINES = 400
STAGE_NAMES = {'prepare': 'подготовка системы', 'em': 'минимизация энергии', 'nvt': 'NVT — температура',
               'npt': 'NPT — давление и плотность', 'md': 'рабочая МД', 'analysis': 'обработка результата',
               'done': 'готово', 'parameters': 'параметры GAFF2 (acpype, заряды AM1-BCC)'}
SYSTEM_NAMES = {'water': 'Ящик воды', 'protein': 'Белок из файла PDB в воде с NaCl',
                'molecule': 'Молекула вкладки в воде (GAFF2)'}
HELP = ('Классическая молекулярная динамика в GROMACS. Цепочка: ящик воды → минимизация энергии → NVT (термостат '
        'v-rescale доводит температуру) → NPT (баростат C-rescale доводит давление, устанавливается плотность) → '
        'рабочая МД. Средние берутся по рабочей МД, их погрешность — по блочным средним (5 блоков). Белок: '
        'топология — pdb2gmx (водороды файла заменяются своими, лиганды и вода кристалла отбрасываются), ящик — '
        'ромбододекаэдр, ионы Na⁺ и Cl⁻ нейтрализуют заряд и дают заданную концентрацию соли; при NVT и NPT белок '
        'удерживается на месте, траектория центрируется на нём, считается RMSD остова. Молекула вкладки: '
        'параметры GAFF2 даёт acpype (AmberTools: типы атомов antechamber, заряды AM1-BCC для заданного заряда '
        'молекулы); водороды должны быть на модели; вода и ионы — силового поля AMBER. GROMACS и acpype ставятся в '
        '«Секстант → Установить программы».')


class SeriesPlot(QWidget):
    """One quantity against the time: a line, the axes with the first and last values, the mean dashed."""

    def __init__(self):
        super().__init__()
        self.time, self.values, self.title = (), (), ''
        self.setMinimumSize(360, 170)

    def set_series(self, time_, values, title=''):
        self.time, self.values, self.title = tuple(time_), tuple(values), title
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        text = self.palette().windowText().color()
        if len(self.values) < 2:
            p.setPen(text)
            p.drawText(self.rect(), Qt.AlignCenter, tr('График появится после расчёта'))
            return
        left, right, top, bottom = 70, 12, 22, 26
        width, height = max(1, self.width() - left - right), max(1, self.height() - top - bottom)
        lo, hi = min(self.values), max(self.values)
        span = (hi - lo) or 1.0
        t0, t1 = self.time[0], self.time[-1]
        tspan = (t1 - t0) or 1.0

        def point(t, v):
            return QPointF(left + (t - t0) / tspan * width, top + (hi - v) / span * height)

        p.setPen(text)
        p.drawText(left, 0, width, top, Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.drawText(0, top - 8, left - 6, 16, Qt.AlignRight | Qt.AlignVCenter, f'{hi:.4g}')
        p.drawText(0, top + height - 8, left - 6, 16, Qt.AlignRight | Qt.AlignVCenter, f'{lo:.4g}')
        p.drawText(left, top + height + 4, width, 18, Qt.AlignLeft, f'{t0:g} {tr("пс")}')
        p.drawText(left, top + height + 4, width, 18, Qt.AlignRight, f'{t1:g} {tr("пс")}')
        frame = QColor(text)
        frame.setAlpha(90)
        p.setPen(QPen(frame, 1))
        p.drawRect(left, top, width, height)
        path = QPainterPath(point(self.time[0], self.values[0]))
        for t, v in zip(self.time[1:], self.values[1:]):
            path.lineTo(point(t, v))
        p.setPen(QPen(QColor('#6ea2f0'), 1.2))
        p.drawPath(path)
        mean = sum(self.values) / len(self.values)
        p.setPen(QPen(QColor('#ffb454'), 1.4, Qt.DashLine))
        p.drawLine(point(t0, mean), point(t1, mean))


class GromacsWindow(QDialog):
    def __init__(self, parent=None, gmx=None, open_trajectory=None, root=None, structure='', acpype=None,
                 tab_molecule=None):
        super().__init__(parent)
        from modules.sextant import gromacs_inputs as gi

        self.setWindowTitle(tr('Молекулярная динамика (GROMACS)'))
        self.gmx = Path(gmx) if gmx else None
        self.open_trajectory = open_trajectory
        self.acpype = Path(acpype) if acpype else None
        self.tab_molecule = tab_molecule
        self.root = Path(root) if root else None
        self.process, self.folder, self.series, self.finished_code = None, None, None, None
        self.curves, self.trajectory, self.structure = {}, None, ''
        self.started = 0.0
        self._lines = []
        lay = QVBoxLayout(self)
        head = QHBoxLayout()
        head.addWidget(label(tr('Система:'), 'title'))
        self.system = QComboBox()
        for key, name in SYSTEM_NAMES.items():
            self.system.addItem(tr(name), key)
        self.system.currentIndexChanged.connect(lambda *_: self.system_changed())
        head.addWidget(self.system, 1)
        head.addStretch(1)
        head.addWidget(help_button(tr(HELP)))
        lay.addLayout(head)
        protein = QHBoxLayout()
        self.structure_name = QLabel('—')
        self.structure_name.setWordWrap(True)
        self.structure_button = button(tr('Файл PDB…'), self.choose_structure)
        protein.addWidget(self.structure_button)
        protein.addWidget(self.structure_name, 1)
        lay.addLayout(protein)
        self.protein_row = (self.structure_button, self.structure_name)
        form = QFormLayout()
        self.water = QComboBox()
        for key, name in gi.WATERS.items():
            self.water.addItem(name, key)
        self.forcefield = QComboBox()
        for key, name in gi.FORCEFIELDS.items():
            self.forcefield.addItem(name, key)
        self.box = self._number(2 * gi.CUTOFF + 0.2, 12.0, 3.0, tr(' нм'), 1)
        self.temperature = self._number(1.0, 1000.0, 300.0, ' K', 1)
        self.pressure = self._number(0.01, 10000.0, 1.0, tr(' бар'), 2)
        self.equilibration = self._number(1.0, 10000.0, 20.0, tr(' пс'), 1)
        self.length = self._number(1.0, 1.0e6, 100.0, tr(' пс'), 1)
        self.frame = self._number(0.002, 1000.0, 1.0, tr(' пс'), 3)
        self.margin = self._number(0.7, 3.0, 1.0, tr(' нм'), 2)
        self.salt = self._number(0.0, 2.0, 0.15, tr(' моль/л'), 3)
        self.charge = QSpinBox()
        self.charge.setRange(-10, 10)
        self.threads = QSpinBox()
        self.threads.setRange(1, max(1, os.cpu_count() or 1))
        self.threads.setValue(min(7, max(1, (os.cpu_count() or 2) - 1)))
        for title, widget in ((tr('Модель воды'), self.water), (tr('Силовое поле'), self.forcefield),
                              (tr('Ребро ящика'), self.box),
                              (tr('Заряд молекулы'), self.charge),
                              (tr('От растворённого до края ящика'), self.margin), (tr('NaCl'), self.salt),
                              (tr('Температура'), self.temperature),
                              (tr('Давление'), self.pressure), (tr('Уравновешивание NVT и NPT, каждое'),
                                                                self.equilibration),
                              (tr('Рабочая МД'), self.length), (tr('Кадр траектории каждые'), self.frame),
                              (tr('Потоки'), self.threads)):
            form.addRow(title, widget)
        self.form = form
        lay.addLayout(form)
        buttons = QHBoxLayout()
        self.start_button = button(tr('Запустить'), self.start)
        self.stop_button = button(tr('Остановить'), self.stop)
        self.stop_button.setEnabled(False)
        self.trajectory_button = button(tr('Открыть траекторию'), self.open_trajectory_of_run)
        self.trajectory_button.setEnabled(False)
        for widget in (self.start_button, self.stop_button, self.trajectory_button,
                       button(tr('Открыть папку расчёта…'), self.choose_folder)):
            buttons.addWidget(widget)
        buttons.addStretch(1)
        lay.addLayout(buttons)
        self.stage = label('', 'subtitle')
        self.stage.setWordWrap(True)
        lay.addWidget(self.stage)
        self.summary = label('', '')
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.summary)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr('График:')))
        self.quantity = QComboBox()
        self.quantity.currentIndexChanged.connect(lambda *_: self.draw())
        row.addWidget(self.quantity, 1)
        lay.addLayout(row)
        self.plot = SeriesPlot()
        lay.addWidget(self.plot, 1)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(LOG_LINES)
        self.log.setMaximumHeight(140)
        lay.addWidget(self.log)
        if self.gmx is None:
            self.stage.setText(tr('GROMACS не найден. Установите его: «Секстант → Установить программы» '
                                  '(macOS и Linux; для Windows сборки GROMACS нет).'))
            self.start_button.setEnabled(False)
        else:
            self.stage.setText(tr('GROMACS: ') + str(self.gmx))
        if structure:
            self.set_structure(structure)
            self.system.setCurrentIndex(self.system.findData('protein'))
        self.system_changed()
        self.resize(720, 800)

    def system_changed(self):
        system = self.system.currentData()
        protein, molecule = system == 'protein', system == 'molecule'
        for widget in self.protein_row:
            widget.setVisible(protein)
        for widget, shown in ((self.box, system == 'water'), (self.margin, not system == 'water'),
                              (self.salt, not system == 'water'), (self.charge, molecule)):
            self.form.setRowVisible(widget, shown)
        if molecule and not str(self.forcefield.currentData()).startswith('amber'):  # GAFF2 is of AMBER
            self.forcefield.setCurrentIndex(self.forcefield.findData('amber99sb-ildn'))
            self.water.setCurrentIndex(self.water.findData('tip3p'))

    def choose_structure(self):
        path, _ = QFileDialog.getOpenFileName(self, tr('Белок — файл PDB'), str(Path(self.structure).parent)
                                              if self.structure else '', tr('PDB (*.pdb *.ent);;Все файлы (*)'))
        return self.set_structure(path) if path else False

    def set_structure(self, path):
        self.structure = str(path)
        self.structure_name.setText(Path(path).name)
        self.structure_name.setToolTip(str(path))
        return True

    @staticmethod
    def _number(lo, hi, value, suffix, decimals):
        box = QDoubleSpinBox()
        box.setRange(lo, hi)
        box.setDecimals(decimals)
        box.setValue(value)
        box.setSuffix(suffix)
        return box

    def settings(self):
        from modules.sextant import gromacs_inputs as gi

        molecule_pdb = ''
        if self.system.currentData() == 'molecule':
            from modules.compass.chemistry import formats

            molecule = self.tab_molecule() if self.tab_molecule else None
            if molecule is not None and molecule.atoms:
                molecule_pdb = formats.write_pdb(molecule, molecule.bonds or ())
        return gi.Settings(system=self.system.currentData(), structure=self.structure, molecule_pdb=molecule_pdb,
                           charge=self.charge.value(),
                           margin_nm=self.margin.value(), salt=self.salt.value(),
                           water=self.water.currentData(), forcefield=self.forcefield.currentData(),
                           box_nm=self.box.value(), temperature=self.temperature.value(),
                           pressure=self.pressure.value(), nvt_ps=self.equilibration.value(),
                           npt_ps=self.equilibration.value(), md_ps=self.length.value(),
                           frame_ps=self.frame.value(), threads=self.threads.value())

    def new_folder(self):
        from azimuth import project_folders

        base = self.root or project_folders.default_projects_root() / FOLDER
        stem = {'protein': Path(self.structure).stem if self.structure else 'protein',
                'molecule': 'molecule'}.get(self.system.currentData(), 'water')
        name = f'{stem}-' + time.strftime('%Y%m%d-%H%M%S')
        folder, k = base / name, 1
        while folder.exists():
            k += 1
            folder = base / f'{name}-{k}'
        folder.mkdir(parents=True)
        return folder

    def start(self):
        from modules.sextant import gromacs_inputs as gi

        if self.gmx is None:
            return None
        if self.process is not None:
            self.stage.setText(tr('Расчёт уже идёт.'))
            return None
        if self.system.currentData() == 'molecule' and self.acpype is None:
            self.stage.setText(tr('Нет acpype: параметры GAFF2 молекулы даёт он — «Секстант → Установить программы» '
                                  '(macOS и Linux).'))
            return None
        try:
            files = gi.files(self.settings(), self.gmx, self.acpype or 'acpype')  # wrong settings: said, no folder
            folder = self.new_folder()
            for name, text in files.items():
                (folder / name).write_text(text, encoding='utf-8')
        except (ValueError, OSError) as exc:
            self.stage.setText(tr('Не запущено: ') + str(exc))
            return None
        self.folder, self.series, self.finished_code = folder, None, None
        self._lines = []
        self.log.clear()
        self.summary.setText('')
        self.quantity.clear()
        self.plot.set_series((), ())
        self.trajectory_button.setEnabled(False)
        process = QProcess(self)
        process.setWorkingDirectory(str(folder))
        env = QProcessEnvironment.systemEnvironment()
        env.insert('PATH', str(self.gmx.parent) + os.pathsep + env.value('PATH', ''))
        process.setProcessEnvironment(env)
        process.setProcessChannelMode(QProcess.MergedChannels)
        process.readyReadStandardOutput.connect(self._read)
        process.finished.connect(self._finished)
        self.process = process
        self.started = time.monotonic()
        self.stage_shown = 'prepare'
        self._say_stage()
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        process.start('/bin/sh', ['run.sh'])
        return folder

    def _say_stage(self):
        from modules.sextant import gromacs_inputs as gi

        order = (('prepare',) + (('parameters',) if self.system.currentData() == 'molecule' else ()) + gi.STAGES
                 + ('analysis', 'done'))
        number = order.index(self.stage_shown)
        self.stage.setText(tr('Этап {} из {}: {}. Папка: {}').format(
            min(number + 1, len(order) - 1), len(order) - 1, tr(STAGE_NAMES[self.stage_shown]), self.folder))

    def _read(self):
        from modules.sextant import gromacs_inputs as gi

        if self.process is None:
            return
        text = bytes(self.process.readAllStandardOutput()).decode('utf-8', 'replace')
        for line in text.splitlines():
            stage = gi.stage_of(line)
            if stage:
                self.stage_shown = stage
                self._say_stage()
                continue
            if line.strip():
                self._lines.append(line)
                self.log.appendPlainText(line)
        del self._lines[:-LOG_LINES]

    def _finished(self, code, status=None):
        self._read()
        self.process = None
        self.finished_code = int(code)
        self.start_button.setEnabled(self.gmx is not None)
        self.stop_button.setEnabled(False)
        minutes = (time.monotonic() - self.started) / 60.0
        if code != 0:
            tail = ' '.join(self._lines[-3:])[-400:]
            self.stage.setText(tr('GROMACS остановился с кодом {} ({:.1f} мин): {}').format(code, minutes, tail))
            return
        self.show_folder(self.folder)
        self.stage.setText(tr('Готово за {:.1f} мин. Папка: {}').format(minutes, self.folder))

    def stop(self):
        if self.process is not None:
            self.process.kill()
            self.process.waitForFinished(5000)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, tr('Папка расчёта GROMACS'), str(self.folder or ''))
        return self.show_folder(Path(folder)) if folder else False

    def show_folder(self, folder):
        """The result of a run folder: the averages and the plot; the trajectory button if one is there."""
        from modules.sextant import gromacs_results as gr

        try:
            series, trajectory = gr.folder_result(folder)
            rmsd = gr.rmsd(folder)
        except (ValueError, OSError) as exc:
            self.summary.setText(tr('Результат не прочитан: ') + str(exc))
            return False
        self.folder, self.series, self.trajectory = Path(folder), series, trajectory
        self.trajectory_button.setEnabled(trajectory is not None and self.open_trajectory is not None)
        self.quantity.blockSignals(True)
        self.quantity.clear()
        self.curves = {}
        if series is None:
            self.summary.setText(tr('В папке нет md_energy.xvg — расчёт не закончен.'))
        else:
            said = gr.lines(series) + (gr.lines(rmsd)[1:] if rmsd is not None else [])
            self.summary.setText('\n'.join(said))
            for found in (series, rmsd):
                for name in (found.columns if found is not None else ()):
                    self.curves[name] = found
                    self.quantity.addItem(tr(gr.NAMES.get(name, name)), name)
            index = self.quantity.findData('Density')
            self.quantity.setCurrentIndex(max(0, index))
        self.quantity.blockSignals(False)
        self.draw()
        return series is not None

    def draw(self):
        name = self.quantity.currentData()
        found = self.curves.get(name)
        if found is None:
            self.plot.set_series((), ())
            return
        values = found.columns[name]
        unit = found.units.get(name, '')
        if name == 'Density':
            values, unit = tuple(v / 1000.0 for v in values), tr('г/см³')
        self.plot.set_series(found.time, values, f'{self.quantity.currentText()}, {unit}'.rstrip(', '))

    def open_trajectory_of_run(self):
        if self.trajectory is None or self.open_trajectory is None:
            return False
        self.open_trajectory(str(self.trajectory))
        return True

    def closeEvent(self, event):
        if self.process is not None:  # the run would outlive its window: stopped
            self.stop()
        super().closeEvent(event)


class GromacsTool:
    """A part of the window of its own: it reaches the window only through the names of PORT."""

    PORT = ('molecule', 'opening_tool')

    def __init__(self, window):
        from azimuth.window_port import WindowPort

        self.w = WindowPort(window, self.PORT)
        self.window = None

    def open_window(self):
        from modules.sextant import install_tools

        if self.window is None:
            self.window = GromacsWindow(self.w.widget, install_tools.gromacs_program(),
                                        self.w.opening_tool.open_path, acpype=install_tools.acpype_program(),
                                        tab_molecule=self.tab_molecule)
        self.window.show()
        self.window.raise_()
        return self.window

    def tab_molecule(self):
        """The structure of the tab at the moment the run starts."""
        return self.w.molecule
