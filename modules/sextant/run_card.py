"""The card «Запуск расчёта» of Sextant under the molecule: where the calculation runs (this computer or a server),
the start and the stop, the job window. A method of SextantWorkspace (self is the window).

Split off modules/sextant/calculation_page.py (0.315.1 — the split of large files).
"""

import os
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)
from modules.sextant import remote
from modules.sextant.run_actions import PLACES
from modules.sextant.job_window import JobWindow
from azimuth import quill
from azimuth.ui import ElideLabel, button, icon_button, label
from azimuth.i18n import tr


def run_card(self, box):
    """The launch under the molecule (in the card of the molecule, below a thin rule)."""
    # where the calculation runs — this computer or a server (two switches with icons)
    row = QHBoxLayout()
    row.setSpacing(0)
    self.where_group = QButtonGroup(self)
    self.where_group.setExclusive(True)
    self.where_buttons = {}
    from azimuth.ui import SegmentButton

    row.setSpacing(6)
    for key, title, glyph, tip in (
        ('local', tr('Этот компьютер'), 'computer', tr('Считать на этом компьютере')),
        ('server', tr('Сервер'), 'server', tr('Считать на сервере (кластере) — профиль: «Сервер…»')),
    ):
        item = SegmentButton(title, glyph, tip)  # the chosen one unfolds its name smoothly
        item.clicked.connect(lambda checked=False, key=key: self.run_tool.set_where(key))
        self.where_group.addButton(item)
        self.where_buttons[key] = item
        row.addWidget(item)
    # one row — where to calculate, the program and its tick (was two rows)
    where_row = row
    self.where = 'server' if self.preferences.value(remote.WHERE_KEY, 'local') == 'server' else 'local'
    self.where_buttons[self.where].setChecked(True)
    self.run_tool.fold_where()
    self.job_timer = QTimer(self)
    self.job_timer.setInterval(1000)
    self.job_timer.timeout.connect(self.run_tool.poll_job)
    row = where_row
    row.addSpacing(10)
    # the mark of the program, its name and a tick when it is found; the path only in the tooltip
    self.program_badge = QLabel()
    self.program_badge.setFixedSize(22, 22)
    row.addWidget(self.program_badge)
    self.program_path = ElideLabel('', 'subtitle')
    row.addWidget(self.program_path, 1)
    self.program_found = QLabel('✓')
    self.program_found.setStyleSheet('color: #2e9e5b; font-weight: 700; font-size: 15px;')
    self.program_found.hide()
    row.addWidget(self.program_found)
    self.choose_program_button = icon_button(tr('Указать…'), self.run_tool.choose_program, 'file-open')
    row.addWidget(self.choose_program_button)
    self.server_button = icon_button(tr('Сервер…'), self.run_tool.edit_server, 'gear')  # the profile
    self.server_button.hide()
    row.addWidget(self.server_button)
    # the files of the server and of this computer side by side (server_browser.py)
    self.server_files_button = icon_button(tr('Файлы на сервере'), self.run_tool.open_server_files, 'server-files')
    self.server_files_button.hide()
    row.addWidget(self.server_files_button)
    # does the server answer now — a tick or a cross next to the button
    self.check_server_button = icon_button(tr('Проверить подключение к серверу'), self.run_tool.check_server, 'ping')
    self.check_server_button.hide()
    row.addWidget(self.check_server_button)
    from azimuth.controls import Spinner

    self.server_spinner = Spinner(16)  # while it logs in — no window, only this
    row.addWidget(self.server_spinner)
    self.server_mark = QLabel()
    self.server_mark.hide()
    row.addWidget(self.server_mark)
    box.addLayout(row)
    # the program is not found — Quill with a torch next to what to do
    self.program_missing = QWidget()
    missing = QHBoxLayout(self.program_missing)
    missing.setContentsMargins(0, 0, 0, 0)
    missing.setSpacing(10)
    self.program_missing_picture = QLabel()
    self.program_missing_picture.setProperty('quill', True)  # hides the hub's scales
    picture = quill.pixmap('program-missing', 72)
    if not picture.isNull():
        self.program_missing_picture.setPixmap(picture)
    missing.addWidget(self.program_missing_picture, 0, Qt.AlignmentFlag.AlignTop)
    self.program_missing_text = label('', 'subtitle')
    missing.addWidget(self.program_missing_text, 1)
    # xtb, CREST and MOPAC come from conda-forge — installed into the folder of the program at one click
    self.install_missing_button = icon_button(tr('Установить в папку программы…'),
                                              lambda: self.run_tool.install_tools_dialog((self.program_kind(),)), 'download')
    self.install_missing_button.hide()
    missing.addWidget(self.install_missing_button, 0, Qt.AlignmentFlag.AlignTop)
    self.program_missing.hide()
    box.addWidget(self.program_missing)
    # the note on the calculation programs is gone (it is in the manual and next to a program not found)
    row = QHBoxLayout()
    row.setSpacing(8)
    self.run_button = button(tr('Запустить расчёт'), self.run_tool.run_calculation, True)
    # the progress, the log, «Остановить» and «Папка расчёта» live in the window of the calculation
    for place in PLACES:  # a window for the calculation of each place
        with self.at_place(place):
            self.job_window = JobWindow(self)
            self.job_window.place = place
            self.job = None
    self.output_window = None
    self.run_time = label('', 'subtitle')  # only the time next to the button; the rest in the tooltip
    self.run_time.hide()
    self.job_window_button = icon_button(tr('Окно расчёта'), self.show_job_window, 'forward')
    self.job_window_button.hide()
    # 0.249.5: no «Папка для расчётов…» here (the owner: «не запускается, ее можно убрать и оставить Папка расчета») —
    # where the calculations go is chosen in «Настройки → Расчёты»; «Папка расчёта» of the calculation shown stands in
    # job_controls_slot with «Остановить» and «Вывод программы» (JobWindow.place_controls)
    self.job_controls_slot = QWidget()
    controls = QHBoxLayout(self.job_controls_slot)
    controls.setContentsMargins(0, 0, 0, 0)
    controls.setSpacing(8)
    self.job_controls_slot.hide()  # until a calculation's card is docked
    if os.name == 'nt':  # Open MPI is not for Windows; ORCA needs Microsoft MPI
        # installed at one click from conda-forge (msmpi: mpiexec.exe, smpd.exe), as Open MPI elsewhere
        self.mpi_button = icon_button(tr('Установить MS-MPI…'), lambda: self.run_tool.install_tools_dialog(('openmpi',)),
                                      'download')
    else:
        self.mpi_button = icon_button(tr('Установить Open MPI…'), lambda: self.run_tool.install_tools_dialog(('openmpi',)), 'download')
    self.mpi_button.hide()
    self.install_job = None
    self.install_timer = QTimer(self)
    self.install_timer.setInterval(500)
    self.install_timer.timeout.connect(self.run_tool.poll_install)
    row.addWidget(self.run_button)
    from azimuth.controls import Spinner

    self.run_spinner = Spinner(18)  # logging in to the server before a calculation — no waiting window
    row.addWidget(self.run_spinner)
    row.addWidget(self.run_time)
    row.addWidget(self.job_controls_slot)
    row.addStretch()
    row.addWidget(self.mpi_button)
    box.addLayout(row)
    # the calculation as a card in the place of the input file (added to the right column below)
    self.job_slot = QWidget()
    slot = QVBoxLayout(self.job_slot)
    slot.setContentsMargins(0, 0, 0, 0)
    slot.setSpacing(0)
    self.job_slot.hide()
    # _job_shown, job_panel_open (False after «Входной файл»: the file is shown) — of each place, see _PerPlace
    self.stack.currentChanged.connect(lambda *_: self.job_follow())
    return box
