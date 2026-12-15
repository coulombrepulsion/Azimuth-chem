"""The further settings of Sextant (SCF, grid, population, the solvent model, the element basis sets, charge and
multiplicity, resources, the advice) and the box «Настройки задачи». Methods of SextantWorkspace (self is the window).

Split off modules/sextant/calculation_page.py (0.315.1 — the split of large files).
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QLineEdit,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from azimuth.core import POPULATIONS, SCF_LEVELS, TDDFT_STATES, Calculation
from azimuth.ui import label
from azimuth.i18n import tr
from modules.sextant.workspace_widgets import GuessPicker, WrappedNote


# advanced settings, charge and multiplicity from the molecule, resources, the advice ------------
def build_advanced(self):
    self.scf_level = QComboBox()
    for key, name in SCF_LEVELS.items():
        self.scf_level.addItem(tr(name), key)
    self.scf_level.setCurrentIndex(self.scf_level.findData('tight'))
    self.grid = QComboBox()
    self.grid.addItem(tr('Как в программе'), '')
    self.grid.addItem(tr('Мельче (точнее, дольше)'), 'fine')
    self.no_ri = QCheckBox(tr('Без RI-приближения (точнее, дольше)'))
    # ORCA only — RIJCOSX (the default of ORCA for hybrid DFT; here asked for explicitly, e.g. for HF)
    self.rijcosx = QCheckBox(tr('RIJCOSX — быстрее кулоновский и обменный вклады (ORCA)'))
    self.rijcosx.setToolTip(tr('ORCA: RI для кулоновского вклада и COSX для обменного; для базиса не из def2 добавляется def2/J. С «Без RI» не совместимо.'))
    self.no_ri.toggled.connect(lambda off: self.rijcosx.setEnabled(not off and self.program_kind() == 'orca'))
    self.ts = QCheckBox(tr('Искать переходное состояние (седло)'))
    self.ts.setToolTip(tr('ORCA OptTS, Psi4 opt_type TS; гессиан считается в начале. Начинайте '
                          'со структуры, близкой к седлу: вершины скана, середины пути NEB. Из минимума (вода, '
                          'любая устойчивая молекула) поиск идёт сотни циклов и не сходится.'))
    self.opt_conv = QComboBox()
    self.opt_conv.addItem(tr('Обычная'), 'normal')
    self.opt_conv.addItem(tr('Строгая (Tight)'), 'tight')
    self.max_cycles = QSpinBox()
    self.max_cycles.setRange(0, 2000)
    self.max_cycles.setSpecialValueText(tr('как в программе'))
    self.max_cycles.setValue(Calculation().max_cycles)  # 100, 0 — the program's own
    self.calc_hessian = QCheckBox(tr('Точный гессиан в начале оптимизации'))
    self.population = QComboBox()
    for key, name in POPULATIONS.items():
        self.population.addItem(tr(name), key)
    self.orbitals = QCheckBox(tr('Записать орбитали в вывод (для Спектра)'))
    self.states = QSpinBox()
    self.states.setRange(1, 100)
    self.states.setValue(TDDFT_STATES)
    self.temperature = QDoubleSpinBox()
    self.temperature.setRange(1.0, 5000.0)
    self.temperature.setDecimals(2)
    self.temperature.setValue(298.15)
    self.temperature.setSuffix(' K')
    self.pressure = QDoubleSpinBox()
    self.pressure.setRange(0.001, 1000.0)
    self.pressure.setDecimals(3)
    self.pressure.setValue(1.0)
    self.pressure.setSuffix(tr(' атм'))
    # molecular dynamics: the length of the run and its step (the thermostat — the temperature above)
    self.md_time = QDoubleSpinBox()
    self.md_time.setRange(0.01, 1000.0)
    self.md_time.setDecimals(2)
    self.md_time.setValue(Calculation().md_time)
    self.md_time.setSuffix(tr(' пс'))
    self.md_time.setToolTip(tr('Длительность динамики'))
    self.md_step = QDoubleSpinBox()
    self.md_step.setRange(0.1, 5.0)
    self.md_step.setDecimals(2)
    self.md_step.setSingleStep(0.25)
    self.md_step.setValue(Calculation().md_step)
    self.md_step.setSuffix(tr(' фс'))
    self.md_step.setToolTip(tr('Шаг по времени: 0,5–1 фс с атомами водорода, до 2–4 фс в xtb (он держит связи с H)'))
    self._extra = ''
    self._isotopes = ''  # Calculation.isotopes («Изотопы выделенных атомов…» of Compass)
    # relativity, a hard SCF, AutoAux, numerical frequencies, TD-DFT
    from azimuth.core import RELATIVISTIC, SCF_GUESSES, SLOW_CONV, TDDFT_MODES

    self.relativistic = QComboBox()
    for key, name in RELATIVISTIC.items():
        self.relativistic.addItem(tr(name), key)
    self.relativistic.setToolTip(tr('Скалярный релятивистский гамильтониан — для атомов от 4-го периода (Rb и тяжелее он '
                                    'нужен). Базис берите перестроенный под него: DKH-def2-…, ZORA-def2-…, x2c-… (ORCA).'))
    self.relativistic_note = label(tr('ORCA: DKH, ZORA, X2C; Psi4 и xtb — без поправок.'), 'subtitle')
    self.relativistic_note.setWordWrap(True)
    self.slow_conv = QComboBox()
    for key, name in SLOW_CONV.items():
        self.slow_conv.addItem(tr(name), key)
    self.slow_conv.setToolTip(tr('Если SCF не сходится (переходные металлы, радикалы): ORCA SlowConv / VerySlowConv '
                                 '(демпфирование), Psi4 damping_percentage.'))
    self.scf_guess = QComboBox()
    for key, name in SCF_GUESSES.items():
        self.scf_guess.addItem(tr(name), key)
    self.scf_guess.setToolTip(tr('С чего ORCA начинает SCF, если орбитали прошлого расчёта не выбраны. Обычное начало '
                                 '(PModel) почти всегда лучшее; HCore — самое грубое: сходится дольше и может прийти '
                                 'к другому решению.'))
    self.auto_aux = QCheckBox(tr('AutoAux — вспомогательные базисы из орбитального (ORCA)'))
    self.auto_aux.setToolTip(tr('ORCA строит вспомогательные базисы RI сам — для базиса, у которого нет своего /J или /C.'))
    self.use_symmetry = QCheckBox(tr('Симметрия молекулы — UseSym (ORCA)'))
    self.use_symmetry.setToolTip(tr('ORCA находит точечную группу (её абелеву подгруппу) и подписывает орбитали '
                                    'неприводимыми представлениями — они видны в окне орбиталей. Геометрия должна '
                                    'быть симметричной (Компас: «Инструменты → Симметризовать»).'))
    self.num_freq = QCheckBox(tr('Численные частоты (если нет аналитических)'))
    self.num_freq.setToolTip(tr('ORCA NumFreq, Psi4 по энергиям: медленнее, но для любых методов.'))
    # the solvation model next to the solvent, the stability analysis under «Энергия»
    self.solvent_model = QComboBox()
    self.solvent_model.addItem('CPCM', 'cpcm')
    self.solvent_model.addItem('SMD', 'smd')
    self.solvent_model.addItem('COSMO-RS', 'cosmors')
    self.solvent_model.setToolTip(tr('CPCM — электростатика растворителя; SMD добавляет неэлектростатические вклады — '
                                     'для энергий сольватации, pKa (ORCA). COSMO-RS (ORCA 6) — свободная '
                                     'энергия сольватации на готовой геометрии, задача «Энергия»: ORCA сама берёт '
                                     'BP86/def2-TZVPD, метод и базис формы не используются.'))
    self.stability = QCheckBox(tr('Проверить устойчивость волновой функции'))
    self.stability.setToolTip(tr('Ищет решение SCF ниже найденного (радикалы, бирадикалы, металлы) и переходит к '
                                 'нему: ORCA %scf STABPerform'))
    self.polar = QCheckBox(tr('Поляризуемость (ORCA)'))
    self.polar.setToolTip(tr('Статическая дипольная поляризуемость α — тензор и среднее, аналитически (уравнения '
                             'связанных возмущений): ORCA %elprop Polar 1. Для неё нужны диффузные функции: '
                             'def2-SVPD, aug-cc-pVDZ.'))
    self.hyperfine = QCheckBox(tr('Сверхтонкое взаимодействие (A изо, ORCA)'))
    self.hyperfine.setToolTip(tr('Изотропные константы сверхтонкого взаимодействия A всех ядер радикала (МГц): ORCA '
                                 '%eprnmr { aiso }. Нужна открытая оболочка; базисы для этого — EPR-II и EPR-III.'))
    self.raman = QCheckBox(tr('Спектр комбинационного рассеяния (Раман, ORCA)'))
    self.raman.setToolTip(tr('Активности Рамана вместе с частотами: ORCA считает их только численно (NumFreq) — '
                             'расчёт частот станет в несколько раз дольше.'))
    self.couplings = QCheckBox(tr('Константы спин-спинового взаимодействия (КССВ, ORCA)'))
    self.couplings.setToolTip(tr('Все J между ядрами H, C, F, P — мультиплеты в спектре ЯМР Спектра; расчёт дольше '
                                 'экранирования в несколько раз (лучше базис pcJ-1)'))
    self.tddft_mode = QComboBox()
    for key, name in TDDFT_MODES.items():
        self.tddft_mode.addItem(tr(name), key)
    self.tddft_mode.setToolTip(tr('TDA — приближение Тамма — Данкова (ORCA по умолчанию), полное TD-DFT — RPA.'))
    self.triplets = QCheckBox(tr('Триплетные состояния тоже'))
    self.nto = QCheckBox(tr('Натуральные переходные орбитали (NTO)'))
    self.nto.setToolTip(tr('Каждое возбуждение — одна-две пары орбиталей «откуда → куда» вместо длинного списка; '
                           'в Спектре — на модели Компаса (ORCA DoNTO)'))
    self.root = QSpinBox()
    self.root.setRange(1, 100)
    self.root.setValue(1)
    self.root.setToolTip(tr('Для задачи «Оптимизация возбуждённого состояния (TD-DFT)»: какое состояние (1 — первое '
                            'возбуждённое)'))
    # the relaxed scan — a bond, angle or dihedral among the constraints of Compass, its end, the points
    self.scan_index = QComboBox()
    self.scan_index.setToolTip(tr('Что сканировать — длина, угол или двугранный угол из ограничений оптимизации '
                                  'Компаса; начало — значение в нынешней геометрии'))
    self.scan_end = QDoubleSpinBox()
    self.scan_end.setRange(-360.0, 360.0)
    self.scan_end.setDecimals(3)
    self.scan_end.setPrefix(tr('до '))
    self.scan_end.setToolTip(tr('Конечное значение координаты: Å для длины, градусы для углов'))
    self.scan_steps = QSpinBox()
    self.scan_steps.setRange(2, 100)
    self.scan_steps.setValue(10)
    self.scan_steps.setSuffix(tr(' точек'))
    self.scan_steps.setToolTip(tr('Число точек скана вместе с началом и концом; в каждой — оптимизация остального'))
    self._scan_shown = ()  # the coordinates listed in scan_index: [(kind, atoms)]
    # the second coordinate of a two-dimensional scan (ORCA) — «Нет» or one of the same list
    self.scan2_index = QComboBox()
    self.scan2_index.setToolTip(tr('Двумерный скан (ORCA): для каждой точки первой координаты — все точки второй; '
                                   'карта энергии — в Компасе (☰ → «Карта скана»)'))
    self.scan2_end = QDoubleSpinBox()
    self.scan2_end.setRange(-360.0, 360.0)
    self.scan2_end.setDecimals(3)
    self.scan2_end.setPrefix(tr('до '))
    self.scan2_end.setToolTip(tr('Конечное значение второй координаты'))
    self.scan2_steps = QSpinBox()
    self.scan2_steps.setRange(2, 40)
    self.scan2_steps.setValue(5)
    self.scan2_steps.setSuffix(tr(' точек'))
    self.scan2_steps.setToolTip(tr('Число точек второй координаты; всего точек — произведение двух чисел'))
    self.guess = GuessPicker(self)  # MORead
    self.guess.changed.connect(self.settings_changed)
    # CDA — fragment 1 (the donor) by its atoms, its charge and multiplicity; fragment 2 — the rest
    self.cda_atoms = QLineEdit()
    self.cda_atoms.setPlaceholderText(tr('атомы: N1, H2–H4 или 1-4'))
    self.cda_atoms.setToolTip(tr('Атомы фрагмента 1 — донора (например, лиганда); фрагмент 2 — остальные атомы '
                                 '(акцептор, например металл с другими лигандами). Номера — как в Компасе.'))
    self.cda_pick = QPushButton(tr('Из выделения'))
    self.cda_pick.setToolTip(tr('Атомы, выделенные в Компасе, — фрагмент 1'))
    self.cda_pick.clicked.connect(lambda: self.cda_from_selection())
    self.cda_charge = QSpinBox()
    self.cda_charge.setRange(-10, 10)
    self.cda_charge.setPrefix(tr('заряд '))
    self.cda_charge.setToolTip(tr('Заряд фрагмента 1; у фрагмента 2 — заряд комплекса минус этот'))
    self.cda_mult1 = QSpinBox()
    self.cda_mult1.setRange(1, 11)
    self.cda_mult1.setPrefix('2S+1 = ')
    self.cda_mult1.setToolTip(tr('Мультиплетность фрагмента 1'))
    self.cda_mult2 = QSpinBox()
    self.cda_mult2.setRange(1, 11)
    self.cda_mult2.setPrefix('2S+1 = ')
    self.cda_mult2.setToolTip(tr('Мультиплетность фрагмента 2'))
    # ORCA QM/QM2 — the atoms of the high level, its charge and multiplicity, the low level of the rest
    self.qm_atoms = QLineEdit()
    self.qm_atoms.setPlaceholderText(tr('атомы высокого уровня: 1-5 или N1, H2–H5'))
    self.qm_atoms.setToolTip(tr('Атомы, которые считаются выбранным методом и базисом; остальные — низким уровнем '
                                '(QM/QM2, двухслойный ONIOM ORCA). Пусто — без слоёв. Номера — как в Компасе.'))
    self.qm_pick = QPushButton(tr('Из выделения'))
    self.qm_pick.setToolTip(tr('Атомы, выделенные в Компасе, — высокий уровень'))
    self.qm_pick.clicked.connect(lambda: self.qm_from_selection())
    self.qm_charge = QSpinBox()
    self.qm_charge.setRange(-10, 10)
    self.qm_charge.setPrefix(tr('заряд '))
    self.qm_charge.setToolTip(tr('Заряд высокого уровня; заряд и мультиплетность вкладки — всей системы'))
    self.qm_mult = QSpinBox()
    self.qm_mult.setRange(1, 11)
    self.qm_mult.setPrefix('2S+1 = ')
    self.qm_mult.setToolTip(tr('Мультиплетность высокого уровня'))
    self.qm2_method = QComboBox()
    for key, title in (('XTB', 'GFN2-xTB'), ('HF-3c', 'HF-3c'), ('PBEh-3c', 'PBEh-3c')):
        self.qm2_method.addItem(title, key)
    self.qm2_method.setToolTip(tr('Метод остальных атомов: GFN2-xTB — быстрее всего (нужна xtb), HF-3c и PBEh-3c — '
                                  'составные методы ORCA'))
    # own basis sets of some elements (Calculation.element_basis)
    self.element_basis = QLineEdit()
    self.element_basis.setPlaceholderText('Fe=def2-TZVP; Cl=def2-SVP')
    self.element_basis.setToolTip(tr('Элемент=базис через «;». ORCA — блок %basis NewGTO, Psi4 — '
                                     'basis { assign }; элементы, которых здесь нет, берут базис расчёта.'))
    self.element_basis_add = QPushButton(tr('Добавить…'))
    self.element_basis_add.setToolTip(tr('Выбрать элемент молекулы и его базис'))
    self.element_basis_add.clicked.connect(lambda: self.add_element_basis())
    self.element_basis_row = QWidget()
    pair = QHBoxLayout(self.element_basis_row)
    pair.setContentsMargins(0, 0, 0, 0)
    pair.addWidget(self.element_basis, 1)
    pair.addWidget(self.element_basis_add)
    self.element_basis_note = label(tr('Свой базис для отдельных элементов — например, def2-TZVP на металле и '
                                       'def2-SVP на остальных атомах.'), 'subtitle')
    self.element_basis_note.setWordWrap(True)


def build_task_box(self):
    """«Настройки задачи» — the settings of the chosen task and program (inputs.task_options) as rows of the
    form itself (one column of captions with the rows above; were the sections «Оптимизация и частоты» and
    «Возбуждённые состояния» of «Дополнительные настройки…»): only the rows the program writes into its input;
    the heading is hidden when there are none."""
    form = self.main_form
    box = QWidget()  # a thin rule and the heading, one row spanning the form
    column = QVBoxLayout(box)
    column.setContentsMargins(0, 6, 0, 0)
    column.setSpacing(10)
    rule = QFrame()
    rule.setObjectName('panelRule')
    rule.setFixedHeight(1)
    column.addWidget(rule)
    self.task_heading = label('', 'eyebrow')
    column.addWidget(self.task_heading)
    form.addRow(box)
    self.task_box = box
    self.max_cycles.setToolTip(tr('Предел циклов оптимизации'))
    self.max_cycles.setSuffix(tr(' циклов'))
    self.root.setPrefix(tr('корень '))  # next to the number of states: which one is optimized
    self.states.setToolTip(tr('Сколько возбуждённых состояний считать'))
    for field in (self.max_cycles, self.temperature, self.pressure, self.md_time, self.md_step, self.states, self.root, self.scan_end,
                  self.scan_steps, self.cda_charge, self.cda_mult1, self.cda_mult2, self.scan2_end, self.scan2_steps,
                  self.qm_charge, self.qm_mult):
        field.setAlignment(Qt.AlignmentFlag.AlignCenter)  # as the fields of the form above
    self.task_rows = []
    for caption, keys in self.TASK_ROWS:
        if len(keys) == 1:
            widget = getattr(self, keys[0])
        else:
            widget = QWidget()
            pair = QHBoxLayout(widget)
            pair.setContentsMargins(0, 0, 0, 0)
            pair.setSpacing(6)
            for key in keys:
                pair.addWidget(getattr(self, key), 1)
        if caption:
            form.addRow(tr(caption), widget)
        else:
            form.addRow(widget)
        self.task_rows.append((widget, keys, caption))
    self.task_note = WrappedNote()  # NEB: where its settings are; all its lines (the form gave it one)
    form.addRow(self.task_note)
    self.task.currentIndexChanged.connect(lambda *_: self.update_task_box())
    self.task.currentIndexChanged.connect(lambda *_: self.show_chain_steps())
    for combo in (self.method, self.basis):  # the steps not chosen by hand follow the form
        combo.currentIndexChanged.connect(lambda *_: self.chain_steps.sync() if hasattr(self, 'chain_steps') else None)
    self.update_task_box()
    self.show_chain_steps()
