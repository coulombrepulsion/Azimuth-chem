"""Window tests — Sextant: inputs, tasks, runs, the job window, installation (split from test_gui.py on 2026-11-08;
the server, the queues and the setup — test_gui_sextant_*.py)."""

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers
from tests.fake_programs import program_script
from modules.sextant import install_actions as install_actions_module


def test_default_workflow(window):
    assert 'B3LYP D3BJ def2-SVP Opt Freq' in window.preview.toPlainText()  # D3(BJ) by default (BETA_PLAN)
    assert window.export_button.isEnabled()
    window.demo_output()
    assert window.energy_table.rowCount() == 2
    assert window.frequency_table.rowCount() == 9
    assert 'УЧЕБНЫЙ ПРИМЕР' in window.output_source.text()


def test_invalid_edit_disables_export(window):
    window.table.item(0, 1).setText('invalid')
    assert not window.export_button.isEnabled()
    assert not window.preview.toPlainText()
    window.table.item(0, 1).setText('0')
    assert window.export_button.isEnabled()


def test_spin_validation_in_ui(window):
    window.spin.setValue(2)
    assert not window.export_button.isEnabled()
    window.charge.setValue(1)
    assert window.export_button.isEnabled()


@pytest.mark.parametrize('kind', ['mopac', 'xtb'])
def test_start_with_mopac_or_xtb_chosen_makes_an_input(window, app, kind):
    # the user — with MOPAC kept from the last time, Sextant said at once «Метод, базис или задача не
    # поддерживаются» until another program was chosen and back: the list of basis sets (of methods for xtb) was empty
    from azimuth.core import BASES, METHODS

    saved = window.preferences.value('sextant_program')
    window.preferences.setValue('sextant_program', kind)
    another = Studio(example=True, probe_machine=False)
    try:
        assert another.program_kind() == kind
        calc = another.calculation()
        assert calc.basis in BASES and calc.method in METHODS
        another.input_tool.refresh_input()
        assert another.input_error.isHidden() and another._generated
    finally:
        another.dirty = False
        another.close()
        window.preferences.setValue('sextant_program', saved or 'orca')


def test_input_echo_is_the_starting_geometry():
    from modules.spectrum.readers.orca import read_output

    text = (
        'ORCA\n|  1> ! HF Opt\n|  2> * xyz 0 1\n|  3> O 0 0 0\n|  4> H 1.10 0 0.30\n|  5> H -1.10 0 0.30\n|  6> *\n'
        'GEOMETRY OPTIMIZATION CYCLE 1\nCARTESIAN COORDINATES (ANGSTROEM)\n---\nO 0 0 0\nH 1.1 0 0.3\nH -1.1 0 0.3\n\n'
        'FINAL SINGLE POINT ENERGY -75\n'
    )
    out = read_output(text)
    assert [a.position for a in out.initial_geometry.atoms] == [(0, 0, 0), (1.1, 0, 0.3), (-1.1, 0, 0.3)]
    assert read_output('ORCA\n|  1> * xyzfile 0 1 a.xyz\n').initial_geometry is None


def test_sextant_runs_a_program(window, app, tmp_path, monkeypatch):
    # «Программа» xtb, its command in the preview, the run of a fake xtb (it prints the xtb 6.6.1
    # single point of the cclib data and writes charges, wbo and the coordinate file it names next to it),
    # the result opened in Spectrum;
    # a missing program is refused with a message and nothing is started
    import sys
    import time

    data = Path(__file__).parents[1] / 'data' / 'xtb' / 'dvb_sp'
    fake = tmp_path / 'bin' / 'xtb'
    fake.parent.mkdir()
    fake = program_script(
        fake,
        f'#!{sys.executable}\nimport shutil, sys\n'
        f'assert sys.argv[1].endswith(".xyz") and sys.argv[2:4] == ["--gfn", "2"]\n'
        f'for name in ("charges", "wbo", "dvb_sp.xyz"):\n    shutil.copy({str(data)!r} + "/" + name, name)\n'
        f'sys.stdout.write(open({str(data / "dvb_sp.out")!r}).read())\n'
    )
    saved = window.preferences.value('sextant_program')
    configured = {'xtb': str(fake), 'orca': None}
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: configured[kind])
    try:
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('xtb'))
        assert not window.method.isEnabled() and not window.basis.isEnabled() and window.cores.isEnabled()
        assert re.search(r'xtb \S+_GFN2-xTB\.xyz --gfn 2 --chrg 0 --uhf 0 --ohess --cycles 100 -P 2', window.preview.toPlainText())
        assert window.found_program == fake and window.run_button.isEnabled()
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        job = window.run_tool.run_calculation()
        assert job is not None and window.stop_button.isEnabled() and not window.run_button.isEnabled()
        assert job.spec.output.with_suffix('.xyz').read_text(encoding='utf-8') == window.coordinate_tool.table_molecule().xyz()
        end = time.monotonic() + 30
        while window.run_tool.poll_job() is None:
            assert time.monotonic() < end, 'the fake xtb did not finish'
            app.processEvents()
            time.sleep(0.05)
        assert not window.job_timer.isActive() and not window.stop_button.isEnabled()
        assert 'завершён' in window.run_status.text()
        # a single point without spectra is looked at in Compass, in the tab it was started from; the
        # section does not change by itself at the end — «Перейти в Компас» of the window goes there
        assert window.stack.currentIndex() == 1 and window.output.program == 'xtb 6.6.1'
        assert len(window.documents) == 1 and window.result_properties.bond_kind == 'Wiberg'
        jw = window.job_window  # the stages passed and where to look at the result
        assert 'scf' in jw.stage_keys and not jw.stages.isHidden() and 'сошлось' in jw.stages.text()
        assert jw.spectrum_button.isHidden() and not jw.compass_button.isHidden()
        assert window.run_tool.go_to_result('compass') == 'compass' and window.stack.currentIndex() == 0
        window.navigate(1)
        assert window.task.property('quail_center')  # the choice is drawn centred
        assert window.output.energies == (-26.425939358406,)  # the TOTAL ENERGY of the cclib run
        assert window.output.properties.bond_kind == 'Wiberg'  # wbo was read next to the output

        configured['xtb'] = None
        monkeypatch.setattr('modules.sextant.runner.find_program', lambda kind, configured=None: None)
        errors = []
        monkeypatch.setattr(window, 'error', lambda exc: errors.append(str(exc)))
        jobs = Path(window.run_tool.jobs_root())  # the calculations of the project of the molecule (0.249.48)
        before = list(jobs.iterdir())
        assert window.run_tool.run_calculation() is None and errors and 'не найдена' in errors[0]
        assert list(jobs.iterdir()) == before
    finally:
        window.program.setCurrentIndex(0)
        if saved is None:
            window.preferences.remove('sextant_program')
        else:
            window.preferences.setValue('sextant_program', saved)


def test_sextant_psi4_solvent_and_dispersion(window, monkeypatch):
    # the preview follows the program, the solvent and the dispersion; what a program cannot do is
    # shown as an error and the run button is off; xtb switches the dispersion off; the chosen program's file;
    # Gaussian is not in the list (0.358.0: its outputs are read, its calculations not run)
    saved = window.preferences.value('sextant_program')
    try:
        window.navigate(1)
        assert window.program.findData('gaussian') < 0
        window.program.setCurrentIndex(window.program.findData('psi4'))
        window.solvent.setCurrentIndex(window.solvent.findData('water'))
        window.dispersion.setCurrentIndex(window.dispersion.findData('D3BJ'))
        assert window.calculation().solvent == 'water' and window.calculation().dispersion == 'D3BJ'
        assert not window.input_error.isHidden() and not window.run_button.isEnabled()  # no PCM gradients in Psi4
        window.dispersion.setCurrentIndex(window.dispersion.findData('D4'))
        assert not window.input_error.isHidden()
        window.solvent.setCurrentIndex(0)
        assert not window.input_error.isHidden() and 'D4' in window.input_error.text()  # no D4 in Psi4 1.11 either
        window.dispersion.setCurrentIndex(window.dispersion.findData('D3BJ'))
        assert window.input_error.isHidden() and "frequency('b3lyp-d3bj')" in window.preview.toPlainText()
        assert window.task.findText('ЯМР (экранирование)') < 0  # Psi4 does not offer what it cannot do
        window.task.setCurrentIndex(window.task.findText('Спектр UV-Vis (TD-DFT)'))
        assert 'tdscf_states 10' in window.preview.toPlainText()
        written = []
        monkeypatch.setattr(window, 'save_text', lambda title, pattern, text, name: written.append((pattern, text, name)))
        window.input_tool.export_program_input()
        # the file is named after the calculation
        assert written[0][2] == 'H2O_B3LYP_def2-SVP.dat' and "energy('td-b3lyp-d3bj')" in written[0][1]
        window.program.setCurrentIndex(window.program.findData('xtb'))
        assert not window.dispersion.isEnabled() and not window.method.isEnabled()
        window.task.setCurrentIndex(window.task.findText('Оптимизация'))
        window.solvent.setCurrentIndex(window.solvent.findData('chloroform'))
        assert '--opt --alpb chcl3' in window.preview.toPlainText() and window.input_error.isHidden()
    finally:
        window.program.setCurrentIndex(0)
        window.solvent.setCurrentIndex(0)
        window.dispersion.setCurrentIndex(0)
        if saved is None:
            window.preferences.remove('sextant_program')
        else:
            window.preferences.setValue('sextant_program', saved)


def test_reaction_path_window_and_neb_input(window, app, tmp_path):
    # the end renumbered and laid on the start, IDPP images in the steps drawer, the XYZ frames, ORCA
    # NEB-CI in Sextant with end.xyz; the other programs refuse the task
    from math import cos, radians, sin, sqrt

    from modules.compass.chemistry.formats import read_xyz_frames
    from modules.sextant import inputs
    from azimuth.core import NEB_TASK, Atom, Molecule

    def ethane(turn):
        r = sqrt(1.09 ** 2 - 0.36 ** 2)
        atoms = [Atom('C', 0, 0, -0.765), Atom('C', 0, 0, 0.765)]
        atoms += [Atom('H', r * cos(radians(120 * k)), r * sin(radians(120 * k)), -1.125) for k in range(3)]
        atoms += [Atom('H', r * cos(radians(120 * k + 60 + turn)), r * sin(radians(120 * k + 60 + turn)), 1.125) for k in range(3)]
        return Molecule('ethane', tuple(atoms))

    show_model(window, app)
    window.dirty = False
    window.load_molecule(ethane(0))
    end = ethane(60)
    shuffled = Molecule('eclipsed', tuple(end.atoms[i] for i in (2, 0, 7, 1, 6, 5, 4, 3)))
    w = window.compass_dialogs.path()
    from azimuth.controls import ExpandingButton

    buttons = [b for b in w.findChildren(ExpandingButton)]
    assert buttons and not any(b.foldable for b in buttons)  # only icons: the window keeps its size (0.365.0)
    assert w.set_end(shuffled, 'eclipsed.xyz') and 'RMSD' in w.end_label.text()
    assert [a.symbol for a in w.end.atoms] == [a.symbol for a in window.molecule.atoms]
    w.images.setValue(4)
    frames = w.build()
    assert len(frames) == 6 and window.browsing and len(window.drawer.steps) == 6
    saved = w.save_xyz(tmp_path / 'path.xyz')
    assert len(read_xyz_frames((tmp_path / 'path.xyz').read_text(encoding='utf-8'))) == 6 and saved
    window.trajectory_tool.set_trajectory_open(False)
    w.to_sextant()
    try:
        assert window.stack.currentIndex() == 1 and window.program_kind() == 'orca'
        text = window.preview.toPlainText()
        assert '! B3LYP D3BJ def2-SVP NEB-CI TightSCF' in text and 'neb_end_xyzfile "end.xyz"' in text and 'nimages 4' in text
        assert '# end.xyz' in text and window.input_error.isHidden()
        calc = window.calculation()
        assert calc.task == NEB_TASK
        files = inputs.input_files('orca', window.coordinate_tool.table_molecule(), calc, (), window.input_tool.neb_settings())
        assert len(files) == 2 and next(iter(files)).endswith('.inp') and 'end.xyz' in files and files['end.xyz'].startswith('8\n')
        for kind in ('psi4', 'xtb'):
            with pytest.raises(ValueError):
                inputs.input_files(kind, window.coordinate_tool.table_molecule(), calc)
        window.neb_end = None
        window.input_tool.refresh_input()
        assert not window.input_error.isHidden() and 'конечную структуру' in window.input_error.text()
    finally:
        window.task.setCurrentIndex(window.task.findText('Оптимизация + частоты'))
        window.program.setCurrentIndex(0)


def test_sextant_offers_open_mpi(window, monkeypatch, tmp_path):
    # ORCA on 2 processes without mpirun — the «Установить Open MPI…» button; one process or an
    # mpirun found — no button; the dialog asks first (the test answer is «No»: nothing is installed)

    orca = tmp_path / 'orca_6' / 'orca'
    orca.parent.mkdir()
    orca = program_script(orca, '')
    (orca.parent / 'orca_scf').write_text('')
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(orca) if kind == 'orca' else None)
    monkeypatch.setattr('modules.sextant.runner.find_mpirun', lambda *a, **k: None)
    window.program.setCurrentIndex(window.program.findData('orca'))
    window.run_tool.refresh_program_path()
    window.cores.setValue(2)
    window.input_tool.refresh_input()
    assert window.mpi_button.isVisibleTo(window.mpi_button.parentWidget())
    window.cores.setValue(1)
    assert not window.mpi_button.isVisibleTo(window.mpi_button.parentWidget())
    from PySide6.QtWidgets import QMessageBox

    asked = []
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: asked.append(a[1]) or QMessageBox.StandardButton.No)
    assert window.run_tool.install_tools_dialog(('openmpi',)) is None and window.install_job is None and asked
    window.cores.setValue(2)


def test_install_menu_offers_mopac_and_ticks_what_is_missing(window, monkeypatch, tmp_path):
    # the menu item asks which
    # programs — MPI, xtb, CREST (not on Windows), MOPAC; those not found are ticked, a found one says «уже есть»
    from modules.sextant import runner

    xtb = tmp_path / 'xtb.exe'
    monkeypatch.setattr(runner, 'find_mpirun', lambda *a, **k: None)
    monkeypatch.setattr(runner, 'find_program', lambda kind, configured=None, **k: xtb if kind == 'xtb' else None)
    started = []
    monkeypatch.setattr(window.install_tool, 'start_install', lambda packages: started.append(packages) or 'job')
    tool = window.install_tool
    from modules.sextant import install_tools

    monkeypatch.setattr(install_tools, 'qe_program', lambda *a, **k: None)
    offered = [p for p, _, _ in tool.offered()]
    # + Quantum ESPRESSO (on Windows — the build of MSYS2), not ticked by itself
    # CP2K — conda-forge on Linux; Homebrew on a Mac; on Windows the build of MSYS2 (0.249.20)
    gxtb = ['mace', 'aimnet2'] + (['gxtb'] if install_tools.gxtb_file() is not None else [])  # 0.371.0, 0.370.0
    gxtb += ['critic2'] if install_tools.critic2_installable() else []  # 0.373.0
    assert offered == (['openmpi', 'xtb', 'mopac', 'qe', 'psi4', 'pyscf', 'veloxchem', 'cp2k'] + gxtb if os.name == 'nt'  # PySCF, Psi4 everywhere
                       else ['openmpi', 'xtb', 'crest', 'mopac', 'qe', 'nwchem', 'psi4', 'pyscf', 'veloxchem', 'dftbplus', 'sparrow', 'gpaw', 'siesta', 'cp2k'] + gxtb)
    assert window.run_tool.install_tools_dialog(chosen=('mopac',)) == 'job' and started == [('mopac',)]
    from PySide6.QtWidgets import QCheckBox

    ticks = {t.text(): t for t in tool.choice_box.findChildren(QCheckBox)}
    assert any('MOPAC' == text for text in ticks) and any(text.startswith('xtb') and 'уже есть' in text for text in ticks)
    if os.name != 'nt':
        assert any(text.startswith('Quantum ESPRESSO') for text in ticks)
    assert window.run_tool.install_tools_dialog(chosen=()) is None and started == [('mopac',)]  # nothing ticked
    # by itself the menu ticks only xtb and MOPAC (not found); the large ones say their size
    from PySide6.QtWidgets import QDialog

    monkeypatch.setattr(QDialog, 'exec', lambda self: QDialog.DialogCode.Rejected)
    assert window.run_tool.install_tools_dialog() is None and started == [('mopac',)]
    ticked = {t.text() for t in tool.choice_box.findChildren(QCheckBox) if t.isChecked()}
    assert ticked == {'MOPAC'}  # xtb is there already
    if os.name != 'nt':
        texts = [t.text() for t in tool.choice_box.findChildren(QCheckBox)]
        assert any(t.startswith('Quantum ESPRESSO — ≈ 280') for t in texts) and 'CREST' in texts
    # each program says what it is in its «?»; ORCA — not installed from here: a link to the site of its authors
    assert set(tool.helps) == set(offered) | {'orca', 'gamess'}  # 0.374.2: GAMESS — a link too
    # 0.374.2 (the owner: «окно очень высокое … разбить по вкладкам»): three tabs, each program on its own
    tabs = tool.choice_tabs
    assert [tabs.tabText(k) for k in range(tabs.count())] == ['Быстрые методы', 'DFT и ab initio', 'Кристаллы']
    assert install_actions_module.tab_of('xtb') == 0 and install_actions_module.tab_of('orca') == 1
    assert install_actions_module.tab_of('qe') == 2 and install_actions_module.tab_of('critic2') == 2
    assert all(install_actions_module.tab_of(p) is not None for p in offered)
    assert 'GFN' in tool.helps['xtb'].help and 'регистрации' in tool.helps['orca'].help
    from PySide6.QtGui import QDesktopServices

    from modules.sextant import install_actions

    opened = []
    monkeypatch.setattr(QDesktopServices, 'openUrl', staticmethod(lambda url: opened.append(url.toString()) or True))
    tool.orca_site.click()
    tool.gamess_site.click()
    assert opened == [install_actions.ORCA_SITE, install_actions.GAMESS_SITE]
    assert 'регистрации' in tool.helps['gamess'].help


def test_the_bin_of_a_program_in_the_install_menu(window, monkeypatch, tmp_path):
    """0.357.0 (the owner: «кнопку удалить в виде иконки, чтоб ненужные программы там же и удалять с компьютера»): on
    for what Azimuth installed into its .tools, off with the reason for a program of the computer, none for one not
    there; the question first, then the removal as a job, the choice closed."""
    from PySide6.QtWidgets import QDialog, QMessageBox

    from azimuth import quill
    from modules.sextant import install_tools, runner

    mine, theirs = tmp_path / '.tools' / 'calc', tmp_path / 'brew' / 'crest'
    monkeypatch.setattr(runner, 'find_mpirun', lambda *a, **k: None)
    monkeypatch.setattr(runner, 'find_program', lambda kind, configured=None, **k:
                        {'xtb': mine / 'bin' / 'xtb', 'crest': theirs}.get(kind))
    monkeypatch.setattr(install_tools, 'qe_program', lambda *a, **k: None)
    monkeypatch.setattr(install_tools, 'cp2k_program', lambda *a, **k: None)
    monkeypatch.setattr(install_tools, 'installed_here', lambda package, root=None: mine if package == 'xtb' else None)
    monkeypatch.setattr(QDialog, 'exec', lambda self: QDialog.DialogCode.Rejected)
    tool = window.install_tool
    tool.choose_packages()
    buttons = tool.remove_buttons
    assert buttons['xtb'].isEnabled() and str(mine) in buttons['xtb'].toolTip()
    if os.name != 'nt':
        assert not buttons['crest'].isEnabled() and 'не Азимутом' in buttons['crest'].toolTip()
    assert 'mopac' not in buttons  # not on this computer: nothing to remove
    started, asked = [], []
    monkeypatch.setattr(tool, '_start_install', lambda packages, remove=False: started.append((packages, remove)) or 'job')
    monkeypatch.setattr(quill, 'question', lambda *a, **k: asked.append(a[2]) or QMessageBox.StandardButton.No)
    assert tool.remove_program('xtb') is None and not started and 'Удалить xtb' in asked[0]
    monkeypatch.setattr(quill, 'question', lambda *a, **k: QMessageBox.StandardButton.Yes)
    assert tool.remove_program('xtb') == 'job' and started == [(('xtb',), True)]
    assert tool.remove_program('mopac') is None  # not installed by Azimuth


def test_sextant_job_window_and_options(window, app, tmp_path, monkeypatch):
    # the methods and basis sets follow the program (Psi4: no ωB97X-D3; ORCA: it has) under family headers; solvent, dispersion and memory in a non-modal dialog with a summary on the
    # page; a started calculation opens its own window (minimized and restored with the main window), the run
    # button is off and painted grey (QPushButton#primary:disabled), «Остановить» stops it
    import sys
    import time

    from azimuth.app import STYLE as style

    saved = window.preferences.value('sextant_program')
    try:
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('psi4'))
        methods = [window.method.itemData(i) for i in range(window.method.count())]
        assert 'ωB97X-D3' not in methods and window.method.currentData() == 'B3LYP'
        header = window.method.model().item(0)
        assert window.method.itemData(0) is None and not header.isEnabled()  # «Хартри — Фок»: a header
        window.basis.setCurrentIndex(window.basis.findData('6-31G**'))
        assert '  basis 6-31g**\n' in window.preview.toPlainText()
        window.program.setCurrentIndex(window.program.findData('orca'))
        methods = [window.method.itemData(i) for i in range(window.method.count())]
        assert 'ωB97X-D3' in methods and 'ωB97X-D' not in methods and window.basis.currentData() == '6-31G**'
        dialog = window.show_options()
        assert dialog.isVisible() and not dialog.isModal()
        window.solvent.setCurrentIndex(window.solvent.findData('water'))
        window.dispersion.setCurrentIndex(window.dispersion.findData('D3BJ'))
        assert 'CPCM(Water)' in window.preview.toPlainText() and 'D3BJ' in window.preview.toPlainText()
        # the solvent is in the form; the dispersion — in the section «Задача» of the dialog by default (setup_rows)
        assert not dialog.isAncestorOf(window.solvent) and dialog.isAncestorOf(window.dispersion)
        assert 'заряд ' not in window.options_summary.text()  # in the card of the molecule
        window.method.setCurrentIndex(window.method.findData('M06-2X'))
        assert not window.dispersion.isEnabled() and window.calculation().dispersion == ''
        assert window.preview.toPlainText().splitlines()[1].startswith('! M062X 6-31G** ')
        dialog.close()
        window.solvent.setCurrentIndex(0)
        window.dispersion.setCurrentIndex(0)
        assert 'QPushButton#primary:disabled' in style

        fake = tmp_path / 'bin' / 'xtb'
        fake.parent.mkdir()
        fake = program_script(fake, f'#!{sys.executable}\nimport time\nprint("xtb started", flush=True)\ntime.sleep(60)\n')
        monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(fake) if kind == 'xtb' else None)
        monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
        window.program.setCurrentIndex(window.program.findData('xtb'))
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        job = window.run_tool.run_calculation()
        jw = window.job_window
        assert job is not None and jw.isVisible() and jw.isWindow() and not window.run_button.isEnabled()
        assert 'xtb' in jw.heading.text() and str(job.spec.folder) not in jw.details.text() and jw.bar.maximum() == 0
        from modules.sextant.job_window import subscript

        assert subscript(window.coordinate_tool.table_molecule().formula) in jw.heading.text()  # H₂O, C₆H₆
        assert subscript('C6H12O6') == 'C₆H₁₂O₆' and not hasattr(jw, 'log')  # no copy of the output any more
        assert not hasattr(jw, 'minimize_button') and jw.compass_button.isHidden() and jw.spectrum_button.isHidden()
        assert window.job_window_button.isHidden()  # the calculation is a panel of the card, no «Окно расчёта»
        top = window.window()
        top.showMinimized()
        app.processEvents()
        if top.isMinimized():  # some platforms (offscreen) keep the state; then the window follows
            assert jw.isMinimized() and jw.followed
            top.showNormal()
            app.processEvents()
            assert not jw.isMinimized()
        window.run_tool.stop_calculation()
        end = time.monotonic() + 15
        while window.run_tool.poll_job() is None:
            assert time.monotonic() < end, 'the fake xtb was not stopped'
            app.processEvents()
            time.sleep(0.05)
        assert 'остановлен' in jw.status.text() and jw.bar.maximum() == 1 and window.run_button.isEnabled()
        # next to the button only the time, the status in its tooltip; the output file itself, followed
        assert 'остановлен' in window.run_time.toolTip() and 'остановлен' not in window.run_time.text()
        assert window.run_time.text() and not window.run_time.isHidden()
        with open(job.spec.output, 'a', encoding='utf-8') as f:  # the fake may be stopped before it prints anything
            f.write('xtb started\n')
        out = window.run_tool.open_output()
        assert out is not None and out.isVisible() and 'xtb started' in out.view.toPlainText()
        with open(job.spec.output, 'a', encoding='utf-8') as f:
            f.write('one more line\n')
        assert out.refresh() and out.view.toPlainText().rstrip().endswith('one more line')
        assert not out.refresh()  # nothing new
        out.find.setText('started')
        assert out.find_next()
        out.close()
        jw.close_button.click()
        assert not jw.isVisible() and jw.parked and window.show_job_window().isVisible() and not jw.parked
        jw.hide()
        # with Sextant on screen the calculation is a card in the place of the input file («Входной файл»
        # brings the file back, «Окно расчёта» the calculation); elsewhere a window that the hourglass of the hub opens;
        # back in Sextant the window closes and the card is in its place again
        window.show()
        window.navigate(1)
        app.processEvents()
        assert window.sextant_shown()
        assert window.show_job_window() is jw and jw.docked and not jw.isWindow() and window.job_slot.isAncestorOf(jw)
        assert jw.isVisible() and jw.close_button.isHidden() and not jw.input_button.isHidden() and not jw.parked
        assert window.preview_card.isHidden() and not window.job_slot.isHidden() and window.job_window_button.isHidden()
        # 0.249.5: stop, output and the folder of the calculation in the row of «Запустить расчёт»; the results and
        # «Входной файл» at the bottom inside the card
        assert jw.controls.parentWidget() is window.job_controls_slot and jw.controls.isVisible()
        assert jw.frame.isAncestorOf(jw.input_button) and jw.frame.isAncestorOf(jw.compass_button)
        assert not hasattr(window, 'jobs_folder_button')
        jw.input_button.click()  # the file back, the calculation goes on
        assert jw.controls.isVisible()  # «Остановить» stays at hand with the file shown
        assert not window.preview_card.isHidden() and window.job_slot.isHidden() and not window.job_window_button.isHidden()
        assert window.preview_card.isAncestorOf(window.job_window_button)  # on the card of the input file
        window.job_window_button.click()
        assert window.preview_card.isHidden() and not window.job_slot.isHidden()
        window.navigate(0)  # leaving Sextant: out of its place and hidden; the hourglass stands for it
        assert not jw.docked and jw.isWindow() and not jw.isVisible() and jw.parked
        assert window.show_job_window().isVisible() and jw.isWindow() and not jw.close_button.isHidden()
        assert jw.input_button.isHidden()
        assert jw.controls.parentWidget() is jw.frame  # a window of its own: the group at its bottom
        window.navigate(1)
        assert jw.docked and jw.isVisible() and not jw.isWindow() and not jw.parked and window.preview_card.isHidden()
        # the second mode («Вид → Расчёт в отдельном окне», kept): in Sextant too a window of its own, the input
        # file stays in its place; the section changed and back — the window stays as it is
        assert window.job_window_mode() == 'card'
        assert window.set_job_window_mode(True) == 'window' and window.job_window_mode() == 'window'
        assert not jw.docked and jw.isWindow() and jw.isVisible() and not window.preview_card.isHidden()
        assert window.job_slot.isHidden() and window.show_job_window() is jw and jw.isWindow()
        assert window.job_follow() == 'window' and jw.isWindow() and jw.isVisible()
        window.navigate(0)
        window.navigate(1)
        assert jw.isWindow() and not window.preview_card.isHidden()
        assert window.set_job_window_mode('card') == 'card' and jw.docked and window.preview_card.isHidden()
        window.hide()
    finally:
        window.program.setCurrentIndex(0)
        if saved is None:
            window.preferences.remove('sextant_program')
        else:
            window.preferences.setValue('sextant_program', saved)


def test_sextant_edited_input_is_checked_and_run(window, app, tmp_path, monkeypatch):
    # the input file is edited in its panel; «Запустить расчёт» checks it (a mistake: the lines are tinted and
    # the user is asked; «Исправить» starts nothing), the edited text is what runs; «Собрать заново» brings the
    # generated one back; xtb stays read-only. The card: the mark of the program, its name and a tick, no path; the
    # two columns of the page start level
    import time

    orca = tmp_path / 'orca_6' / 'orca'
    orca.parent.mkdir()
    orca = program_script(orca, 'import sys\nsys.exit(1)\n')  # ends with an error at once: no result to open
    (orca.parent / 'orca_scf').write_text('')
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(orca) if kind == 'orca' else None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    saved = window.preferences.value('sextant_program')
    try:
        show_model(window, app)
        window.navigate(1)
        app.processEvents()
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.cores.setValue(1)
        window.run_tool.refresh_program_path()
        assert window.program_path.text() == 'ORCA' and not window.program_found.isHidden()
        assert str(orca) in window.program_path.toolTip() and not window.program_badge.pixmap().isNull()
        # the card of the molecule heads the right column, level with the setup; the input file below it
        assert window.calc_card.mapTo(window, QPoint(0, 0)).y() == \
            window.program.parentWidget().mapTo(window, QPoint(0, 0)).y()
        assert window.preview.mapTo(window, QPoint(0, 0)).y() > window.calc_card.mapTo(window, QPoint(0, 0)).y()
        generated = window.preview.toPlainText()
        assert not window.preview.isReadOnly() and not window.input_edited and window.input_edited_row.isHidden()
        window.preview.setPlainText(generated.rstrip().rsplit('\n', 1)[0] + '\n')  # the closing «*» removed
        assert window.input_edited and not window.input_edited_row.isHidden()
        asked = []
        monkeypatch.setattr(window.input_tool, 'confirm_input_problems', lambda problems: asked.append(problems) or False)
        assert window.run_tool.run_calculation() is None and window.job is None and asked
        assert any('*' in p.text for p in asked[0]) and window.preview.extraSelections()
        window.preview.setPlainText(generated + '# my own line\n')
        asked.clear()
        job = window.run_tool.run_calculation()
        assert job is not None and not asked and '# my own line' in job.spec.output.with_suffix('.inp').read_text(encoding='utf-8')
        assert 'вручную' in window.job_window.details.text()
        end = time.monotonic() + 15
        while window.run_tool.poll_job() is None:
            assert time.monotonic() < end, 'the fake orca did not finish'
            app.processEvents()
            time.sleep(0.05)
        assert window.input_edited and '# my own line' in window.preview.toPlainText()  # kept after the run
        window.charge.setValue(1)
        window.spin.setValue(2)
        assert 'изменились' in window.input_edited_note.text()  # the settings moved on, the file did not
        window.charge.setValue(0)
        window.spin.setValue(1)
        edit = window.input_tool.stored_input_edit()
        assert edit is not None and window.input_tool.reset_input() == generated and not window.input_edited
        window.input_tool.restore_input_edit(edit)
        assert window.input_edited and window.preview.toPlainText() == edit[0]
        window.program.setCurrentIndex(window.program.findData('xtb'))
        assert not window.input_edited and window.preview.isReadOnly() and window.input_tool.edited_input() is None
        window.job_window.hide()
    finally:
        window.program.setCurrentIndex(0)
        if saved is None:
            window.preferences.remove('sextant_program')
        else:
            window.preferences.setValue('sextant_program', saved)
        window.dirty = False


def test_job_window_shows_the_way_and_the_problem(window, app):
    # «Ход расчёта» over the stages; a failure — what it is and what it may come from, under them
    jw = window.job_window
    jw.begin('H₂O')
    assert jw.stages_title.isHidden() and jw.problem.isHidden()
    jw.add_stage('setup', 'Входной файл прочитан, базис построен')
    assert not jw.stages_title.isHidden() and jw.stages_title.text() == 'Ход расчёта'
    assert jw.show_problems([('Не хватило памяти.', 'Увеличьте память.')])
    assert not jw.problem.isHidden() and 'Не хватило памяти.' in jw.problem.text()
    jw.begin('H₂O')
    assert jw.problem.isHidden() and jw.stages_title.isHidden()


def test_open_an_input_file_in_sextant(window, app, tmp_path):
    # an ORCA input opened in Sextant — the molecule, the program, the method, the basis, the task, the charge and
    # multiplicity, and the file itself kept as the edited input; the title of the file on one line
    show_model(window, app)
    window.confirm_replace = lambda: True
    path = tmp_path / 'oh.inp'
    path.write_text('! PBE0 def2-TZVP Opt TightSCF\n%pal nprocs 3 end\n* xyz 0 2\nO 0 0 0\nH 0 0 0.97\n*\n', encoding='utf-8')
    assert window.input_tool.open_input_file(str(path)) == 'orca'
    calc = window.calculation()
    assert window.molecule.formula == 'HO' and (calc.method, calc.basis, calc.task) == ('PBE0', 'def2-TZVP', 'Оптимизация')
    assert (calc.charge, calc.multiplicity) == (0, 2) and window.stack.currentIndex() == 1
    assert window.input_edited and '%pal nprocs 3 end' in window.preview.toPlainText()
    assert window.input_tool.edited_input().startswith('! PBE0 def2-TZVP Opt')
    assert not window.preview_title.wordWrap()
    window.input_tool.reset_input()
    window.navigate(0)


def test_dummy_atom_in_compass_and_sextant(window, app):
    # the dummy atom X — in the periodic table, drawn as a small point with a dashed ring, in the coordinates
    # as X; Sextant leaves it out of the input file and of the constraints
    from modules.compass.panels.periodic import PeriodicTable

    show_model(window, app)
    window.confirm_replace = lambda: True
    table = PeriodicTable('C', window)
    assert 'X' in table.buttons
    table.close()
    mol = read_xyz('4\nw\nO 0 0 0\nX 0 0 1.2\nH 0.7586 0 0.5043\nH -0.7586 0 0.5043\n')
    saved = list(getattr(window, 'constraints', []))
    try:
        window.load_molecule(mol)
        window.viewer.grab()
        window.element.setCurrentText('X')
        assert window.element.currentText() == 'X'
        window.element.setCurrentText('C')
        window.constraints = [('B', (0, 2)), ('B', (0, 1))]
        assert window.calculation_molecule().formula == 'H2O' and len(window.calculation_molecule().atoms) == 3
        assert window.calculation_constraints() == (('B', (0, 1)),)
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.input_tool.refresh_input()
        text = window.preview.toPlainText()
        rows = [line.split() for line in text.splitlines() if len(line.split()) == 4]
        assert rows and all(r[0] not in ('X', 'DA') for r in rows)
    finally:
        window.constraints = saved
        window.viewer.constraints = list(saved)
        for d in window.all_documents():
            d.dirty = False
        window.dirty = False


def test_tasks_drop_superseded_answers(app):
    # the answer of a task comes back in the window's thread; a newer request for the same key supersedes the
    # older one, cancel drops it, a failure goes to failed
    import threading
    import time

    from azimuth.tasks import Tasks

    tasks = Tasks()
    got, errors, threads = [], [], []
    gate = threading.Event()

    def slow(value):
        def work():
            threads.append(threading.current_thread() is not threading.main_thread())
            gate.wait(5)
            return value
        return work

    tasks.run('a', slow(1), got.append)
    tasks.run('a', slow(2), got.append)  # supersedes the first
    tasks.run('b', lambda: 1 / 0, got.append, errors.append)
    tasks.run('c', slow(3), got.append)
    tasks.cancel('c')
    assert tasks.busy('a') and not tasks.busy('c')
    time.sleep(0.05)
    gate.set()
    assert tasks.wait(5, app)
    assert got == [2] and isinstance(errors[0], ZeroDivisionError) and all(threads)


def test_big_output_is_read_in_the_background(window, app, monkeypatch):
    # an output bigger than BACKGROUND_BYTES is read and parsed in a worker thread: open_path returns at once,
    # the result is shown later (in its tab, the steps drawer opened by the continuation); a small one as before
    show_model(window, app)
    window.confirm_replace = lambda: True
    path = Path(__file__).parents[2] / 'examples' / 'optimization-demo.out'
    monkeypatch.setattr(window, 'BACKGROUND_BYTES', 10)
    shown = []
    original = window.display_output
    monkeypatch.setattr(window, 'display_output', lambda *a, **k: shown.append(a[1]) or original(*a, **k))
    try:
        window.opening_tool.open_path(str(path))
        assert not shown and window.tasks.busy()
        assert window.tasks.wait(20, app)
        assert shown == ['optimization-demo.out'] and len(window.drawer.steps) == 5 and window.trajectory_button.isChecked()
        window.trajectory_tool.set_trajectory_open(False)
        monkeypatch.setattr(window, 'BACKGROUND_BYTES', 10**9)
        assert window.open_output_path(str(path), show=False) is True and shown[-1] == 'optimization-demo.out'
    finally:
        window.trajectory_tool.set_trajectory_open(False)
        for d in window.all_documents():
            d.dirty = False
        window.dirty = False


def test_waiting_has_no_dialog_and_holds_nothing_back(window, app):
    # run_waiting shows no progress dialog: the title and «Esc — отменить» on the pill; Esc stops the work
    # (InterruptedError). The clicks go through, no busy cursor
    # over the program; a second work, another tab, another project wait (held, said); in another section the work is
    # on the board of the left panel with its section, back in its own it leaves the panel
    import time

    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QProgressDialog

    from azimuth import tasks
    from azimuth.tasks import run_waiting

    window.show()
    window.navigate(0)
    app.processEvents()
    seen = {}
    said = []
    original = window.notify
    window.notify = lambda text, ms=8000: (said.append(text), original(text, ms))
    documents = len(window.documents)

    def press():
        seen['cursor'] = QApplication.overrideCursor()
        # the line of the work on a pill of its own (busy_status), the messages on the notice
        pill = window.busy_pill()
        seen['bar'] = pill.text() if pill is not None else ''
        from azimuth.ui import Spinner

        seen['spinner'] = [s for s in pill.findChildren(Spinner) if s.isVisible()] if pill is not None else []
        seen['busy'] = tasks.busy()
        seen['dialogs'] = [w for w in QApplication.topLevelWidgets() if isinstance(w, QProgressDialog) and w.isVisible()]
        clicked = []
        button = window.next_button
        button.clicked.connect(lambda *a: clicked.append(1))
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)  # goes through: «К параметрам расчёта» — Sextant
        seen['clicked'] = list(clicked)
        seen['section'] = window.stack.currentIndex()
        item = window.activities.get(tasks.WAITING)
        seen['parked'] = item is not None and item.parked and item.section == 'compass'
        try:
            run_waiting(window, 'Второй', lambda step: 1)
            seen['second'] = 'ran'
        except InterruptedError:
            seen['second'] = 'held'
        seen['held'] = tasks.held()
        seen['refused'] = any('Идёт расчёт: «Считаю»' in t for t in said)
        window.navigate(0)
        item = window.activities.get(tasks.WAITING)
        seen['back'] = item is not None and not item.parked
        QTest.keyClick(window, Qt.Key.Key_Escape)

    def work(step):
        end = time.monotonic() + 10
        while step(0, 0) and time.monotonic() < end:
            time.sleep(0.02)
        if not step(0, 0):
            raise InterruptedError()
        return 'not stopped'

    QTimer.singleShot(800, press)
    try:
        with pytest.raises(InterruptedError):
            run_waiting(window, 'Считаю…', work)
    finally:
        del window.notify
    assert seen['cursor'] is None and not seen['dialogs'] and seen['clicked'] == [1] and seen['section'] == 1
    assert seen['bar'].startswith('Считаю') and 'Esc — отменить' in seen['bar']
    assert len(seen['spinner']) == 1 and seen['busy'] == 'Считаю…'
    assert seen['parked'] and seen['second'] == 'held' and seen['held'] and seen['refused'] and seen['back']
    assert not tasks.busy() and window.activities.get(tasks.WAITING) is None and len(window.documents) == documents
    assert QApplication.overrideCursor() is None and not window.notice.text().endswith('Esc — отменить')
    assert not window.notice.property('busy')
    # the next work of the same action, begun at once in another section, keeps the section of the first
    time.sleep(tasks.CHAIN_S)  # the work above is over long enough: a new action
    window.navigate(2)
    QTimer.singleShot(150, lambda: window.navigate(0))  # the user leaves for Compass while the first step goes on
    run_waiting(window, 'Шаг 1', lambda step: (time.sleep(0.5), 1)[1])
    assert window.stack.currentIndex() == 0
    seen.clear()

    QTimer.singleShot(100, lambda: seen.update(item=window.activities.get(tasks.WAITING)))
    assert run_waiting(window, 'Шаг 2', lambda step: (time.sleep(0.5), 2)[1]) == 2
    item = seen.get('item')
    assert item is not None and item.section == 'spectrum' and item.parked
    # ended in another section — the sign stays, done; opened (its section shown) it goes
    item = window.activities.get(tasks.WAITING)
    assert item is not None and item.state == 'done' and item in window.activities.shown()
    window.activities.seen(tasks.WAITING)
    assert window.activities.get(tasks.WAITING) is None
    time.sleep(tasks.CHAIN_S)
    window.navigate(0)


def test_a_wait_from_deep_in_spectrum_turns_on_its_pill(window, app):
    # a panel many parents below
    # the window (the cards of «Делокализация») — the window is found, the ring turns on the pill of Spectrum
    import time

    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest

    from azimuth.tasks import run_waiting
    from azimuth.ui import Spinner

    window.show()
    window.navigate(2)
    app.processEvents()
    panel = window.deloc_panel
    depth, widget = 0, panel
    while widget is not None and widget is not window:
        depth, widget = depth + 1, widget.parentWidget()
    seen = {}

    def look():
        toast = window.busy_pill()  # the pill of the work itself
        seen['ring'] = toast is not None and any(s.isVisible() and s.kind == 'spectrum'  # the drawn spectrum
                                                 for s in toast.findChildren(Spinner))
        seen['text'] = toast.text() if toast is not None else ''
        QTest.keyClick(window, Qt.Key.Key_Escape)

    def work(step):
        end = time.monotonic() + 10
        while step(0, 0) and time.monotonic() < end:
            time.sleep(0.02)
        raise InterruptedError()

    QTimer.singleShot(800, look)
    with pytest.raises(InterruptedError):
        run_waiting(panel, 'Индексы делокализации…', work)
    assert widget is window and seen['text'].startswith('Индексы делокализации') and seen['ring'], depth
    window.navigate(0)


def test_fields_are_built_off_the_window_thread(window, app):
    # an orbital or the density is computed in a worker thread while the window paints (run_waiting): the
    # result comes back to the caller, an error and «Отмена» (InterruptedError) are raised again; the field of the
    # orbital window is computed once for showing and saving the same orbital on the same grid
    import threading

    from azimuth.tasks import run_waiting

    seen = []

    def work(step):
        seen.append(threading.current_thread() is not threading.main_thread())
        assert step(1, 2)
        return 42

    assert run_waiting(window, 'test', work, 2) == 42 and seen == [True]
    with pytest.raises(ZeroDivisionError):
        run_waiting(window, 'test', lambda step: 1 / 0)
    with pytest.raises(InterruptedError):
        run_waiting(window, 'test', lambda step: (_ for _ in ()).throw(InterruptedError('cancelled')))
    text = (Path(__file__).parents[1] / 'data' / 'orbitals' / 'molden5.7_water_mp2.molden').read_text(encoding='utf-8')
    dialog = window.open_orbitals_text(text, 'water.molden')
    try:
        dialog.select(dialog.orbital_set.frontier()[0])
        dialog.step.setCurrentIndex(0)  # coarse: quick
        first = dialog.orbital_field()
        assert first is not None and dialog.orbital_field() is first  # kept for «Сохранить CUBE»
        dialog.step.setCurrentIndex(1)
        assert dialog.orbital_field() is not first
    finally:
        dialog.close()


def test_relaxed_scan_task_takes_its_coordinate_from_the_constraints(window, app):
    # «Скан ППЭ с релаксацией» — the coordinate among the constraints of Compass (with its value now), the end
    # (+0.5 Å for a bond, +30° for an angle) and the points; without a bond or an angle the form says what to do
    from azimuth.core import SCAN_TASK, coordinate_value

    saved = list(getattr(window, 'constraints', []) or [])
    window.navigate(1)
    window.program.setCurrentIndex(window.program.findData('orca'))
    try:
        window.constraints = [('C', (2,)), ('B', (0, 1)), ('A', (1, 0, 2))]
        window.task.setCurrentIndex(window.task.findText(SCAN_TASK))
        app.processEvents()
        assert window.scan_index.isVisibleTo(window) and window.scan_end.isVisibleTo(window)
        assert not window.ts.isVisibleTo(window)
        mol = window.calculation_molecule()
        bond = coordinate_value(mol, 'B', (0, 1))
        assert window.scan_index.count() == 2 and window.scan_index.itemText(0).startswith('r(')
        assert window.scan_end.value() == pytest.approx(bond + 0.5, abs=1e-3) and window.scan_end.suffix() == ' Å'
        assert 'B 0 1 = ' in window.preview.toPlainText() and '{ C 2 C }' in window.preview.toPlainText()
        window.scan_index.setCurrentIndex(1)
        window.scan_coordinate_chosen()
        angle = coordinate_value(mol, 'A', (1, 0, 2))
        assert window.scan_end.value() == pytest.approx(angle + 30.0, abs=0.1) and window.scan_end.suffix() == '°'
        assert 'A 1 0 2 = ' in window.preview.toPlainText() and window.calculation().scan_index == 1
        window.constraints = [('C', (2,))]
        window.input_tool.refresh_input()
        assert window.scan_index.itemText(0).startswith('Нет')
        assert not window.input_error.isHidden() and 'Ограничения оптимизации' in window.input_error.text()
    finally:
        window.constraints = saved
        window.program.setCurrentIndex(window.program.findData('orca'))
        __import__('azimuth.i18n', fromlist=['set_combo_key']).set_combo_key(window.task, 'Энергия')  # «Своя» is first (0.368.0)
        window.input_tool.refresh_input()


def test_two_dimensional_scan_in_sextant(window, app):
    # «Вторая координата» and «Конец 2» under the scan
    # of ORCA; the input has two lines in Scan (the form verified on ORCA 6.0.1, tests/data/scan2d/inputs)
    from azimuth.core import SCAN_TASK, coordinate_value

    saved = list(getattr(window, 'constraints', []) or [])
    window.navigate(1)
    window.program.setCurrentIndex(window.program.findData('orca'))
    from modules.sextant.setup_rows import MOVABLE

    window.setup_rows.set_outside(MOVABLE)  # every field in the card (the second coordinate is inside by default)
    try:
        window.constraints = [('B', (0, 1)), ('A', (1, 0, 2))]
        window.task.setCurrentIndex(window.task.findText(SCAN_TASK))
        app.processEvents()
        window.input_tool.refresh_input()
        assert window.scan2_index.isVisibleTo(window) and window.scan2_end.isVisibleTo(window)
        assert window.scan2_index.count() == 3 and window.scan2_index.itemText(0).startswith('Нет')
        assert window.calculation().scan2_index == -1 and window.preview.toPlainText().count(' = ') == 1
        window.scan2_index.setCurrentIndex(2)
        window.scan2_coordinate_chosen()
        angle = coordinate_value(window.calculation_molecule(), 'A', (1, 0, 2))
        assert window.scan2_end.value() == pytest.approx(angle + 30.0, abs=0.1) and window.scan2_end.suffix() == '°'
        text = window.preview.toPlainText()
        assert 'B 0 1 = ' in text and 'A 1 0 2 = ' in text and window.calculation().scan2_index == 1
        window.program.setCurrentIndex(window.program.findData('xtb'))
        app.processEvents()
        assert not window.scan2_index.isVisibleTo(window)
    finally:
        window.setup_rows.reset()
        window.constraints = saved
        window.program.setCurrentIndex(window.program.findData('orca'))
        __import__('azimuth.i18n', fromlist=['set_combo_key']).set_combo_key(window.task, 'Энергия')  # «Своя» is first (0.368.0)
        window.input_tool.refresh_input()


def test_start_orbitals_of_an_earlier_calculation_in_sextant(window, app, tmp_path, monkeypatch):
    # «Орбитали» under the task (ORCA only): the folder button chooses the .gbw (the dialog opens at the .gbw
    # next to the result of the tab), the cross takes it away; the input gets MORead and %moinp
    from PySide6.QtWidgets import QFileDialog

    gbw = tmp_path / 'earlier.gbw'
    gbw.write_bytes(b'x')
    window.navigate(1)
    window.program.setCurrentIndex(window.program.findData('orca'))
    asked = []
    monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *a, **k: (asked.append(a[2]) or str(gbw), ''))
    try:
        app.processEvents()
        # in «Дополнительные настройки…» (section «Начальное приближение»), not under the task in the form
        assert window.guess.window() is window.options_dialog and window.guess.isEnabled()
        assert not window.guess.clear_button.isEnabled()
        assert 'MORead' not in window.preview.toPlainText()
        window.guess.choose_button.click()
        assert window.guess.path() == str(gbw) and window.guess.name.text() == 'earlier.gbw' and asked
        assert 'MORead' in window.preview.toPlainText() and '%moinp "start-orbitals.gbw"' in window.preview.toPlainText()
        assert window.calculation().guess == str(gbw) and 'earlier.gbw' in window.options_summary.text()
        window.program.setCurrentIndex(window.program.findData('psi4'))
        assert not window.guess.isEnabled() and window.calculation().guess == ''
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.guess.clear_button.click()
        assert window.guess.path() == '' and 'MORead' not in window.preview.toPlainText()
    finally:
        window.guess.set_path('')


def test_sextant_tasks_and_their_settings_follow_the_program(window, app):
    # each program lists only its tasks (MOPAC: energy, optimization, + frequencies); the settings of the task
    # are under it in the form — only those the program writes; rows a program does not use (basis of MOPAC) are hidden
    from azimuth.core import TASKS
    from azimuth.i18n import KEY_ROLE
    from modules.sextant import inputs

    show_model(window, app)
    window.dirty = False
    window.load_molecule(read_xyz(EXAMPLES['Вода · H₂O']))
    window.navigate(1)
    app.processEvents()
    from modules.sextant.setup_rows import MOVABLE

    window.setup_rows.set_outside(MOVABLE)  # every field in the card: the rows of the tasks are looked at there
    try:
        window.program.setCurrentIndex(window.program.findData('orca'))
        from modules.sextant.chain_steps import CHAIN_ROLE

        # the chains after the tasks, after a line (their own key: CHAIN_ROLE)
        plain = lambda: [window.task.itemData(i, KEY_ROLE) for i in range(window.task.count())  # noqa: E731
                         if window.task.itemData(i, KEY_ROLE) and not window.task.itemData(i, CHAIN_ROLE)]
        from azimuth.core import CUSTOM_TASK

        # «Своя» first, under a line (0.368.0), the others in their order
        assert plain() == [CUSTOM_TASK] + [t for t in TASKS if t != CUSTOM_TASK]
        # a task chosen by the user brings its method and its settings
        window.task.setCurrentIndex(window.task.findText('Спектр UV-Vis (TD-DFT)'))
        window.task_chosen()
        assert window.calculation().method == 'CAM-B3LYP'
        window.task.setCurrentIndex(window.task.findText('ЯМР (экранирование)'))
        window.task_chosen()
        assert (window.calculation().method, window.calculation().grid) == ('PBE0', 'fine')
        window.task.setCurrentIndex(window.task.findText('Оптимизация + частоты'))
        window.task_chosen()
        assert window.calculation().opt_conv == 'tight' and window.calculation().grid == ''
        # the solvation model next to the solvent (ORCA, Gaussian), the stability analysis under «Энергия»
        window.solvent.setCurrentIndex(window.solvent.findData('water'))
        app.processEvents()
        assert window.solvent_model.isVisibleTo(window)
        window.solvent_model.setCurrentIndex(window.solvent_model.findData('smd'))
        assert 'smd true' in window.preview.toPlainText()
        # COSMO-RS (0.313.0): ORCA 6 only — the entry is disabled for the other programs (update_solvent_model)
        assert window.solvent_model.model().item(window.solvent_model.findData('cosmors')).isEnabled()
        window.solvent.setCurrentIndex(0)
        app.processEvents()
        assert not window.solvent_model.isVisibleTo(window)
        window.solvent_model.setCurrentIndex(0)
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        app.processEvents()
        assert window.stability.isVisibleTo(window)
        window.task.setCurrentIndex(window.task.findText('Оптимизация + частоты'))
        app.processEvents()
        assert window.task_box.isVisibleTo(window) and 'Оптимизация + частоты' in window.task_heading.text()
        for widget in (window.ts, window.opt_conv, window.max_cycles, window.temperature, window.pressure, window.raman):
            assert widget.isVisibleTo(window), widget
        assert not window.states.isVisibleTo(window) and not window.options_dialog.isAncestorOf(window.ts)
        window.task.setCurrentIndex(window.task.findText('Спектр UV-Vis (TD-DFT)'))
        app.processEvents()
        assert window.states.isVisibleTo(window) and window.triplets.isVisibleTo(window)
        assert not window.ts.isVisibleTo(window) and not window.root.isVisibleTo(window)
        window.states.setValue(7)
        assert 'nroots 7' in window.preview.toPlainText().lower()
        window.states.setValue(10)
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        app.processEvents()
        assert window.task_box.isVisibleTo(window) and window.stability.isVisibleTo(window)  # under «Энергия»
        height = window.program.height()
        window.task.setCurrentIndex(window.task.findText('Оптимизация возбуждённого состояния (TD-DFT)'))
        app.processEvents()
        # the number of states and the root share a row: the form keeps its size (8 rows squeezed every field)
        assert window.states.isVisibleTo(window) and window.root.isVisibleTo(window) and window.program.height() == height
        assert not window.triplets.isVisibleTo(window)  # the excited-state optimization follows a singlet
        window.task.setCurrentIndex(window.task.findText('Переходное состояние + частоты'))
        app.processEvents()
        assert 'OptTS Freq' in window.preview.toPlainText() and not window.ts.isVisibleTo(window)
        window.task.setCurrentIndex(window.task.findText('Частоты и термохимия'))
        app.processEvents()
        assert ' Freq ' in window.preview.toPlainText().splitlines()[1] and 'без оптимизации' in window.task_note.text()
        window.task.setCurrentIndex(window.task.findText('ЯМР (экранирование)'))
        window.program.setCurrentIndex(window.program.findData('mopac'))
        app.processEvents()
        assert plain() == list(inputs.MOPAC_TASKS)
        assert window.calculation().task == 'Оптимизация + частоты'  # NMR is not in MOPAC: told and replaced
        assert window.ts.isVisibleTo(window) and window.temperature.isVisibleTo(window)
        assert not window.opt_conv.isVisibleTo(window) and not window.pressure.isVisibleTo(window)
        assert not window.basis_picker.isVisibleTo(window) and not window.dispersion.isVisibleTo(window)
        assert not window.memory.isVisibleTo(window) and window.method_picker.isVisibleTo(window)
        assert 'def2' not in window.state_info.text() and 'PM7 · ' in window.state_info.text()
        window.program.setCurrentIndex(window.program.findData('xtb'))
        app.processEvents()
        assert len(plain()) == 6 and not window.method_picker.isVisibleTo(window)  # + «Частоты и термохимия» (--hess),
        # скан, молекулярная динамика
        window.program.setCurrentIndex(window.program.findData('orca'))
        app.processEvents()
        assert window.basis_picker.isVisibleTo(window) and window.memory.isVisibleTo(window)
        assert window.calculation().task == 'Оптимизация + частоты'
    finally:
        window.setup_rows.reset()
        window.program.setCurrentIndex(window.program.findData('orca'))


def test_heavy_elements_advice_and_element_bases(window, app):
    # the user — «А программа автоматически советует базис для каждого атома?» → «Оба делай»: the advice knows
    # the lanthanides (DKH2 with SARC, set with the basis) and the 5d metals; «Базисы по элементам» in the dialog of the
    # advanced settings write NewGTO in ORCA
    show_model(window, app)
    window.load_molecule(Molecule('EuCl2', (Atom('Eu', 0, 0, 0), Atom('Cl', 0, 0, 2.6), Atom('Cl', 0, 0, -2.6))))
    window.navigate(1)
    app.processEvents()
    window.program.setCurrentIndex(window.program.findData('orca'))
    window.spin.setValue(8)
    window.task.setCurrentIndex(window.task.findText('Энергия'))
    found = window.task_chosen()
    assert found.relativistic == 'DKH' and window.relativistic.currentData() == 'DKH'
    assert 'SARC' in found.text
    text = window.preview.toPlainText()
    assert 'DKH-def2-TZVP' in text and 'NewGTO Eu "SARC-DKH-TZVP" end' in text
    window.relativistic.setCurrentIndex(window.relativistic.findData(''))
    window.load_molecule(Molecule('FeCl2', (Atom('Fe', 0, 0, 0), Atom('Cl', 0, 0, 2.1), Atom('Cl', 0, 0, -2.1))))
    window.spin.setValue(5)
    assert window.add_element_basis('Fe', 'def2-TZVP') == 'Fe=def2-TZVP'
    assert window.add_element_basis('Cl', 'def2-SVP') == 'Cl=def2-SVP; Fe=def2-TZVP'
    app.processEvents()
    text = window.preview.toPlainText()
    assert '  NewGTO Fe "def2-TZVP" end\n' in text and window.calculation().basis_of('Fe') == 'def2-TZVP'
    assert window.advanced_count() >= 1


def test_interaction_energy_of_a_pair_with_bsse(window, app, tmp_path, monkeypatch):
    # a water dimer → the task «Энергия взаимодействия с BSSE» of ORCA: a queue of five single points (the pair,
    # each molecule with the ghosts of the other, each alone); at its end ΔE(CP) in the message
    from azimuth.core import INTERACTION_TASK
    from tests.sextant.test_interaction import water_dimer

    started = []
    monkeypatch.setattr(window.batch_tool, '_run_batch', lambda queue: started.append(queue) or queue)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    show_model(window, app)
    window.dirty = False
    window.load_molecule(water_dimer())
    window.navigate(1)
    app.processEvents()
    window.program.setCurrentIndex(window.program.findData('psi4'))
    assert window.task.findText(INTERACTION_TASK) < 0  # the ghost atoms are written for ORCA only
    window.program.setCurrentIndex(window.program.findData('orca'))
    window.task.setCurrentIndex(window.task.findText(INTERACTION_TASK))
    window.task_chosen()
    assert 'Пять расчётов' in window.task_note.text()
    queue = window.run_tool.run_calculation()
    assert queue is started[0] and queue.purpose == 'interaction' and len(queue.items) == 5
    calc, text = window.batch_tool.batch_item_input(queue, queue.items[1])
    assert calc.task == 'Энергия' and 'O : ' in text
    for item, energy in zip(queue.items, (-152.000, -76.002, -75.990, -76.000, -75.989)):
        item.state, item.energy = 'done', energy
    found = window.batch_tool.interaction_complete(queue)
    assert abs(found['dE_cp'] + 5.02) < 0.01
    window.task.setCurrentIndex(window.task.findText('Энергия'))


def test_the_finite_field_task(window, app, tmp_path, monkeypatch):
    # practicum 5: «Конечное поле: диполь и поляризуемость» of ORCA — a queue of single points without a field (with
    # the analytic tensor) and in ±F along x, y, z; each input has its field and VeryTight SCF; at the end the step
    # nearest the analytic ᾱ is told (energies of the recorded ORCA 6.0.1 runs of water, tests/data/orca_finite_field)
    from azimuth.core import FIELD_TASK
    from modules.sextant import finite_field
    from tests.sextant.test_finite_field import DATA, energy

    started = []
    monkeypatch.setattr(window.batch_tool, '_run_batch', lambda queue: started.append(queue) or queue)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    show_model(window, app)
    window.navigate(1)
    app.processEvents()
    window.program.setCurrentIndex(window.program.findData('psi4'))
    assert window.task.findText(FIELD_TASK) < 0  # the field is written for ORCA only
    window.program.setCurrentIndex(window.program.findData('orca'))
    window.task.setCurrentIndex(window.task.findText(FIELD_TASK))
    assert 'центральными разностями' in window.task_note.text()
    queue = window.run_tool.run_calculation()
    assert queue is started[0] and queue.purpose == 'field' and len(queue.items) == 1 + 6 * len(finite_field.STEPS)
    zero, _ = window.batch_tool.batch_item_input(queue, queue.items[0])
    assert zero.polar and zero.scf == 'verytight' and 'EField' not in zero.extra
    calc, _ = window.batch_tool.batch_item_input(queue, queue.items[1])
    assert calc.task == 'Энергия' and calc.scf == 'verytight' and 'EField 0.000500, 0.000000, 0.000000' in calc.extra
    recorded = {(0.002, 'x', 1): 'px2', (0.002, 'x', -1): 'mx2', (0.002, 'z', 1): 'pz2', (0.002, 'z', -1): 'mz2'}
    for item in queue.items:
        key = (item.props.get('step'), item.props.get('axis'), item.props.get('sign'))
        name = '0' if item.props['role'] == 'zero' else recorded.get(key)
        if name is not None:
            item.state, item.energy, item.output = 'done', energy(name), str(DATA / f'ff_water_{name}.out')
    said = []
    monkeypatch.setattr(window, 'notify', lambda text, *a, **k: said.append(text))
    window.batch_tool.field_complete(queue)  # no ᾱ (no runs along y): the analytic one and the table are told
    assert said and said[-1].startswith('Конечное поле') and 'finite_field_steps.csv' in said[-1]
    window.task.setCurrentIndex(window.task.findText('Энергия'))


def test_molecular_dynamics_of_orca_and_xtb(window, app):
    # the task «Молекулярная динамика»: the time and the step under it, the temperature in its row of thermochemistry
    # (in «Дополнительные настройки…» unless moved to the card); the input of ORCA gets «MD» and its %md block, that of
    # xtb «--md» and $md of xcontrol; Psi4 has no such task
    from azimuth.core import MD_TASK

    show_model(window, app)
    window.navigate(1)
    app.processEvents()
    try:
        window.program.setCurrentIndex(window.program.findData('psi4'))
        assert window.task.findText(MD_TASK) < 0
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.task.setCurrentIndex(window.task.findText(MD_TASK))
        app.processEvents()
        assert window.md_time.isVisibleTo(window) and window.md_step.isVisibleTo(window)
        assert not window.temperature.isHidden() and window.pressure.isHidden()
        window.md_time.setValue(0.5)
        window.md_step.setValue(0.5)
        calc = window.calculation()
        assert calc.task == MD_TASK and calc.md_time == 0.5 and calc.md_step == 0.5
        text = window.preview.toPlainText()
        assert 'run 1000' in text and 'timestep 0.5_fs' in text and ' MD ' in text
        window.program.setCurrentIndex(window.program.findData('xtb'))
        window.task.setCurrentIndex(window.task.findText(MD_TASK))
        app.processEvents()
        text = window.preview.toPlainText()
        assert '--md' in text and '$md' in text and 'time=0.5' in text
    finally:
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.task.setCurrentIndex(window.task.findText('Оптимизация + частоты'))


def test_two_layers_of_orca(window, app):
    # QM/QM2: the O of the water as the high level (8 electrons, a singlet), the rest by GFN2-xTB — «QM/XTB» and %qmmm
    # in the input; the rows of the layers belong to the energy, optimization and frequencies only
    from azimuth.core import TDDFT_TASK

    show_model(window, app)
    window.navigate(1)
    app.processEvents()
    try:
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        app.processEvents()
        assert not window.qm_atoms.isHidden() and not window.qm2_method.isHidden()
        window.qm_atoms.setText('1')
        app.processEvents()
        calc = window.calculation()
        assert calc.qm_atoms == '1' and calc.qm2_method == 'XTB'
        text = window.preview.toPlainText()
        assert 'QM/XTB' in text.splitlines()[1] and 'QMAtoms {0} end' in text and 'Charge_Total 0' in text
        window.qm2_method.setCurrentIndex(window.qm2_method.findData('HF-3c'))
        app.processEvents()
        assert 'QM/HF-3c' in window.preview.toPlainText()
        window.task.setCurrentIndex(window.task.findText(TDDFT_TASK))
        app.processEvents()
        assert window.qm_atoms.isHidden()
    finally:
        window.qm_atoms.setText('')
        window.task.setCurrentIndex(window.task.findText('Оптимизация + частоты'))


def test_descriptor_window_says_there_is_nothing_to_fit(window, app, tmp_path):
    # a note instead of the plot, the window no taller than the screen
    from modules.sextant import batch
    from modules.sextant.descriptor_view import DescriptorWindow
    from tests.sextant.test_descriptors import crown

    items = [batch.BatchItem(f'L{k}', crown(2.9 + 0.1 * k), 1, 1, state='done', energy=-100.0 - 0.01 * k)
             for k in range(2)]
    queue = batch.Batch('orca', window.calculation(), items, tmp_path / 'queue')
    queue.folder.mkdir()
    dialog = DescriptorWindow(window, queue)
    try:
        assert dialog.plot.isHidden() and dialog.choice_row.isHidden() and not dialog.picture_button.isEnabled()
        assert 'SDF' in dialog.summary.text()
        room = dialog.screen().availableGeometry()
        assert dialog.height() <= room.height() and dialog.width() <= room.width()
    finally:
        dialog.close()


def test_a_structure_with_errors_is_asked_about_before_the_calculation(window, monkeypatch):
    # atoms on top of each other — «Всё равно
    # запустить?»; a good structure goes on without a question
    from PySide6.QtWidgets import QMessageBox

    from azimuth.core import read_xyz

    asked = []
    answer = [QMessageBox.StandardButton.No]
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: (asked.append(a[2]), answer[0])[1])
    window.load_molecule(read_xyz('3\nwater\nO 0 0 0.117\nH 0.757 0 -0.469\nH -0.757 0 -0.469\n'), record=False)
    window.charge.setValue(0)
    window.spin.setValue(1)
    assert window.run_tool.structure_ready() and asked == []
    window.load_molecule(read_xyz('4\nx\nO 0 0 0.117\nH 0.757 0 -0.469\nH -0.757 0 -0.469\nH 0.757 0 -0.169\n'),  # 0.3 Å from an H: read_xyz takes it (≥ 0.1 Å)
                         record=False)
    window.spin.setValue(2)
    assert not window.run_tool.structure_ready() and 'слишком близко' in asked[-1]
    answer[0] = QMessageBox.StandardButton.Yes
    assert window.run_tool.structure_ready()


def test_the_keys_of_the_run(window):
    # Ctrl+Enter starts the calculation, Ctrl+. stops it — on the page of Sextant, as its buttons allow
    from PySide6.QtGui import QKeySequence

    keys = {s.key().toString() for s in window.run_shortcuts}
    assert {QKeySequence('Ctrl+Return').toString(), QKeySequence('Ctrl+.').toString()} <= keys
    window.run_button.setEnabled(False)
    try:
        assert window.run_by_key() is False  # the button cannot be pressed: the keys do nothing either
    finally:
        window.run_button.setEnabled(True)
    window.stop_button.setEnabled(False)
    assert window.stop_by_key() is False


def test_a_molecule_of_no_project_is_calculated_into_its_project(window, app, tmp_path, monkeypatch):
    # the eye check of 2026-11-29 (docs/plans/EYE_CHECK.md): acetaldehyde from SMILES, calculated before the project
    # was saved — the calculations went to «Расчёты», the project saved later had 0 attempts; «Сохранить» opened the
    # dialog of the system in the folder of another project with «project.qcc»; after the tab of the project was
    # closed, the card of the finished calculation stayed over the next tab
    import sys
    import time

    from azimuth import projects

    data = Path(__file__).parents[1] / 'data' / 'xtb' / 'dvb_sp'
    fake = program_script(
        tmp_path / 'bin' / 'xtb',
        f'#!{sys.executable}\nimport shutil, sys\n'
        f'for name in ("charges", "wbo", "dvb_sp.xyz"):\n    shutil.copy({str(data)!r} + "/" + name, name)\n'
        f'sys.stdout.write(open({str(data / "dvb_sp.out")!r}).read())\n'
    )
    saved = window.preferences.value('sextant_program')
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(fake) if kind == 'xtb' else None)
    try:
        assert window.research_document_path() is None and window.loose_molecule_document() is window.document()
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('xtb'))
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        job = window.run_tool.run_calculation()
        assert job is not None
        path = window.research_document_path()
        assert path is not None and window.research_path() == path and len(window.project_sessions) == 1
        assert job.spec.folder.parent == path.parent / 'calculations'  # in the folder of the project
        end = time.monotonic() + 30
        while window.run_tool.poll_job() is None:
            assert time.monotonic() < end, 'the fake xtb did not finish'
            app.processEvents()
            time.sleep(0.05)
        entry = projects.Project.view(path).entry(window.document().research_molecule_id)
        assert [a['state'] for a in entry['attempts']] == ['done']  # an attempt of the project
        # «Сохранить»: the name of the project, not a file dialog
        monkeypatch.setattr('PySide6.QtWidgets.QFileDialog.getSaveFileName',
                            lambda *a, **k: pytest.fail('the dialog of the system'))
        monkeypatch.setattr('PySide6.QtWidgets.QInputDialog.getText', lambda *a, **k: ('Ацетальдегид', True))
        assert Path(window.save_project()).resolve() == path.resolve()
        assert projects.Project.view(path).data['name'] == 'Ацетальдегид'
        # its tab closed: the finished calculation of it is not shown over the next tab
        assert not window.job_tab_closed()
        window.close_project_tab(0)
        assert window.job_tab_closed() and not window._job_shown
    finally:
        window.program.setCurrentIndex(0)
        if saved is None:
            window.preferences.remove('sextant_program')
        else:
            window.preferences.setValue('sextant_program', saved)


def test_save_of_a_molecule_of_no_project_names_its_project(window, monkeypatch):
    from azimuth import projects

    asked = []
    monkeypatch.setattr('PySide6.QtWidgets.QFileDialog.getSaveFileName',
                        lambda *a, **k: pytest.fail('the dialog of the system'))
    monkeypatch.setattr('PySide6.QtWidgets.QInputDialog.getText', lambda *a, **k: asked.append(a) or ('Вода', True))
    assert window.research_path() is None
    path = Path(window.save_project())
    assert asked and window.research_document_path() == path
    data = projects.Project.view(path).data
    assert data['name'] == 'Вода' and data['named'] and not data['draft'] and len(projects.Project.view(path).molecules) == 1


def test_a_geometry_taken_is_not_an_edit_after_the_start():
    # the tab marked as changed after a geometry was taken and the project saved: the optimization of the project
    # said «не подставлена: во вкладке есть несохранённые правки» — only an edit of the geometry after the start keeps
    # the tab as it is
    from azimuth.project_actions import ProjectActions

    water = Molecule('w', (Atom('O', 0, 0, 0), Atom('H', 0.96, 0, 0), Atom('H', -0.24, 0.93, 0)))
    moved = Molecule('w', (Atom('O', 0, 0, 0.1), Atom('H', 0.96, 0, 0), Atom('H', -0.24, 0.93, 0)))

    class Project:
        @staticmethod
        def read_structure(structure):
            return structure, None

    entry = {'attempts': [{'id': 'a1', 'input': water}]}
    assert not ProjectActions._edited_since_start(water, Project, entry, 'a1')
    assert ProjectActions._edited_since_start(moved, Project, entry, 'a1')
    assert ProjectActions._edited_since_start(water, Project, entry, 'other')  # nothing to compare with
    # the tab shows the optimized geometry of the result already (EYE_CHECK §2: acetone, toluene in xtb)
    optimized = Molecule('w', (Atom('O', 0, 0, 0), Atom('H', 0.97, 0, 0), Atom('H', -0.25, 0.94, 0)))
    adopted = dict(entry, structure=optimized)
    assert not ProjectActions._edited_since_start(optimized, Project, adopted, 'a1')
    assert ProjectActions._edited_since_start(moved, Project, adopted, 'a1')


def test_another_molecule_of_a_project_brings_its_program_mark_and_task_note(window, monkeypatch):
    # EYE_CHECK §2 (2026-11-29): caffeine chosen in the list of the project after water with MOPAC «Частоты и
    # термохимия» — the form said xtb and «Оптимизация + частоты», the card still the mark of MOPAC and the note of the
    # frequencies («Частоты считаются на этой геометрии…»)
    from azimuth.core import Calculation

    window.navigate(1)
    window.program.setCurrentIndex(window.program.findData('mopac'))
    window.task.setCurrentIndex(window.task.findText('Частоты и термохимия'))
    assert 'без оптимизации' in window.task_note.text()
    refreshed = []
    real = window.run_tool.refresh_program_path
    monkeypatch.setattr(window.run_tool, 'refresh_program_path', lambda: refreshed.append(window.program_kind()) or real())
    try:
        window.apply_calculation(Calculation(task='Оптимизация + частоты', cores=2), program='xtb')
        assert window.program_kind() == 'xtb' and refreshed == ['xtb']  # the mark of xtb
        assert 'без оптимизации' not in window.task_note.text()
    finally:
        window.program.setCurrentIndex(0)
