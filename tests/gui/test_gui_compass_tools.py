"""Window tests — Compass: the tools of its menus — force fields, builders, descriptors, isotopes, the periodic
table, stereochemistry, tautomers, new crystals (from test_gui_compass.py)."""

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers
from tests.fake_programs import program_script


def test_periodic_table_all_elements_and_selection(window, app):
    from azimuth.core import SYMBOLS

    window.show_periodic_table()
    app.processEvents()
    dialog = window.periodic_dialog
    # the 118 elements and the dummy atom X
    assert set(dialog.buttons) == set(SYMBOLS) | {'X'} and len(dialog.buttons) == 119
    dialog.buttons['Xe'].click()
    assert window.element.currentText() == 'Xe'
    assert window.viewer.mode == 'atom' and not dialog.isVisible()
    window.place_on_model((20, 0, 0), None)
    assert window.molecule.atoms[-1].symbol == 'Xe'


def test_calculation_menu_of_compass(window, app, tmp_path, monkeypatch):
    # a quick xtb from the
    # model, the charge and multiplicity, the steps as data, the scanned coordinate on the model, the modes of atoms
    from pathlib import Path
    from types import SimpleNamespace

    from azimuth.core import read_xyz
    from modules.compass.chemistry.formats import read_xyz_frames
    from modules.sextant import runner
    from modules.spectrum.readers.orca_scan import Coordinate, Point, Scan
    from modules.spectrum.readers.results import OptimizationStep
    from modules.spectrum.wavefunction import field_tables

    monkeypatch.setattr(window, 'confirm_replace', lambda *a, **k: True)
    errors, started = [], []
    monkeypatch.setattr(window, 'error', errors.append)
    window.load_molecule(read_xyz('3\nwater\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0'))
    menus = window.calc_tool_menus
    assert [a.text() for a in menus['quick_xtb'].actions()] == [
        'Энергия (xtb)', 'Оптимизация (xtb)', 'Оптимизация + частоты (xtb)', 'Оптимизация GFN-FF (xtb)', 'g-xTB',
        'Скан по выделенным атомам (xtb)…']
    assert [a.text() for a in menus['quick_gxtb'].actions()] == [  # 0.370.0
        'Энергия (g-xTB)', 'Оптимизация (g-xTB)', 'Оптимизация + частоты (g-xTB)']
    # the quick xtb: whatever program Sextant shows, an xtb job with the charge and multiplicity of the tab
    fake = tmp_path / 'xtb'
    fake = program_script(fake, '')
    monkeypatch.setattr(runner, 'find_program', lambda kind, configured=None, **k: fake if kind == 'xtb' else None)
    monkeypatch.setattr(runner.Job, 'start', lambda self: self)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    monkeypatch.setattr(window.run_tool, 'job_started', lambda job, calc, kind, edited, **k: started.append((job, calc, kind)) or job)
    assert window.calculation_tool.set_charge_and_multiplicity(0, 3) == (0, 3)
    job = window.calculation_tool.quick_xtb('Оптимизация')
    assert job is not None and started[-1][2] == 'xtb' and started[-1][1].multiplicity == 3
    assert '--opt' in job.spec.command and '--uhf' in job.spec.command
    assert job.spec.command[job.spec.command.index('--uhf') + 1] == '2'
    window.calculation_tool.set_charge_and_multiplicity(0, 1)
    gfnff = window.calculation_tool.quick_xtb('Оптимизация', 'gfnff')
    assert not errors, errors
    assert '--gfnff' in gfnff.spec.command and '--gfn' not in gfnff.spec.command and '--opt' in gfnff.spec.command
    # g-xTB (0.370.0): its own xtb (.tools/gxtb), --gxtb; none installed — the way to install it said
    from modules.sextant import install_tools

    monkeypatch.setattr(install_tools, 'gxtb_program', lambda *a, **k: None)
    assert window.calculation_tool.quick_xtb('Энергия', 'gxtb') is None and 'g-xTB' in str(errors.pop())
    own = program_script(tmp_path / 'gxtb' / 'xtb', '')
    monkeypatch.setattr(install_tools, 'gxtb_program', lambda *a, **k: own)
    gxtb = window.calculation_tool.quick_xtb('Оптимизация + частоты', 'gxtb')
    assert not errors, errors
    assert gxtb.spec.command[0] == str(own) and '--gxtb' in gxtb.spec.command and '--gfn' not in gxtb.spec.command
    assert '--ohess' in gxtb.spec.command and gxtb.spec.output.name.endswith('_g-xTB.out')
    # the pill over the model with the turning compass; no window; at the end a line of how it went
    from types import SimpleNamespace

    from PySide6.QtTest import QTest

    from azimuth.ui import Spinner

    window.navigate(0)
    running = SimpleNamespace(running=True, code=None)
    timer = window.calculation_tool.follow_quick(running, 'Оптимизация')
    busy = window.busy_pill()
    assert busy is not None and busy.text().startswith('xtb · Оптимизация') and 'Esc — остановить' in busy.text()
    assert busy.findChildren(Spinner) and not window.job_window.isVisible()
    window.notify('Сообщение во время расчёта', 5000)  # a message stands above the pill of the work
    assert window.notice.text() == 'Сообщение во время расчёта'
    assert window.notice.geometry().bottom() < busy.geometry().top()
    running.running, running.code = False, 0
    QTest.qWait(700)
    assert not timer.isActive() and window.notice.text() == 'Быстрый расчёт xtb закончен.'
    assert window.busy_pill() is None and not window.notice.property('busy')
    window.viewer.set_selection([0, 1])
    scan = window.calculation_tool.quick_scan_dialog((1.5, 6))
    control = (Path(scan.spec.folder) / 'xcontrol').read_text(encoding='utf-8')
    assert '$scan\n   1: 0.9600,1.5000,6\n' in control and started[-1][1].task == 'Скан ППЭ с релаксацией'
    window.viewer.set_selection([0])
    assert window.calculation_tool.quick_scan_dialog((1.5, 6)) is None  # one atom: no coordinate
    # the steps of a result: one XYZ, a table, a parameter along them
    steps = tuple(OptimizationStep(k + 1, -5.0 - 0.01 * k, read_xyz(f'3\n\nO 0 0 0\nH {r} 0 0\nH -0.24 0.93 0'))
                  for k, r in enumerate((0.96, 1.10, 1.30)))
    window.drawer.load(steps, 'scan.out')
    plain = window.drawer.profile_data()  # an optimization: by its cycles, from the first
    assert plain[0] == 'Шаги оптимизации' and [x for x, _ in plain[3]] == [1.0, 2.0, 3.0] and plain[3][0][1] == 0.0
    assert window.drawer.profile_button.isVisibleTo(window.drawer)
    xyz = window.calculation_tool.save_steps_xyz(str(tmp_path / 'steps.xyz'))
    assert len(read_xyz_frames(Path(xyz).read_text(encoding='utf-8'))) == 3
    header, rows = field_tables.read_csv(window.calculation_tool.save_steps_table(str(tmp_path / 'steps.csv')))
    assert header[:3] == ['Шаг', 'Атом', 'Элемент'] and len(rows) == 9
    window.viewer.set_selection([0, 1])
    plot = window.calculation_tool.parameter_plot()
    assert [round(v, 6) for _, v, _ in plot.series] == [0.96, 1.1, 1.3]
    assert field_tables.read_csv(plot.save_csv(str(tmp_path / 'plot.csv')))[0][1] == 'r, Å'
    plot.close()
    # a scan being browsed: its coordinate measured on the model
    window.drawer.load(steps, 'scan.out', Scan('relaxed', (Coordinate('bond', (0, 1)),),
                                               tuple(Point(k + 1, (r,), s.energy, s.geometry)
                                                     for k, (r, s) in enumerate(zip((0.96, 1.1, 1.3), steps)))))
    # the energy profile for a report: the coordinate of the scan on x, ΔE from its reference point on y, with units
    from azimuth import defaults

    profile = window.drawer.show_profile()
    reference = steps[window.drawer.scan.reference].energy
    assert [x for x, _ in profile.plot.series[0][2]] == [0.96, 1.1, 1.3] and 'Å' in profile.plot.x_axis and 'ΔE' in profile.plot.y_axis
    assert [e for _, e in profile.rows] == pytest.approx([(s.energy - reference) * defaults.energy_factor() for s in steps])
    profile.plot.resize(560, 380)
    profile.plot.grab()
    saved = Path(profile.save(str(tmp_path / 'profile.csv'))).read_text(encoding='utf-8').splitlines()
    assert len(saved) == 4 and saved[0].count(',') == 1
    profile.reject()
    window.trajectory_tool.enter_trajectory()
    window.trajectory_tool.show_trajectory_step(1)
    assert window.viewer.scan_pin == (0, 1)
    window.trajectory_tool.leave_trajectory()
    assert window.viewer.scan_pin is None
    # the modes of the selected atoms
    window.drawer.modes = (SimpleNamespace(index=7, frequency=3700.0, vectors=((0, 0, 0), (0.7, 0, 0), (0, 0, 0))),
                           SimpleNamespace(index=6, frequency=1600.0, vectors=((0.1, 0, 0), (0.3, 0.3, 0), (0.3, -0.3, 0))))
    window.viewer.set_selection([1])
    text = window.calculation_tool.modes_of_selected()
    assert text.index('Мода   7') < text.index('Мода   6') and '100.0 %' in text
    window.drawer.modes = ()
    window.viewer.set_selection([])


def test_uff_in_compass(window, app, monkeypatch):
    # «Правка → Геометрия → Оптимизировать (UFF)»
    # and «Выравнивать по UFF»
    from azimuth.core import read_xyz
    from modules.compass.chemistry import uff

    errors = []
    monkeypatch.setattr(window, 'error', errors.append)
    monkeypatch.setattr(window, 'confirm_replace', lambda *a, **k: True)
    window.load_molecule(read_xyz('9\nethanol\nC 1.1879 -0.3829 0\nC 0 0.5526 0\nO -1.1867 -0.2472 0\n'
                                  'H -1.9237 0.3668 0\nH 0.0471 1.195 0.8823\nH 0.0471 1.195 -0.8823\n'
                                  'H 2.1138 0.1906 0\nH 1.1554 -1.0177 0.8809\nH 1.1554 -1.0177 -0.8809'))
    assert window.uff_action.text() == 'Оптимизировать (UFF)' and window.tidy_uff_action.isCheckable()
    before = uff.energy(uff.build(window.coordinate_tool.table_molecule()),
                        [a.position for a in window.coordinate_tool.table_molecule().atoms])[0]
    result = window.optimize_uff()
    assert not errors and result is not None and result.energy < before
    after = window.coordinate_tool.table_molecule()
    assert uff.energy(uff.build(after), [a.position for a in after.atoms])[0] == pytest.approx(result.energy, abs=1e-6)
    window.undo_geometry()
    assert window.coordinate_tool.table_molecule().atoms[0].position == pytest.approx((1.1879, -0.3829, 0.0))
    # outside the beta (AGENTS.md §0): UFF is checked against RDKit for H, C, N, O, P, S, Cl only — the others are said
    said = []
    monkeypatch.setattr(window.model_menu_tool, 'edit_structure', lambda molecule, text: said.append(text))
    window.load_molecule(read_xyz('3\nzinc\nZn 0 0 0\nCl 2.1 0 0\nCl -2.1 0 0'))
    window.optimize_uff()
    assert said and 'Не проверено: UFF для Zn' in said[-1]


def test_mmff_in_compass(window, app, monkeypatch):
    # «Правка → Геометрия → Оптимизировать (MMFF94, RDKit)» on the ethanol of the UFF test, with the RDKit of the
    # computer: the energy goes down, Undo returns the start; without a Python with RDKit nothing changes
    from azimuth.core import read_xyz
    from modules.compass.chemistry import embed3d

    python = embed3d.find_python(None)
    if python is None:
        pytest.skip('no Python with RDKit on this computer')
    errors = []
    monkeypatch.setattr(window, 'error', errors.append)
    window.load_molecule(read_xyz('9\nethanol\nC 1.1879 -0.3829 0\nC 0 0.5526 0\nO -1.1867 -0.2472 0\n'
                                  'H -1.9237 0.3668 0\nH 0.0471 1.195 0.8823\nH 0.0471 1.195 -0.8823\n'
                                  'H 2.1138 0.1906 0\nH 1.1554 -1.0177 0.8809\nH 1.1554 -1.0177 -0.8809'))
    monkeypatch.setattr(window.opening_tool, 'rdkit_python', lambda: python)
    result = window.optimize_mmff()
    assert not errors and result is not None and result.energy <= result.start
    window.undo_geometry()
    assert window.coordinate_tool.table_molecule().atoms[0].position == pytest.approx((1.1879, -0.3829, 0.0))
    monkeypatch.setattr(window.opening_tool, 'rdkit_python', lambda: None)
    assert window.optimize_mmff() is None


def test_map_of_a_two_dimensional_scan(window, app):
    # the water scan of the two O–H bonds (ORCA 6.0.1, 5 × 5) in the panel of steps — «Карта скана», a click on
    # a point of the map selects it there and the model shows it
    from pathlib import Path

    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from modules.spectrum.readers.outputs import read_any

    text = (Path(__file__).parents[1] / 'data' / 'scan2d' / 'h2o_scan2d_orca.out').read_text(encoding='utf-8')
    window.trajectory_tool.load_trajectory(read_any(text), 'h2o_scan2d_orca.out')
    window.opening_tool.show_trajectory_drawer()
    app.processEvents()
    try:
        assert window.drawer.is_map() and window.drawer.map_button.isVisibleTo(window.drawer)
        assert window.drawer.table.columnCount() == 4  # the point, r(2–1), r(3–1), ΔE
        dialog = window.trajectory_tool.open_scan_map()
        dialog.view.resize(520, 420)
        dialog.view.grab()
        target = dialog.view.to_screen(1.15, 0.95)
        QTest.mouseClick(dialog.view, Qt.MouseButton.LeftButton, pos=QPoint(round(target.x()), round(target.y())))
        point = window.drawer.scan.points[window.drawer.current]
        assert point.values == (1.15, 0.95) and dialog.view.current == window.drawer.current
        window.drawer.select(0)
        assert dialog.view.current == 0
        dialog.close()
    finally:
        window.trajectory_tool.leave_trajectory()
        window.trajectory_tool.set_trajectory_open(False)


def test_peptide_builder(window, app, monkeypatch):
    # «Построить → Построить пептид…» — a helix of the sequence; its ribbon is a helix
    errors = []
    monkeypatch.setattr(window, 'error', errors.append)
    monkeypatch.setattr(window, 'confirm_replace', lambda *a, **k: True)
    molecule = window.protein_tool.peptide_dialog(('AEAAAKEAAAKA', 'helix'))
    assert not errors and molecule is not None
    shown = window.coordinate_tool.table_molecule().atoms  # the table keeps 8 decimals of Å
    assert [a.symbol for a in shown] == [a.symbol for a in molecule.atoms]
    assert all(abs(p - q) < 1e-6 for a, b in zip(shown, molecule.atoms) for p, q in zip(a.position, b.position))
    counts = window.protein_tool.show_ribbon(True)
    assert counts['H'] >= 8 and window.viewer.surface['kind'] == 'ribbon'
    window.ribbon_action.setChecked(False)
    window.protein_tool.show_ribbon(False)
    assert window.protein_tool.peptide_dialog(('AXA', 'helix')) is None and errors  # an unknown letter: said


def test_coordination_builder(window, app, monkeypatch):
    # «Построить → Координационный центр…» — [Co(NH3)5Cl]2+ shown, charge and multiplicity set
    errors, notes = [], []
    monkeypatch.setattr(window, 'error', errors.append)
    monkeypatch.setattr(window, 'notify', lambda text, ms=0: notes.append(text))
    monkeypatch.setattr(window, 'confirm_replace', lambda *a, **k: True)
    built = window.coordination_tool.dialog(('Co', 'octahedral', '5 NH3, Cl', 3))
    assert not errors and built is not None and built.charge == 2
    shown = window.coordinate_tool.table_molecule()
    assert [a.symbol for a in shown.atoms] == [a.symbol for a in built.molecule.atoms]
    assert (window.charge.value(), window.spin.value()) == (2, 1)  # Co(III), d6: 92 electrons
    assert window.coordination_action.text() and notes and '[Co(NH3)5Cl]' in notes[-1]
    window.coordination_tool.dialog(('Cu', 'square', 'Cl', 2))  # Cu(II): an odd number of electrons
    assert (window.charge.value(), window.spin.value()) == (-2, 2)
    assert window.coordination_tool.dialog(('Fe', 'octahedral', 'Xy', 2)) is None and errors  # an unknown ligand: said


def test_nanotube_builder(window, app, monkeypatch):
    # «Построить → Нанотрубка…» — (5, 5) × 2: 40 C and 20 H on the model, said as a metallic armchair tube;
    # the periodic (10, 0) opens as a crystal of 40 atoms; (2, 0) is refused
    errors, opened = [], []
    monkeypatch.setattr(window, 'error', errors.append)
    monkeypatch.setattr(window, 'confirm_replace', lambda *a, **k: True)
    tube = window.nanotube_tool.dialog((5, 5, 2, False))
    assert not errors and tube is not None
    shown = window.coordinate_tool.table_molecule().atoms
    assert sorted(a.symbol for a in shown) == ['C'] * 40 + ['H'] * 20
    from modules.compass.actions import nanotube_actions
    assert 'кресло' in nanotube_actions.describe(5, 5) and 'металл' in nanotube_actions.describe(5, 5)
    monkeypatch.setattr(window.crystal_tool, 'open_crystal_text', lambda text, name: opened.append((text, name)))
    crystal = window.nanotube_tool.dialog((10, 0, 1, True))
    assert crystal is not None and len(crystal.sites) == 40
    assert opened[0][1] == 'CNT_10_0.cif' and '_cell_length_c' in opened[0][0]
    assert window.nanotube_tool.dialog((2, 0, 1, False)) is None and errors


def test_descriptors_of_the_structure(window, app, monkeypatch, tmp_path):
    # «Инструменты → Дескрипторы (RDKit)…» with a fake «Python» of RDKit: the report shows its numbers and the rule of
    # five; without a Python nothing is computed
    import os

    from PySide6.QtWidgets import QTextBrowser

    if os.name == 'nt':
        pytest.skip('the fake Python is a POSIX script')
    from tests.compass.test_rdkit_descriptors import fake_python

    show_model(window, app)
    python = fake_python(tmp_path)
    monkeypatch.setattr(window.opening_tool, 'rdkit_python', lambda: python)
    text = window.structure_tool.show_descriptors()
    assert 'logP (Криппен): 6.20' in text and 'нарушено 3 из 4' in text
    assert 'TPSA' in window._report_box.findChild(QTextBrowser).toPlainText()
    window._report_box.close()
    monkeypatch.setattr(window.opening_tool, 'rdkit_python', lambda: None)
    assert window.structure_tool.show_descriptors() is None


def test_bond_lengths_against_the_csd(window, app):
    # «Инструменты → Длины связей по CSD…»: the report of the bonds of the model, the atoms of an
    # unusual bond selected; the action is in the menu «Инструменты»
    from PySide6.QtWidgets import QTextBrowser, QToolButton

    from azimuth.core import Atom, Molecule

    hydrogens = [Atom('H', x, y, z) for x in (-0.36, 1.94) for y, z in ((1.03, 0), (-0.51, 0.89), (-0.51, -0.89))]
    window.load_molecule(Molecule('ethane', (Atom('C', 0, 0, 0), Atom('C', 1.58, 0, 0), *hydrogens)))
    found, missing = window.structure_tool.show_bond_lengths()
    assert len(found) == 7 and not missing
    assert set(window.viewer.selected) == {0, 1}  # C–C 1.580 Å: z = +3.3
    text = window._report_box.findChild(QTextBrowser).toPlainText()
    note = window._report_box.findChild(QToolButton, 'helpButton').help  # the explanation behind «?» (0.365.0)
    assert 'Csp³–Csp³: C*–C*' in text and '+3.3' in text and 'Allen et al.' in note and 'Allen' not in text
    window._report_box.close()
    assert window.chem_actions['bond_lengths'].text() == 'Длины связей по CSD…'


def test_a_copy_by_a_button_is_said(window, monkeypatch):
    from PySide6.QtWidgets import QApplication, QPushButton

    from azimuth.core import read_xyz
    from azimuth.ui import copied

    said = []
    monkeypatch.setattr(window, 'notify', lambda text, ms=8000: said.append(text))
    window.load_molecule(read_xyz('3\nwater\nO 0 0 0.117\nH 0.757 0 -0.469\nH -0.757 0 -0.469\n'), record=False)
    window.coordinate_tool.copy_coordinates()
    assert said and said[-1].startswith('Скопировано: координаты')
    assert QApplication.clipboard().text().strip()
    button = QPushButton('Копировать', window)
    assert copied(button, 'таблица', button) == 'Скопировано: таблица.' and button.text() == '✓ Скопировано'
    assert said[-1] == 'Скопировано: таблица.'


def test_a_copy_on_the_page_of_coordinates_is_seen(window):
    # the pill of the
    # model lies on the field, hidden behind «Координаты» — the message goes to the pill of the page there
    from PySide6.QtTest import QTest

    from azimuth.core import read_xyz

    window.show()
    window.load_molecule(read_xyz('3\nwater\nO 0 0 0.117\nH 0.757 0 -0.469\nH -0.757 0 -0.469\n'), record=False)
    window.structure_tabs.setCurrentIndex(1)
    QTest.qWait(30)
    window.coordinate_tool.copy_coordinates()
    toast = getattr(window, '_page_toast', None)
    seen = toast is not None and toast.isVisible() and toast.text().startswith('Скопировано: координаты')
    window.structure_tabs.setCurrentIndex(0)
    assert seen


def test_check_solvent_and_protons_from_the_menus(window):
    # «Проверить структуру…», «Окружить растворителем…», «Протоны»
    from modules.compass.chemistry import library

    tool = window.structure_tool
    window.load_molecule(library.molecule('Метанол · CH₄O'), record=False)
    window.charge.setValue(0)
    window.spin.setValue(1)
    assert tool.check_structure() == []  # a good methanol: «замечаний нет»
    oxygen = next(k for k, a in enumerate(window.molecule.atoms) if a.symbol == 'O')
    count = len(window.molecule.atoms)
    window.viewer.set_selection([oxygen])
    assert tool.add_proton() and len(window.molecule.atoms) == count + 1 and window.charge.value() == 1
    window.viewer.set_selection([oxygen])
    assert tool.remove_proton() and len(window.molecule.atoms) == count and window.charge.value() == 0
    window.spin.setValue(2)  # 18 electrons — a doublet is wrong
    problems = tool.check_structure()
    assert problems and problems[0].level == 'error'
    window._report_box.reject()
    window.spin.setValue(1)
    assert tool.solvate_dialog('Вода · H₂O', 3, 'around') == 3 and len(window.molecule.atoms) == count + 9
    assert tool.remove_solvent() == 3 and len(window.molecule.atoms) == count
    # «Первая координационная сфера»: as many as it has places — methanol: the two lone pairs of its O and its O–H
    assert tool.solvate_dialog('Вода · H₂O', mode='shell') == 3 and len(window.molecule.atoms) == count + 9


def test_isotopes_of_the_selected_atoms_go_to_the_input(window):
    # 2026-11-19 («изотопы»): D on the two H of water — ORCA writes «M = 2.014102» after them
    from azimuth.core import read_xyz

    window.load_molecule(read_xyz('3\nwater\nO 0 0 0.117\nH 0.757 0 -0.469\nH -0.757 0 -0.469\n'), record=False)
    window.viewer.set_selection([1, 2])
    try:
        assert window.structure_tool.isotope_dialog(2.014102) == {1: 2.014102, 2: 2.014102}
        assert window.calculation().isotopes == '2 H 2.014102; 3 H 2.014102'
        window.viewer.label_mode = 'element'
        assert window.viewer.atom_label(1) == 'D' and window.viewer.atom_label(0) == 'O'  # D on the model
        window.viewer.set_selection([1])
        assert window.structure_tool.isotope_dialog(0.0) == {2: 2.014102}  # the usual H back on one of them
        assert window.viewer.atom_label(1) == 'H'
        # the menu of an atom: «Изотоп» with its isotopes; a choice sets it at once
        menu = window.model_menu_tool.atom_menu(1)
        sub = next(a.menu() for a in menu.actions() if a.menu() is not None and a.text().startswith('Изотоп'))
        next(a for a in sub.actions() if a.text().startswith('T')).trigger()
        assert window.viewer.atom_label(1) == 'T' and '2 H 3.016049' in window.calculation().isotopes
        menu.close()
    finally:
        window._isotopes = ''


def test_the_periodic_table_offers_the_isotopes_of_an_element(window):
    # the right button of an element — its isotopes; the
    # next atoms of it put on the model get the one chosen
    from PySide6.QtCore import QPoint

    from azimuth.core import read_xyz
    from modules.compass.panels.periodic import PeriodicTable

    table = PeriodicTable('C', window)
    got = []
    table.isotope.connect(lambda symbol, mass: got.append((symbol, mass)))
    menu = table.isotope_menu('Pt', table.buttons['Pt'], QPoint(2, 2))
    names = [a.text() for a in menu.actions()]
    assert any(n.startswith('¹⁹⁵Pt') and '%' in n for n in names) and any(n.startswith('Своя масса') for n in names)
    next(a for a in menu.actions() if a.text().startswith('¹⁹⁵Pt')).trigger()
    assert [s for s, _ in got] == ['Pt'] and abs(got[0][1] - 194.964792) < 1e-6  # the table of 194.9647917
    menu.close()
    table.deleteLater()
    window.load_molecule(read_xyz('3\nwater\nO 0 0 0.117\nH 0.757 0 -0.469\nH -0.757 0 -0.469\n'), record=False)
    try:
        window.choose_isotope('H', 2.014102)
        assert window.isotope_on_new([1, 0]) == [1]  # the H only, not the O
        window.viewer.label_mode = 'element'
        assert window.viewer.atom_label(1) == 'D'
        window.choose_element('C')  # an element chosen plainly — the usual mass again for the next atoms
        assert window.isotope_on_new([2]) == []
    finally:
        window._isotopes = ''
        window._pending_isotope = None


def test_the_periodic_table_of_help_shows_an_atom(window):
    from PySide6.QtGui import QColor

    from azimuth.element_window import ElementsDialog

    dialog = ElementsDialog(window)
    try:
        assert dialog.card.isHidden()  # the table alone until an element is chosen
        dialog.click('Fe')
        assert not dialog.card.isHidden() and dialog.buttons['Fe'].isChecked()
        assert '#f5e9b8' in dialog.buttons['Fe'].styleSheet()  # coloured as a transition metal
        assert dialog.atom.z == 26 and dialog.atom.a == 56  # the most abundant isotope first
        assert dialog.fact('Электронная конфигурация') == '[Ar] 3d⁶ 4s²'
        assert dialog.fact('Электроны по оболочкам') == 'K2 L8 M14 N2'
        # Pauling 1.83, Cordero 1.32 (low spin); Bondi has no radius of iron
        assert dialog.fact('Электроотрицательность (Полинг)') == '1.83'
        assert dialog.fact('Ковалентный радиус, Å') == '1.32' and dialog.fact('Ван-дер-ваальсов радиус, Å') == '—'
        assert dialog.isotopes.rowCount() == 4
        dialog.isotopes.setCurrentCell(0, 0)  # ⁵⁴Fe
        assert dialog.atom.a == 54 and dialog.fact('Нейтронов') == '28'
        assert dialog.show_element('Tc') == 43 and dialog.atom.a == 98  # no natural Tc: its most stable isotope
        assert dialog.isotopes.item(0, 2).text() == 'нет в природе'
        dialog.atom.grab()  # drawn without an error
        # 0.368.0: the electrons faster with Z (Bohr, Slater), the K ones of gold relativistic; three isotope rows seen
        from azimuth.element_window import RELATIVISTIC, speed
        assert speed(1, 0) == pytest.approx(1 / 137.036, rel=1e-3)
        assert speed(79, 0) == pytest.approx(78.7 / 137.036, rel=1e-3)
        assert speed(79, 0) > RELATIVISTIC > speed(26, 0)
        assert speed(79, 5) < speed(79, 0) / 50  # the 6s of gold slow, screened
        assert dialog.atom.turn(speed(79, 0)) > 3 * dialog.atom.turn(speed(1, 0))
        dialog.show_element('Ba')
        assert dialog.fact('Скорость 1s-электрона') == f'{speed(56, 0):.3g} c' and 'γ' in dialog.facts[
            'Скорость 1s-электрона'].toolTip()
        dialog.show()
        app = QApplication.instance()
        app.processEvents()
        rows = dialog.isotopes
        assert rows.viewport().height() >= 3 * rows.rowHeight(0), (rows.viewport().height(), rows.rowHeight(0))
        dialog.hide()
        dialog.show_element('Tc')  # as before this block: the second click below hides it
        # coloured by a property: F the most electronegative (the darkest), Cs the least, He without a value grey
        colours = dialog.colour_by('electronegativity')
        assert colours['F'] == '#b4521f' and colours['Cs'] == '#fbf1dc' and colours['He'] == '#e3e5ea'
        assert dialog.legend.isHidden() and '3.98' in dialog.scale.text() and '0.79' in dialog.scale.text()
        dialog.colouring.setCurrentIndex(dialog.colouring.findData('covalent'))
        assert '0.76 Å' in dialog.buttons['C'].toolTip()
        # 0.368.0: each colouring its own colours, a bar for its scale
        blue = QColor(dialog.colour_by('covalent')['Cs'])
        assert blue.blue() > blue.red() and dialog.scale.key == 'covalent' and 'Å' in dialog.scale.text()
        green = QColor(dialog.colour_by('vdw')['Cs'])
        assert green.green() > green.red()
        dialog.scale.grab()  # drawn without an error
        dialog.colouring.setCurrentIndex(0)
        assert '#f5e9b8' in dialog.buttons['Fe'].styleSheet() and not dialog.legend.isHidden()
        dialog.click('Tc')  # the second click on the same element hides its card
        assert dialog.card.isHidden() and not dialog.buttons['Tc'].isChecked()
    finally:
        dialog.deleteLater()


def test_the_periodic_table_stays_centred_and_comes_back(window):
    # the owner, 2026-12-07: the window wider by the card stays centred where the table was, and is back where it was
    # when the card is closed
    from PySide6.QtWidgets import QApplication

    from azimuth.element_window import ElementsDialog

    dialog = ElementsDialog(window)
    try:
        dialog.show()
        QApplication.processEvents()
        room = dialog.screen().availableGeometry()
        dialog.move(room.center().x() - dialog.frameGeometry().width() // 2, room.top() + 40)
        QApplication.processEvents()
        start, centre = dialog.pos(), dialog.frameGeometry().center().x()
        dialog.click('Rh')
        QApplication.processEvents()
        frame = dialog.frameGeometry()
        assert frame.width() > dialog.table.width() + 100  # the card is there
        inside = room.left() <= frame.left() and frame.right() <= room.right()
        assert abs(frame.center().x() - centre) <= 2 or not inside or frame.width() > room.width() - 2
        dialog.click('Rh')
        QApplication.processEvents()
        # back where it was (a window wider than the offscreen screen of the tests is clamped by a pixel or two)
        assert dialog.card.isHidden() and abs(dialog.pos().x() - start.x()) <= 2 and dialog.pos().y() == start.y()
    finally:
        dialog.deleteLater()


def test_selection_by_rule_and_residues_of_a_pdb(window, app):
    # «Правка → Выделение → Выделить по условию…» on crambin: the count as typed, «Выделить», «Добавить к
    # выделению»; «Выделить остатки целиком»; the menu of an atom names its residue; an edit keeps the residues
    from dataclasses import replace
    from pathlib import Path

    from modules.compass.chemistry.formats import read_pdb

    root = Path(__file__).resolve().parents[1]
    window.load_molecule(read_pdb((root / 'data' / 'protein' / '1crn.pdb').read_text()))
    assert len(window.molecule.residues) == 327
    assert window.chem_actions['select_rule'].text() == 'Выделить по условию…'
    box = window.structure_tool.select_by_rule()
    box.edit.setText('цепь A и остатки 10–12 и остов')
    assert box.count.text() == 'Атомов: 12, остатков: 3'
    box.apply.click()
    assert len(window.viewer.selected) == 12
    box.edit.setText('атом SG')
    box.add.click()
    assert len(window.viewer.selected) == 18
    box.edit.setText('летучие мыши')
    assert box.count.text().startswith('Не понятно')
    box.close()
    window.viewer.set_selection([1])
    assert len(window.structure_tool.select_residues()) == 7  # Thr1
    menu = window.model_menu_tool.atom_menu(1)
    texts = [a.text() for a in menu.actions()]
    assert texts[0] == 'C2 · A:Thr1 CA' and 'Выделить остаток A:Thr1' in texts and 'Выделить цепь A' in texts
    menu.close()
    moved = replace(window.molecule, atoms=tuple(replace(a, x=a.x + 0.5) for a in window.molecule.atoms),
                    residues=None)
    window.model_menu_tool.edit_structure(moved)
    assert window.molecule.residues is not None and window.molecule.residues[1].name == 'CA'


def test_a_new_crystal_from_its_space_group(window, app):
    # «Компас · Кристалл → Файл → Новый кристалл…»: the example NaCl, the fields the system fixes greyed, the
    # multiplicities; a wrong group and two atoms at one point said; «Построить кристалл» opens the crystal
    from modules.compass.actions import crystal_builder_window as module

    box = module.show(window)
    assert box.group.text() == '225' and box.table.rowCount() == 2
    assert box.spins['a'].isEnabled() and not box.spins['b'].isEnabled() and not box.spins['gamma'].isEnabled()
    assert [box.table.item(r, 5).text() for r in range(2)] == ['4a', '4b']  # Wyckoff positions (0.336.0)
    assert box.status.text().startswith('В ячейке: Na4 Cl4 (8 атомов)')
    box.group.setText('xyz')
    assert not box.build_button.isEnabled() and 'Не знаю' in box.about.text()
    box.group.setText('P 63/m m c')
    assert box.spins['c'].isEnabled() and box.spins['gamma'].value() == 120.0
    box.group.setText('225')
    box.table.item(1, 1).setText('0')  # Cl at 0, 1/2, 1/2 — on a copy of Na
    box.table.item(1, 2).setText('1/2')
    assert not box.build_button.isEnabled() and 'одной точке' in box.status.text()
    box.example.setCurrentIndex(box.example.findData('Рутил TiO₂'))
    assert box.status.text().startswith('В ячейке: Ti2 O4')
    built = box.build()
    assert built is not None and window.compass_mode == 'crystal'
    assert sorted(a.symbol for a in window.molecule.atoms).count('Ti') >= 2
    box.close()


def test_a_molecular_crystal_from_a_molecule(window, app):
    # 0.375.0, the owner: «создания своего кристалла молекулярного — делать молекулу и задавать пространственную
    # группу симметрии с параметрами ячейки»: the molecule of the tab as the asymmetric unit of P21/c, the cell fitted
    # (the cell of the example is too small for it), Z and the shortest contact said, the crystal built
    from azimuth.core import Atom, Molecule
    from modules.compass.actions import crystal_builder_window as module

    window.load_molecule(Molecule('вода', (Atom('O', 0.0, 0.0, 0.1173), Atom('H', 0.0, 0.7572, -0.4692),
                                           Atom('H', 0.0, -0.7572, -0.4692))))
    tabs = module.molecule_tabs(window)
    assert tabs and [a[0] for a in tabs[-1][1]] == ['O', 'H', 'H']
    box = module.show(window, tabs[-1])
    assert box.group.text() == 'P 21/c' and box.table.rowCount() == 3 and not box.add_button.isEnabled()
    assert box.centre_row.isVisibleTo(box) and box.packed.z == 4 and box.packed.ratio >= 0.79
    assert 'Z = 4' in box.status.text() and 'перекрываются' not in box.status.text()
    for key in ('a', 'b', 'c'):  # too small: said
        box.spins[key].setValue(2.5)
    assert 'перекрываются' in box.status.text()
    box.fit_cell()
    assert box.packed.ratio >= 0.79
    box.centre[0].setText('0')
    box.centre[1].setText('0')
    box.centre[2].setText('0')
    box.check()  # on the inversion centre of P21/c: water has none — its copy on it
    assert 'перекрываются' in box.status.text()
    box.centre[0].setText('1/4')
    box.centre[1].setText('1/4')
    box.centre[2].setText('1/4')
    box.check()
    built = box.build()
    assert built is not None and window.compass_mode == 'crystal'
    box.example.setCurrentIndex(box.example.findData('Рутил TiO₂'))  # an example: the atoms typed again
    assert box.molecule is None and box.add_button.isEnabled() and not box.centre_row.isVisibleTo(box)
    box.close()


def test_protonation_at_a_ph(window, app):
    # «Построить → Протоны → Протонировать при pH…»: glycine drawn neutral becomes the zwitterion at 7.4 (no
    # change of charge), the cation at pH 1 (+1); undone as one edit
    from modules.compass.chemistry.formats_smiles import from_smiles

    window.load_molecule(from_smiles('NCC(=O)O'))
    window.charge.setValue(0)
    assert window.chem_actions['proton_ph'].text() == 'Протонировать при pH…'
    box = window.structure_tool.protonate_at_ph()
    box.ph.setValue(7.4)
    assert 'первичный амин, pKa 10.6' in box.view.toPlainText() and box.apply_button.isEnabled()
    assert box.chosen()
    assert window.molecule.formula == 'C2H5NO2' and window.charge.value() == 0
    assert not box.apply_button.isEnabled()  # already the form of that pH
    box.ph.setValue(1.0)
    assert box.chosen()
    assert window.molecule.formula == 'C2H6NO2' and window.charge.value() == 1
    box.close()


def test_tautomers_open_as_a_set_of_structures(window, app, tmp_path, monkeypatch):
    # «Построить → Протоны → Таутомеры (RDKit)…»: 2-hydroxypyridine — its tautomers in 3D opened as a set
    # (2-pyridone among them); without RDKit nothing is done
    import pytest

    from modules.compass.chemistry import embed3d
    from modules.compass.chemistry.formats_smiles import from_smiles

    assert window.chem_actions['tautomers'].text() == 'Таутомеры (RDKit)…'
    monkeypatch.setattr(window.opening_tool, 'rdkit_python', lambda: None)
    window.load_molecule(from_smiles('Oc1ccccn1'))
    assert window.structure_tool.show_tautomers(tmp_path) is None
    python = embed3d.find_python(None)
    if python is None:
        pytest.skip('no Python with RDKit on this computer')
    monkeypatch.setattr(window.opening_tool, 'rdkit_python', lambda: python)
    opened = []
    monkeypatch.setattr(window.opening_tool, 'open_path', lambda path: opened.append(path))
    target = window.structure_tool.show_tautomers(tmp_path)
    assert target is not None and opened == [str(target)]
    text = target.read_text(encoding='utf-8')
    assert 'O=c1cccc[nH]1' in text and text.count('$$$$') >= 2


def test_a_stereocentre_turned_over_from_its_menu(window, app, monkeypatch):
    # 0.335.0: the menu of a stereocentre offers «Обратить центр (S → R)»; done, the label changes, no warning of a
    # configuration turned (it was asked), undone as one edit
    from tests.compass.test_stereo import records

    alanine = next(m for m, _ in records() if m.title == 'alanine')
    window.load_molecule(alanine)
    said = []
    monkeypatch.setattr(window, 'notify', lambda text, ms=8000: said.append(text))
    menu = window.model_menu_tool.atom_menu(1)
    item = next(a for a in menu.actions() if a.text().startswith('Обратить центр'))
    assert item.text() == 'Обратить центр (S → R)'
    item.trigger()
    menu.close()
    from modules.compass.chemistry import stereo

    assert stereo.assign(window.molecule).centres[1] == 'R'
    assert said and said[-1].startswith('C2: S → R.') and '⚠' not in said[-1]
    window.viewer.set_selection([0, 1])
    assert window.structure_tool.invert_centre() is None and said[-1] == 'Выделите один стереоцентр.'


def test_the_open_area_of_the_atoms(window, app, tmp_path):
    # «Инструменты → Объём и площадь поверхности…»: the area atom by atom, the probe, the selection both ways
    from azimuth.core import read_xyz

    window.load_molecule(read_xyz('4\nпероксид\nO 0 0 0\nO 1.45 0 0\nH -0.32 0.94 0\nH 1.77 0 0.94'), record=False)
    box = window.structure_tool.show_molecular_size()
    assert box.table.rowCount() == 4 and 'зонд 1,4 Å' in box.summary.text()
    whole = box.size['sasa']
    window.viewer.set_selection([0, 2])  # picked on the model
    assert box.chosen() == [0, 2] and 'Выбрано атомов: 2' in box.total.text()
    box.table.clearSelection()
    row = next(r for r in range(4) if box.table.item(r, 0).text() == 'O2')
    box.table.selectRow(row)
    assert list(window.viewer.selected) == [1]  # and in the table
    volume = box.size['volume']
    box.probe.setValue(2.0)
    assert box.size['sasa'] > whole and box.size['volume'] == volume and box.chosen() == [1]
    lines = box.save_csv(tmp_path / 'sasa').read_text(encoding='utf-8').splitlines()
    assert lines[0].startswith('atom,element') and lines[2].startswith('2,O,1.52,2,') and len(lines) == 5
    window.load_molecule(read_xyz('2\nпара\nPm 0 0 0\nAm 3 0 0'), record=False)
    assert box.follow() or box.table.rowCount() == 2
    assert 'взято 1,8 Å: Pm' in box.summary.text()
    assert window.structure_tool.show_molecular_size() is box  # one window
    box.close()
