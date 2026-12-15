"""InstallTool: «Установить программы для расчёта» (and, 0.357.0, the bin of a program Azimuth installed: removed by the
same script, install_tools --remove) —
the question of Quill, the installation of Open MPI (MS-MPI), xtb, CREST and MOPAC from conda-forge into the folder of
the program as a job of its own, shown in the window of the calculation of this computer, and its end. Was a part of
RunTool; RunTool keeps the same methods, which hand the call over here.
"""

import os
import sys

from azimuth import quill
from azimuth.i18n import tr
from modules.sextant import runner


NAMES = {'openmpi': 'MS-MPI' if os.name == 'nt' else 'Open MPI 4.1', 'xtb': 'xtb', 'crest': 'CREST', 'mopac': 'MOPAC',
         'qe': 'Quantum ESPRESSO', 'nwchem': 'NWChem', 'psi4': 'Psi4', 'cp2k': 'CP2K', 'pyscf': 'PySCF',
         'dftbplus': 'DFTB+', 'sparrow': 'SCINE Sparrow', 'veloxchem': 'VeloxChem', 'gpaw': 'GPAW', 'siesta': 'SIESTA', 'gxtb': 'g-xTB',
         'aimnet2': 'AIMNet2', 'mace': 'MACE', 'critic2': 'critic2'}


def size_note(package):
    """The approximate size of a large package (download, then on disk), or '' — measured 2026-11-24 on the owner's Mac
    (osx-arm64, conda-meta of .tools/qe, .tools/nwchem, .tools/psi4 and du); ASSUMPTION: about the same on Linux.
    CP2K (Homebrew on a Mac) was not measured."""
    if package == 'qe' and os.name == 'nt':  # the build of MSYS2 (qe_windows): the mirror, 2026-11-26 — 15 packages
        return tr('≈ 90 МБ загрузки, ≈ 140 МБ на диске')
    if package == 'cp2k' and os.name == 'nt':  # the build of MSYS2: the owner's laptop, 2026-11-28 (du: 279 МБ)
        return tr('≈ 390 МБ загрузки, ≈ 280 МБ на диске')
    return {
        'qe': tr('≈ 280 МБ загрузки, ≈ 900 МБ на диске'),
        'nwchem': tr('≈ 140 МБ загрузки, ≈ 650 МБ на диске'),
        'psi4': tr('≈ 220 МБ загрузки, ≈ 1,1 ГБ на диске'),
        'dftbplus': tr('≈ 210 МБ на диске'),
        'sparrow': tr('≈ 510 МБ на диске'),
        'veloxchem': tr('≈ 790 МБ на диске'),
        'gpaw': tr('≈ 650 МБ на диске'),
        'siesta': tr('≈ 500 МБ на диске'),
        'gxtb': tr('≈ 40 МБ загрузки'),
        'aimnet2': tr('≈ 1 ГБ на диске'),
        'mace': tr('≈ 1,5 ГБ на диске'),
        'critic2': tr('≈ 30 МБ загрузки; на Mac — сборка, несколько минут'),  # PyTorch for the processor with its Python, aimnet and three weights  # the archives of g-xTB v2.0.1 (36–45 MB)  # .tools/siesta with Python, NumPy and the psml (linux-aarch64, 2026-12-08)  # .tools/gpaw with its Python and gpaw-data (linux-aarch64, 2026-12-07)  # .tools/veloxchem with its Python, the owner's Mac, 2026-12-07  # .tools/sparrow with its Python, the owner's Mac, 2026-12-07  # .tools/dftbplus with its sets, the owner's Mac, 2026-12-07
    }.get(package, '')


# the tabs of the choice (0.374.2, the owner: «Слишком много программ, окно очень высокое … разбить по вкладкам»):
# (title, packages) — a program not named goes to the first tab
TABS = (('Быстрые методы', ('xtb', 'crest', 'gxtb', 'mopac', 'dftbplus', 'sparrow', 'aimnet2')),
        ('DFT и ab initio', ('orca', 'gamess', 'psi4', 'pyscf', 'nwchem', 'veloxchem', 'openmpi')),
        ('Кристаллы', ('qe', 'cp2k', 'gpaw', 'siesta', 'mace', 'critic2')))


def tab_of(package):
    """The index of the tab of a program in TABS."""
    return next((k for k, (_, names) in enumerate(TABS) if package in names), 0)


SMALL = ('openmpi', 'xtb', 'crest', 'mopac')  # the shared .tools/calc: together ≈ 26 МБ of download, ≈ 72 МБ on disk
DEFAULT = ('xtb', 'mopac')  # ticked by the menu when not found; the rest only when asked
# ORCA is not on conda-forge: its licence lets it be downloaded only from the forum of its authors, after a registration
ORCA_SITE = 'https://orcaforum.kofo.mpg.de/'
# GAMESS (US) (0.374.2): free after a registration at Iowa State — the page of its download (headless_install too)
GAMESS_SITE = 'https://www.msg.chem.iastate.edu/gamess/download.html'


def about(package, prefix):
    """What the «?» of a program in the choice says: what it is for and where it comes from (once the note under all
    of them, read by no one at the program it was about)."""
    conda = tr('С conda-forge в папку программы ({}).').format(prefix)
    text = {
        'openmpi': tr('Запуск расчёта на нескольких ядрах (ORCA, xtb, Quantum ESPRESSO).'),
        'xtb': tr('Полуэмпирические методы GFN-xTB: быстрые оптимизация, частоты, энергии больших молекул.'),
        'crest': tr('Поиск конформеров и таутомеров на основе xtb. Для Windows сборки нет.'),
        'mopac': tr('Полуэмпирические методы PM6 и PM7.'),
        'qe': tr('Кристаллы: плоские волны и псевдопотенциалы, зоны, плотность состояний, фононы.'),
        'nwchem': tr('Молекулы и кристаллы: DFT, связанные кластеры, плоские волны.'),
        'psi4': tr('Молекулы: Хартри–Фок, DFT, MP2, связанные кластеры, SAPT.'),
        'pyscf': tr('Молекулы: Хартри–Фок, DFT, MP2, CCSD(T), CASSCF и NEVPT2, TD-DFT — библиотека Python; расчёт '
                    'идёт скриптом, который пишет Секстант. Работает на macOS, Linux и Windows.'),
        'cp2k': tr('Кристаллы и большие системы в точке Γ: DFT с гауссовыми базисами и GFN1-xTB.'),
        'veloxchem': tr('Молекулы: Хартри–Фок и DFT, оптимизация, частоты с ИК, TD-DFT со спектрами UV-Vis и ЭКД — '
                        'библиотека Python; расчёт идёт скриптом, который пишет Секстант. Работает на macOS, Linux и '
                        'Windows.'),
        'siesta': tr('Молекулы: DFT (PBE) с псевдопотенциалами PseudoDojo и численными атомными орбиталями SZP и DZP; '
                     'оптимизация, частоты с ИК, заряды Хиршфельда. Расчёт идёт скриптом, который пишет Секстант. Для '
                     'Windows сборки нет.'),
        'gxtb': tr('Молекулы: g-xTB (Гримме, 2025) — полуэмпирический метод нового поколения, заметно точнее GFN2-xTB '
                   'по энергиям реакций, барьерам и геометриям при той же скорости; элементы H–Lr. Предварительная '
                   'версия авторов (изменённый xtb 6.7.1, xtb --gxtb), без растворителя. Готовые программы с GitHub '
                   '(grimme-lab/g-xtb) для macOS, Linux x86_64 и Windows, в папку .tools/gxtb. В «Быстром расчёте '
                   'xtb» Компаса — подменю «g-xTB».'),
        'critic2': tr('Кристаллы: топология электронной плотности кристалла по Бейдеру (critic2, Отеро-де-ла-Роса) — '
                      'критические точки связей, колец и клеток, плотность и её лапласиан в них — по кубам задачи '
                      '«Заряды Бейдера» Quantum ESPRESSO. Готовые программы с GitHub для Linux x86_64 и Windows; на '
                      'macOS critic2 собирается из исходников компиляторами conda-forge. Папка .tools/critic2.'),
        'mace': tr('Кристаллы: универсальный нейросетевой потенциал MACE-MP-0 (Батаия и др., 2023), обученный на '
                   'расчётах PBE базы Materials Project, — энергия, силы и напряжения кристалла за доли секунды: '
                   'уравнение состояния, фононы, молекулярная динамика. Модель «small» (33 МБ) и Phonopy ставятся '
                   'вместе с ним.'),
        'aimnet2': tr('Молекулы: нейросетевой потенциал AIMNet2 (Исаев и др., 2025), обученный на DFT ωB97M-D3 и '
                      'B97-3c, — энергия, оптимизация и частоты с ИК органической молекулы за секунды с точностью, '
                      'близкой к DFT; элементы H, B, C, N, O, F, Si, P, S, Cl, As, Se, Br, I, ионы и радикалы. '
                      'PyTorch для процессора; расчёт идёт скриптом, который пишет Секстант.'),
        'gpaw': tr('Молекулы: DFT с проекционными присоединёнными волнами (PAW) — атомные орбитали, сетка или '
                   'плоские волны; оптимизация, частоты с ИК, заряды Хиршфельда. Библиотека Python (ASE); расчёт идёт '
                   'скриптом, который пишет Секстант. Для Windows сборки нет.'),
        'sparrow': tr('Молекулы: полуэмпирические методы PM6, AM1, RM1, PM3, MNDO и DFTB; оптимизация, частоты с ИК и '
                      'спектр UV-Vis (NDDO-CIS, TD-DFTB) за секунды. Для Windows сборки нет.'),
        'dftbplus': tr('Молекулы: DFTB3 и DFTB2 (сильная связь) — секунды на оптимизацию и частоты органической '
                       'молекулы. Ставится с наборами параметров 3ob и mio (CC-BY-SA 4.0 — их статьи надо цитировать). '
                       'Для Windows сборки нет.'),
        'gamess': tr('GAMESS (US) не скачивается отсюда: её выдают после бесплатной регистрации на сайте группы '
                     'Гордона (Университет штата Айова), и раздавать её нельзя. Для Windows там есть готовая программа; '
                     'для macOS — исходники: скачайте и распакуйте их, затем нажмите «Собрать из папки…» — Азимут '
                     'соберёт GAMESS в папку .tools/gamess (около получаса). Секстант ищет rungms (rungms.bat) в '
                     'обычных папках; иначе укажите его кнопкой «Указать…».'),
        'orca': tr('ORCA не ставится отсюда: её лицензия разрешает скачивать программу только с форума авторов, '
                   'после регистрации (для учёбы и науки бесплатно). Скачайте архив для своей системы, распакуйте '
                   'его в домашнюю папку или в «Программы» — Секстант найдёт ORCA сам; иначе укажите файл orca '
                   'кнопкой «Указать…».'),
    }[package]
    if package in ('qe', 'nwchem', 'psi4', 'cp2k', 'pyscf', 'dftbplus', 'sparrow', 'veloxchem', 'gpaw', 'siesta',
                   'aimnet2', 'mace'):
        where = {'qe': '.tools/qe', 'nwchem': '.tools/nwchem', 'psi4': '.tools/psi4', 'cp2k': '.tools/cp2k',
                 'pyscf': '.tools/pyscf', 'dftbplus': '.tools/dftbplus', 'sparrow': '.tools/sparrow',
                 'veloxchem': '.tools/veloxchem', 'gpaw': '.tools/gpaw',
                 'siesta': '.tools/siesta', 'aimnet2': '.tools/aimnet2', 'mace': '.tools/mace'}[package]
        if package == 'cp2k' and sys.platform == 'darwin':
            source = tr('На Mac — через Homebrew (brew install cp2k); если Homebrew нет, сначала установите его с '
                        'brew.sh.')
        elif os.name == 'nt' and package in ('qe', 'cp2k'):
            source = tr('Для Windows — сборка из репозитория MSYS2 (без MPI: процессы становятся потоками OpenMP), '
                        'в папку {}.').format(where)
        else:
            source = tr('С conda-forge в отдельную папку {}.').format(where)
        return text + ' ' + source
    if package in ('orca', 'gamess', 'gxtb', 'critic2'):
        return text
    # the small ones: their size together (the note under the list once said it)
    return text + ' ' + conda + ' ' + tr('xtb, MOPAC, CREST и MPI вместе — около 30 МБ загрузки и 75 МБ на диске; '
                                         'первая установка ещё скачивает менеджер пакетов micromamba (7 МБ). Права '
                                         'администратора не нужны, настройки терминала не меняются.')


def _megabytes(folder):
    """The size of a folder in MB (rounded), 0 when it cannot be read."""
    total = 0
    for path in __import__('pathlib').Path(folder).rglob('*'):
        try:
            if path.is_file() and not path.is_symlink():
                total += path.stat().st_size
        except OSError:
            continue
    return round(total / 1e6)


class InstallTool:
    PORT = (
        'at_place',
        'error',
        'folder_button',
        'input_tool',
        'install_job',
        'install_timer',
        'job_window',
        'job_window_button',
        'mpi_button',
        'notify',
        'run_tool',
        'set_run_status',
        'show_job_window',
        'stop_button',
    )

    def __init__(self, window):
        from azimuth.window_port import WindowPort

        self.w = WindowPort(window, self.PORT)
        self.last = None  # the installation that ended last: «Вывод программы» shows its log after it

    def offered(self):
        """What «Установить программы для расчёта…» offers — [(package, name, found path or None)]: MPI, xtb, CREST (not
        on Windows: no build there), MOPAC; found — where the program is already (on this computer, in PATH or the usual
        folders)."""
        names = NAMES
        found = {'openmpi': runner.find_mpirun()}
        for kind in ('xtb', 'crest', 'mopac'):
            found[kind] = runner.find_program(kind, self.w.run_tool.configured_program(kind))
        from modules.sextant import install_tools

        # Quantum ESPRESSO on Windows — the native build of MSYS2 (modules/sextant/qe_windows.py)
        packages = ('openmpi', 'xtb', 'mopac', 'qe') if os.name == 'nt' else ('openmpi', 'xtb', 'crest', 'mopac', 'qe')
        found['qe'] = install_tools.qe_program()
        if os.name != 'nt':
            packages += ('nwchem',)  # its own prefix and MPI, as Quantum ESPRESSO
            found['nwchem'] = runner.find_program('nwchem', self.w.run_tool.configured_program('nwchem'))
        packages += ('psi4',)  # its own prefix and Python; Windows too since 0.361.0 (conda-forge win-64, 1.11)
        found['psi4'] = install_tools.psi4_program() or runner.find_program('psi4', self.w.run_tool.configured_program('psi4'))
        packages += ('pyscf',)  # its own prefix and Python, every system (0.359.0)
        found['pyscf'] = install_tools.pyscf_program() or runner.find_program('pyscf', self.w.run_tool.configured_program('pyscf'))
        packages += ('veloxchem',)  # its own prefix and Python, every system (0.363.0)
        found['veloxchem'] = install_tools.veloxchem_program() or runner.find_program(
            'veloxchem', self.w.run_tool.configured_program('veloxchem'))
        if os.name != 'nt':  # DFTB+ and its parameter sets (0.360.0): no build for Windows
            packages += ('dftbplus',)
            found['dftbplus'] = install_tools.dftb_program() or runner.find_program(
                'dftbplus', self.w.run_tool.configured_program('dftbplus'))
            packages += ('sparrow',)  # SCINE Sparrow (0.362.0): no build for Windows either
            found['sparrow'] = install_tools.sparrow_program() or runner.find_program(
                'sparrow', self.w.run_tool.configured_program('sparrow'))
            packages += ('gpaw',)  # GPAW (0.366.0): no build for Windows
            found['gpaw'] = install_tools.gpaw_program() or runner.find_program(
                'gpaw', self.w.run_tool.configured_program('gpaw'))
            packages += ('siesta',)  # SIESTA (0.367.0): no build for Windows
            found['siesta'] = install_tools.siesta_program() or runner.find_program(
                'siesta', self.w.run_tool.configured_program('siesta'))
        if install_tools.cp2k_installable():  # Linux (conda-forge), a Mac (Homebrew), Windows (MSYS2)
            packages += ('cp2k',)
            found['cp2k'] = install_tools.cp2k_program()
        packages += ('mace',)  # MACE (0.377.0): PyTorch of conda-forge on every system
        found['mace'] = install_tools.mace_program()
        packages += ('aimnet2',)  # AIMNet2 (0.371.0): PyTorch of conda-forge on every system
        found['aimnet2'] = install_tools.aimnet2_program() or runner.find_program(
            'aimnet2', self.w.run_tool.configured_program('aimnet2'))
        if install_tools.gxtb_file() is not None:  # g-xTB (0.370.0): macOS, Linux x86_64, Windows
            packages += ('gxtb',)
            found['gxtb'] = install_tools.gxtb_program()
        if install_tools.critic2_installable():  # critic2 (0.373.0): GitHub, or built here (macOS)
            packages += ('critic2',)
            found['critic2'] = install_tools.critic2_program()
        return [(p, names[p], found.get(p)) for p in packages]

    def choose_packages(self, chosen=None):
        """The dialog of the menu: a tick for each program offered — xtb and MOPAC ticked when not found yet (DEFAULT),
        the large ones with their size (size_note); the path of the one found in its tip and «уже есть». chosen — the packages ticked without the dialog (the tests). Returns the
        packages to install, or None (cancelled, nothing ticked)."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QLabel, QPushButton, QTabWidget,
                                       QVBoxLayout, QWidget)

        from modules.sextant import gamess_build, install_tools

        offered = self.offered()
        box = QDialog(self.w.widget)
        box.setWindowTitle(tr('Программы для расчёта'))
        layout = QVBoxLayout(box)
        head = QLabel(tr('Что установить?'))
        head.setObjectName('cardtitle')
        layout.addWidget(head)
        # the programs by tabs (TABS): fast methods, DFT and ab initio of molecules, crystals
        self.choice_tabs = QTabWidget()
        pages = []
        for title, names in TABS:
            page = QWidget()
            column = QVBoxLayout(page)
            column.setContentsMargins(8, 10, 8, 8)
            pages.append((page, column, names))
        layout.addWidget(self.choice_tabs, 1)
        ticks = {}
        prefix = install_tools.prefix(install_tools.default_root())
        self.helps = {}
        self.remove_buttons = {}
        for package, name, found in offered:
            size = size_note(package)
            tick = QCheckBox(name + (' — ' + tr('уже есть') if found else (' — ' + size if size else '')))
            tick.setChecked(found is None and package in DEFAULT)  # xtb and MOPAC; the rest only when asked
            tick.setToolTip(str(found) if found else tr('Не найдена на этом компьютере'))
            ticks[package] = tick
            pages[tab_of(package)][1].addLayout(self._row(tick, about(package, prefix), package,
                                                          self._remove_button(package, found, box)))
        # ORCA: no tick — a link to the site of its authors (the user downloads it himself)
        orca = runner.find_program('orca', self.w.run_tool.configured_program('orca'))
        label = QLabel('ORCA — ' + (tr('уже есть') if orca else tr('скачивается с сайта авторов')))
        label.setToolTip(str(orca) if orca else ORCA_SITE)
        self.orca_site = QPushButton(tr('Открыть сайт ORCA'))
        self.orca_site.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(ORCA_SITE)))
        pages[tab_of('orca')][1].addLayout(self._row(label, about('orca', prefix), 'orca', self.orca_site))
        # GAMESS (0.374.2): the same — a link to the page of its download, after a registration
        gamess = runner.find_program('gamess', self.w.run_tool.configured_program('gamess'))
        label = QLabel('GAMESS (US) — ' + (tr('уже есть') if gamess else tr('скачивается с сайта авторов')))
        label.setToolTip(str(gamess) if gamess else GAMESS_SITE)
        self.gamess_site = QPushButton(tr('Открыть сайт GAMESS'))
        self.gamess_site.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(GAMESS_SITE)))
        self.gamess_build = None
        if gamess_build.buildable():  # macOS: built here from the sources the user downloaded
            self.gamess_build = QPushButton(tr('Собрать из папки…'))
            self.gamess_build.setToolTip(tr('Собрать GAMESS из исходников, скачанных с сайта (около получаса)'))
            self.gamess_build.clicked.connect(lambda: self.build_gamess(box=box))
        pages[tab_of('gamess')][1].addLayout(self._row(label, about('gamess', prefix), 'gamess',
                                                       (self.gamess_site, self.gamess_build)))
        for (page, column, _), (title, _) in zip(pages, TABS):
            column.addStretch(1)
            self.choice_tabs.addTab(page, tr(title))
        note = QLabel(tr('Нужен интернет; права администратора не нужны. О каждой программе — «?».'))
        note.setWordWrap(True)
        note.setObjectName('subtitle')
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(tr('Установить'))
        buttons.accepted.connect(box.accept)
        buttons.rejected.connect(box.reject)
        layout.addWidget(buttons)
        self.choice_box = box  # the tests look at it
        if chosen is not None:
            for package, tick in ticks.items():
                tick.setChecked(package in chosen)
        elif box.exec() != QDialog.DialogCode.Accepted:
            return None
        packages = tuple(p for p, tick in ticks.items() if tick.isChecked())
        return packages or None

    def _remove_button(self, package, found, box):
        """The bin of a program (0.357.0, the owner: «кнопку удалить в виде иконки, чтоб ненужные программы там же и
        удалять с компьютера»): on for what Azimuth installed into its .tools; off, with the reason, for a program of
        the computer (Homebrew, the user's conda); none when the program is not there."""
        from PySide6.QtWidgets import QPushButton

        from azimuth.icons import iconify
        from modules.sextant import install_tools

        if found is None and install_tools.installed_here(package) is None:
            return None
        where = install_tools.installed_here(package)
        button = iconify(QPushButton(), 'delete', tr('Удалить {} с компьютера').format(NAMES[package]))
        if where is None:
            button.setEnabled(False)
            button.setToolTip(tr('{} установлена не Азимутом ({}) — удалите её там, откуда ставили').format(
                NAMES[package], found))
        else:
            button.setToolTip(tr('Удалить {} с компьютера — папка {}').format(NAMES[package], where))
            button.clicked.connect(lambda: self.remove_program(package, box=box))
        self.remove_buttons[package] = button
        return button

    def remove_program(self, package, box=None, confirm=True):
        """The question (what goes and how much room it frees), then the removal as a job of the window of this
        computer, as an installation (install_tools.remove); the choice closes."""
        from PySide6.QtWidgets import QMessageBox

        from modules.sextant import install_tools

        where = install_tools.installed_here(package)
        if where is None:
            return None
        name = NAMES[package]
        if package in install_tools.SHARED_NAMES:
            detail = tr('Пакет {} будет удалён из папки {} (менеджером пакетов); остальные программы этой папки '
                        'останутся.').format(name, where)
        else:
            detail = tr('Папка {} будет удалена целиком (≈ {} МБ).').format(where, _megabytes(where))
        if confirm:
            answer = quill.question(self.w.widget, tr('Удаление программы'),
                                    tr('Удалить {} с компьютера?').format(name) + '\n' + detail + ' ' +
                                    tr('Поставить её снова можно здесь же.'),
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                    QMessageBox.StandardButton.No, 'delete')
            if answer != QMessageBox.StandardButton.Yes:
                return None
        if box is not None:
            box.reject()
        with self.w.at_place('local'):
            return self._start_install((package,), remove=True)

    def _row(self, widget, text, package, extra=None):
        """A line of the choice: the tick (or the label of ORCA) and its «?» of the program (azimuth.ui_windows)."""
        from PySide6.QtWidgets import QHBoxLayout

        from azimuth.ui_windows import help_button

        row = QHBoxLayout()
        row.addWidget(widget, 1)
        for button in (extra if isinstance(extra, tuple) else (extra,)):
            if button is not None:
                row.addWidget(button)
        ask = help_button(text, tr('О программе {}').format(package))
        self.helps[package] = ask
        row.addWidget(ask)
        return row

    def install_tools_dialog(self, packages=None, chosen=None):
        """packages — what a button of Sextant installs (its question first); None — the menu: the choice of the
        programs (choose_packages) is the question."""
        from PySide6.QtWidgets import QMessageBox

        from modules.sextant import install_tools

        if packages is None:
            packages = self.choose_packages(chosen)
            return self.start_install(packages) if packages else None
        names = NAMES
        if os.name == 'nt':  # CREST has no Windows build
            packages = tuple(p for p in packages if p != 'crest') or ('xtb',)
        # the question first (in bold), the details under it
        text = tr(f'Скачать и установить {", ".join(names[p] for p in packages)}?') + '\n' + tr(
            f'С conda-forge в папку программы ({install_tools.prefix(install_tools.default_root())}). Нужен интернет; '
            'займёт несколько минут и до нескольких сотен МБ. Права администратора не нужны, настройки терминала не меняются.'
        )
        answer = quill.question(  # Quill with her tools
            self.w.widget, tr('Программы для расчёта'), text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes, 'install',
        )
        if answer != QMessageBox.StandardButton.Yes:
            return None
        return self.start_install(packages)

    def start_install(self, packages, extra=()):
        with self.w.at_place('local'):  # the installation is shown in the window of this computer
            return self._start_install(packages, extra=extra)

    def build_gamess(self, folder=None, box=None):
        """GAMESS of the folder of its sources the user downloaded (gamess_build, 0.374.2): the folder asked and
        checked, then the build as an installation (its log in the window of this computer)."""
        from pathlib import Path

        from PySide6.QtWidgets import QFileDialog

        from modules.sextant import gamess_build

        if folder is None:
            folder = QFileDialog.getExistingDirectory(box or self.w.widget, tr('Папка с исходниками GAMESS'),
                                                      str(Path.home() / 'Downloads'))
            if not folder:
                return None
        if not gamess_build.is_sources(folder):
            self.w.error(tr('В этой папке нет исходников GAMESS (comp, lked, rungms, папки source и ddi) — укажите '
                            'папку, распакованную из архива с сайта.'))
            return None
        if box is not None:
            box.reject()
        return self.start_install(('gamess',), ('--sources', str(folder)))

    def poll_install(self):
        with self.w.at_place('local'):
            return self._poll_install()

    def _start_install(self, packages, remove=False, extra=()):
        import sys

        from modules.sextant import install_tools

        if self.w.install_job is not None and self.w.install_job.running:
            self.w.notify(tr('Установка уже идёт.'), 6000)
            self.w.show_job_window()  # where it goes on
            return None
        root = install_tools.default_root()
        log = root / '.tools' / 'install.log'
        log.parent.mkdir(parents=True, exist_ok=True)
        verb = ('--remove',) if remove else ()  # 0.357.0: the same script removes what it installed
        if getattr(sys, 'frozen', False):  # the .exe of the installer runs the script itself (gui_launcher)
            command = (sys.executable, '--install-tools', '--root', str(root), '--log', str(log), *verb, *packages,
                       *extra)
        else:
            command = (sys.executable, '-m', 'modules.sextant.install_tools', '--root', str(root), *verb, *packages,
                       *extra)
        self.removing = remove
        # the console of a Russian Windows is cp1251: «→» of the log broke the installation (UnicodeEncodeError,
        # Windows check 2026-11-24) — the script writes UTF-8
        env = dict(__import__('os').environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
        spec = runner.JobSpec('tools', root, command, log, env, log)
        try:
            self.w.install_job = runner.Job(spec).start()
        except ValueError as exc:
            self.w.error(exc)
            return None
        self.w.mpi_button.hide()
        self.install_places = install_tools.places(root, packages)  # NWChem, QE, CP2K — folders of their own
        self.w.job_window.begin(tr('Удаление программ') if remove else tr('Установка программ для расчёта'),
                                ' '.join(packages) + (' ✕ ' if remove else ' → ')
                                + ', '.join(str(p) for p in self.install_places))
        self.w.job_window_button.hide()  # the panel is in this card
        self.w.stop_button.setEnabled(False)
        self.w.folder_button.setEnabled(False)
        self.w.job_window_button.show()
        self.w.set_run_status(tr('Удаляю программы… (лог — .tools/install.log)') if remove
                              else tr('Ставлю программы для расчёта… (лог — .tools/install.log)'))
        self.w.show_job_window()
        self.w.install_timer.start()
        return self.w.install_job

    def _poll_install(self):
        job = self.w.install_job
        if job is None:
            self.w.install_timer.stop()
            return None
        code = job.poll()
        if code is None:
            return None
        self.w.install_timer.stop()
        self.w.install_job = None
        self.last = job  # the installation that ended last: «Вывод программы» shows its log after the end
        self.w.job_window.finish()
        self.w.folder_button.setEnabled(True)
        if getattr(self, 'removing', False):  # a removal (0.357.0)
            self.removing = False
            if code == 0 and '[tools] removed' in job.text():
                self.w.job_window.show_picture('delete')
                self.w.set_run_status(tr('Программы удалены.'))
            else:
                self.w.set_run_status(tr(f'Удалить не удалось (код {code}): что случилось — в «Вывод программы» '
                                         '(.tools/install.log).'))
        elif code == 0 and '[tools] done' in job.text():
            self.w.job_window.show_picture('install-done')  # not «Расчёт закончен»: the programs are installed
            # where they are, and that Finder hides
            # the folders whose names begin with a dot
            from modules.sextant import install_tools

            where = ', '.join(str(p) for p in getattr(self, 'install_places', None)
                              or [install_tools.prefix(install_tools.default_root())])
            hidden = (' ' + tr('Папка .tools скрыта в Finder: показать скрытые — ⌘⇧.')) if sys.platform == 'darwin' else ''
            self.w.set_run_status(tr('Программы для расчёта установлены.') + ' ' + (tr('Папки:') if ', ' in where else tr('Папка:')) + f' {where}.' + hidden)
        else:
            self.w.set_run_status(tr(f'Установка не удалась (код {code}): что случилось — в «Вывод программы» (.tools/install.log).'))
        self.w.run_tool.refresh_program_path()
        self.w.input_tool.refresh_input()
        return code
