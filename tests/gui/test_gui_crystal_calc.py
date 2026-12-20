"""Window tests — calculations of a crystal: Quantum ESPRESSO, CP2K, SIESTA, GPAW, xtb, series, the server, the
steps and the outputs (from test_gui_files.py)."""

import os
import sys

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


@pytest.mark.skipif(os.name == 'nt', reason='Quantum ESPRESSO has no Windows build; the fake pw.x is a POSIX script')
def test_crystal_quantum_espresso_window(window, tmp_path, monkeypatch):
    # «Расчёт в Quantum ESPRESSO…» of the crystal window: the input of the cell, a run of a fake pw.x that prints
    # the real vc-relax output of silicon (tests/data/qe), the summary, the relaxed cell opened as a new crystal
    import sys
    import time

    from modules.sextant import install_tools, qe_pseudo
    from tests.sextant.test_qe_inputs import silicon

    data = Path(__file__).resolve().parents[1] / 'data' / 'qe' / 'si2_vcrelax_pw76.out'
    fake = tmp_path / 'pw.x'
    fake.write_text(f'#!{sys.executable}\nimport sys\nsys.stdout.write(open({str(data)!r}).read())\n', encoding='utf-8')
    fake.chmod(0o755)
    monkeypatch.setattr(install_tools, 'qe_program', lambda *a, **k: fake)
    monkeypatch.setattr(qe_pseudo, 'installed', lambda *a, **k: True)
    monkeypatch.setattr(qe_pseudo, 'table', lambda *a, **k: {'Si': ('Si.upf', 30.0, 240.0)})
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    from modules.compass.chemistry import surface

    path = tmp_path / 'si.cif'
    path.write_text(surface.write_cif(silicon()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    qe_window = window.crystal_window.show_qe()
    qe_window.processes.setValue(1)  # the fake pw.x runs alone
    # silicon (F) in its primitive cell by default — 2 atoms; the conventional cell — 8
    assert qe_window.primitive.isChecked() and 'nat = 2' in qe_window.preview.toPlainText()
    qe_window.primitive.setChecked(False)
    assert 'nat = 8' in qe_window.preview.toPlainText() and qe_window.run_button.isEnabled()
    qe_window.task.setCurrentIndex(qe_window.task.findData('Оптимизация с ячейкой'))
    assert "calculation = 'vc-relax'" in qe_window.preview.toPlainText()
    assert qe_window.start() is not None and (qe_window.folder / 'pw.in').is_file()
    deadline = time.monotonic() + 20
    while qe_window.result is None and time.monotonic() < deadline:
        time.sleep(0.1)
        qe_window.poll()
    r = qe_window.result
    assert r is not None and r.energy == -16.92455412
    text = qe_window.summary.text()
    assert '-16.924554 Ry' in text and 'a = 3.8661' in text and qe_window.open_button.isEnabled()
    assert qe_window.open_relaxed() and len(window.molecule.atoms) >= 2 and window.crystal is not None
    assert len(window.drawer.steps) == 3 and window.browsing  # with the steps of the optimization
    window.trajectory_tool.set_trajectory_open(False)
    qe_window.reject()


@pytest.mark.skipif(sys.platform == 'win32', reason='no build of Quantum ESPRESSO for Windows (a calculation goes to a server or WSL), and the fake pw.x is a POSIX script')
def test_a_batch_of_crystals(window, tmp_path, monkeypatch):
    # two crystals of one
    # project with ticks in its batch mode — «Запустить расчёт» runs pw.x for each with the settings of the window, the
    # pressure of each its own (that of its output of CRYSTAL), each run recorded to its crystal; a table at the end
    import sys
    import time

    from PySide6.QtWidgets import QApplication

    from azimuth import crystal_projects
    from modules.compass.actions import crystal_batch
    from modules.compass.chemistry import surface
    from modules.sextant import install_tools, qe_pseudo
    from tests.sextant.test_qe_inputs import silicon

    data = Path(__file__).resolve().parents[1] / 'data' / 'qe' / 'si2_vcrelax_pw76.out'
    fake = tmp_path / 'pw.x'
    fake.write_text(f'#!{sys.executable}\nimport sys\nsys.stdout.write(open({str(data)!r}).read())\n', encoding='utf-8')
    fake.chmod(0o755)
    monkeypatch.setattr(install_tools, 'qe_program', lambda *a, **k: fake)
    monkeypatch.setattr(qe_pseudo, 'installed', lambda *a, **k: True)
    monkeypatch.setattr(qe_pseudo, 'table', lambda *a, **k: {'Si': ('Si.upf', 30.0, 240.0)})
    window.dirty = False
    for name in ('si-a.cif', 'si-b.cif'):  # the second goes into the project of the first
        (tmp_path / name).write_text(surface.write_cif(silicon()), encoding='utf-8')
        window.opening_tool.open_path(str(tmp_path / name))
        window.crystal_window.reject()
    project = window.research_path()
    ids = [c['id'] for c in crystal_projects.crystals(project)]
    assert len(ids) == 2
    crystal_projects.set_result(project, 'CRYSTAL17 · PBE0', -1.0, ids[1], pressure=3.5)
    window.set_project_batch_mode(True)
    assert window.project_mode_tabs.isTabEnabled(1) and window.crystal_batch_idents() == ids
    panel = window.crystal_window.show_qe()
    panel.processes.setValue(1)
    panel.task.setCurrentIndex(panel.task.findData('Оптимизация с ячейкой'))
    assert panel.batch_idents() == ids
    batch = crystal_batch.run(panel, ids, crystal_batch.OWN)
    deadline = time.monotonic() + 40
    while batch.running and time.monotonic() < deadline:
        time.sleep(0.1)
        panel.poll()
        QApplication.processEvents()
    assert not batch.running and [r[1] for r in batch.rows] == ['готово', 'готово'], batch.rows
    assert batch.rows[0][2] == f'{-16.92455412 / 2:.6f}' and batch.window is not None
    for ident in ids:  # each run recorded to its own crystal, the pressure of the second one in its input
        runs = crystal_projects.info(project, ident)['runs']
        assert len(runs) == 1
        text = (project.parent / runs[0]['folder'] / 'pw.in').read_text()
        assert ('press = 35' in text) == (ident == ids[1])
    batch.window.close()
    panel.reject()
    window.set_project_batch_mode(False)


@pytest.mark.skipif(sys.platform == 'win32', reason='no build of Quantum ESPRESSO for Windows (a calculation goes to a server or WSL), and the fake pw.x is a POSIX script')
def test_crystal_quantum_espresso_bands(window, tmp_path, monkeypatch):
    # «Зонная структура» and «Плотность состояний» — the steps in one job (run.sh), fake pw.x and dos.x that
    # print the real outputs of pw.x 7.6 for silicon (tests/data/qe); the gap along the path, the plots, the CSV
    import sys
    import time

    from modules.compass.chemistry import surface
    from modules.sextant import install_tools, qe_inputs, qe_pseudo
    from tests.sextant.test_qe_inputs import silicon

    data = Path(__file__).resolve().parents[1] / 'data' / 'qe'
    scf, bands = (data / 'si_bands_pw76.out').read_text(encoding='utf-8').split('Program PWSCF')[1:3]
    (tmp_path / 'scf.txt').write_text('Program PWSCF' + scf, encoding='utf-8')
    (tmp_path / 'bands.txt').write_text('Program PWSCF' + bands, encoding='utf-8')
    tools = tmp_path / 'bin'
    tools.mkdir()
    fake = tools / 'pw.x'
    fake.write_text(f"""#!{sys.executable}
import sys
name = sys.argv[sys.argv.index('-in') + 1]
part = 'bands' if name == 'bands.in' else 'scf'
sys.stdout.write(open({str(tmp_path)!r} + '/' + part + '.txt').read())
""", encoding='utf-8')
    dos = tools / 'dos.x'
    dos.write_text(f"""#!{sys.executable}
import shutil, sys
shutil.copy({str(data / 'si_dos_pw76.dos')!r}, 'azimuth.dos')
sys.stdout.write('Program DOS v.7.6 starts\\n JOB DONE.\\n')
""", encoding='utf-8')
    for f in (fake, dos):
        f.chmod(0o755)
    monkeypatch.setattr(install_tools, 'qe_program', lambda *a, **k: fake)
    monkeypatch.setattr(qe_pseudo, 'installed', lambda *a, **k: True)
    monkeypatch.setattr(qe_pseudo, 'table', lambda *a, **k: {'Si': ('Si.upf', 30.0, 240.0)})
    monkeypatch.setattr(qe_inputs, 'valence', lambda *a, **k: 4.0)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    path = tmp_path / 'si.cif'
    path.write_text(surface.write_cif(silicon()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    panel = window.crystal_window.show_qe()
    panel.processes.setValue(1)  # the fake pw.x runs alone
    panel.task.setCurrentIndex(panel.task.findData(qe_inputs.BANDS_TASK))
    text = panel.preview.toPlainText()
    assert "calculation = 'bands'" in text and 'nbnd = 8' in text and 'K_POINTS crystal' in text and '# ---- scf.in' in text

    def finish():
        assert panel.start() is not None and (panel.folder / 'run.sh').is_file()
        deadline = time.monotonic() + 30
        while panel.result is None and time.monotonic() < deadline:
            time.sleep(0.1)
            panel.poll()
        assert panel.result is not None and panel.result.done and not panel.result.error, panel.status.text()

    finish()
    assert (panel.folder / 'path.json').is_file() and (panel.folder / 'bands.in').is_file()
    assert 'Щель по пути' in panel.summary.text() and '0.574' in panel.summary.text()
    assert panel.plot_button.isVisible() and not panel.open_button.isEnabled()
    plot = panel.show_plot()
    assert len(plot.plot.x) == 297 and [t[1] for t in plot.plot.ticks][:3] == ['Γ', 'X', 'W']
    assert abs(max(row[3] for row in plot.plot.energies)) < 0.01  # the top of the valence band at 0
    saved = plot.save(str(tmp_path / 'bands.csv'))
    assert saved and len(Path(saved).read_text(encoding='utf-8').splitlines()) == 298
    plot.reject()
    panel.task.setCurrentIndex(panel.task.findData(qe_inputs.DOS_TASK))
    assert "occupations = 'tetrahedra_opt'" in panel.preview.toPlainText() and '&DOS' in panel.preview.toPlainText()
    finish()
    assert (panel.folder / 'azimuth.dos').is_file() and panel.plot_button.text() == 'Показать плотность состояний'
    plot = panel.show_plot()
    assert len(plot.plot.dos) == 2207 and min(plot.plot.energies) < -11
    plot.reject()
    panel.reject()


def test_crystal_quantum_espresso_on_the_server(window, tmp_path, monkeypatch):
    # «Где — Сервер · serv3» in the panel of Quantum ESPRESSO: the fake SLURM server of tests/fake_server.py
    # with a fake pw.x in its PATH (it prints the real vc-relax output of silicon); the pseudopotential goes with the
    # folder (pseudo_dir './pseudo'), the job is queued, watched and finished as on this computer
    import os
    import stat
    import sys
    import time

    import pytest

    if os.name == 'nt':
        pytest.skip('the fake server is a set of POSIX scripts')
    from modules.compass.chemistry import surface
    from modules.sextant import keychain, qe_pseudo, remote
    from tests import fake_server
    from tests.sextant.test_qe_inputs import silicon

    server = fake_server.install(tmp_path, monkeypatch)
    monkeypatch.setattr(keychain, 'SESSION', {})
    monkeypatch.setattr(keychain, '_lib', lambda: None)
    data = Path(__file__).resolve().parents[1] / 'data' / 'qe' / 'si_primitive_scf_pw76.out'
    fake = server / 'bin' / 'pw.x'
    fake.write_text(f"#!{sys.executable}\nimport sys\nassert open('pseudo/Si.upf').read() == 'upf'\n"
                    f"sys.stdout.write(open({str(data)!r}).read())\n", encoding='utf-8')
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    library = tmp_path / 'sssp'
    library.mkdir()
    (library / 'Si.upf').write_text('upf', encoding='utf-8')
    monkeypatch.setattr(qe_pseudo, 'installed', lambda *a, **k: True)
    monkeypatch.setattr(qe_pseudo, 'table', lambda *a, **k: {'Si': ('Si.upf', 30.0, 240.0)})
    monkeypatch.setattr(qe_pseudo, 'folder', lambda *a, **k: library)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    window.preferences.remove(remote.PROFILES_KEY)
    remote.save(window.preferences, remote.ServerProfile('serv3', '192.0.2.103', 22, 'user', '~/azimuth/calculations'))
    path = tmp_path / 'si.cif'
    path.write_text(surface.write_cif(silicon()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    panel = window.crystal_window.show_qe()
    panel.processes.setValue(1)  # the fake pw.x runs alone
    assert panel.where.count() == 2 and panel.where.isVisibleTo(panel)
    panel.where.setCurrentIndex(panel.where.findData('server'))
    assert "pseudo_dir = './pseudo'" not in panel.preview.toPlainText()  # the file shown is the one of this computer
    assert 'serv3' in panel.status.text() and panel.run_button.isEnabled()
    try:
        assert panel.start() is not None, panel.status.text()
        assert "pseudo_dir = './pseudo'" in (panel.folder / 'pw.in').read_text() and (panel.folder / 'job.sh').is_file()
        deadline = time.monotonic() + 30
        while panel.result is None and time.monotonic() < deadline:
            time.sleep(0.1)
            panel.poll()
        assert panel.result is not None and panel.result.energy == -16.92417107, panel.status.text()
        assert 'Ry' in panel.summary.text()
    finally:
        window.preferences.remove(remote.PROFILES_KEY)
    panel.reject()


@pytest.mark.skipif(sys.platform == 'win32', reason='no build of Quantum ESPRESSO for Windows (a calculation goes to a server or WSL), and the fake pw.x is a POSIX script')
def test_sextant_quantum_espresso(window, tmp_path, monkeypatch):
    # the arrow of «Компас ·
    # Кристалл» leads to Sextant with the crystal tabs kept; the cards of a molecule — the form with the settings of
    # pw.x, the card of the crystal, the input file edited by hand and run as it is; a molecule tab — the page of a
    # molecule without Quantum ESPRESSO
    import sys
    import time

    from modules.compass.chemistry import surface
    from modules.sextant import install_tools, qe_pseudo
    from tests.sextant.test_qe_inputs import silicon

    data = Path(__file__).resolve().parents[1] / 'data' / 'qe' / 'si_primitive_scf_pw76.out'
    fake = tmp_path / 'pw.x'
    fake.write_text(f'#!{sys.executable}\nimport sys\nsys.stdout.write(open({str(data)!r}).read())\n', encoding='utf-8')
    fake.chmod(0o755)
    monkeypatch.setattr(install_tools, 'qe_program', lambda *a, **k: fake)
    monkeypatch.setattr(qe_pseudo, 'installed', lambda *a, **k: True)
    monkeypatch.setattr(qe_pseudo, 'table', lambda *a, **k: {'Si': ('Si.upf', 30.0, 240.0)})
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    tool = window.crystal_mode_tool
    assert window.program.findData('qe') < 0  # a molecule has no Quantum ESPRESSO
    path = tmp_path / 'si.cif'
    path.write_text(surface.write_cif(silicon()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    window.crystal_window.reject()
    window.viewer.set_selection([])
    assert window.crystal_tool.to_calculation()
    assert window.stack.currentIndex() == 1 and tool.active and window.calc_stack.currentWidget() is tool.page
    assert window.compass_mode == 'crystal' and window.crystal is not None  # the crystal tabs stay
    assert [tool.program_combo.itemData(k) for k in range(tool.program_combo.count())] == ['qe', 'cp2k'] + (
        [] if os.name == 'nt' else ['gpaw', 'siesta'])  # GPAW: 0.368.0, not on Windows  # + CP2K
    panel = tool.panel
    panel.processes.setValue(1)  # the fake pw.x runs alone
    assert 'nat = 2' in panel.preview.toPlainText() and panel.run_button.isEnabled()  # silicon, its primitive cell
    assert '2 атомов' in tool.facts.text()
    panel.supercell[0].setValue(2)  # a supercell along a
    assert 'nat = 4' in panel.preview.toPlainText() and '4 атомов' in tool.facts.text()
    panel.supercell[0].setValue(1)
    panel.vdw.setCurrentIndex(panel.vdw.findData('d3bj'))
    panel.kmode.setCurrentIndex(panel.kmode.findData('grid'))
    for box in panel.grid:
        box.setValue(6)
    text = panel.preview.toPlainText()
    assert 'dftd3_version = 4' in text and '  6 6 6 0 0 0' in text and not panel.grid_line.isHidden()
    # the functional and the charge of the cell (a non-local functional — without the correction)
    panel.vdw.setCurrentIndex(panel.vdw.findData(''))
    panel.functional.setCurrentIndex(panel.functional.findData('vdw-df2'))
    panel.charge.setValue(1)
    other = panel.preview.toPlainText()
    assert "input_dft = 'vdw-df2'" in other and 'tot_charge = 1' in other and 'vdw_corr' not in other
    assert panel.options().functional == 'vdw-df2' and panel.options().charge == 1
    panel.functional.setCurrentIndex(panel.functional.findData(''))
    panel.charge.setValue(0)
    panel.vdw.setCurrentIndex(panel.vdw.findData('d3bj'))
    assert panel.preview.toPlainText() == text
    # DFT+U — silicon has no d or f element; a U of an element not in the cell is an error of the settings
    assert 'не нужен' in panel.hubbard.placeholderText()
    panel.hubbard.setText('Ni 5')
    assert 'DFT+U' in panel.status.text() and not panel.run_button.isEnabled()
    # another crystal keeps the U of its own elements only, and its charge is 0
    from tests.sextant.test_hubbard import nickel_oxide

    silicon_crystal = panel.crystal
    panel.charge.setValue(1)
    assert panel.keep_for_crystal(nickel_oxide()) == ''  # Ni is there — kept
    assert panel.hubbard.text() == 'Ni 5' and panel.charge.value() == 0
    assert panel.keep_for_crystal(silicon_crystal) == 'Ni' and panel.hubbard.text() == ''
    assert panel.run_button.isEnabled() and 'DFT+U' not in panel.status.text()
    assert panel.preview.toPlainText() == text and panel.run_button.isEnabled()
    edited = text.replace("prefix = 'azimuth'", "prefix = 'azimuth'\n  ! by hand")
    panel.preview.setPlainText(edited)
    assert panel.input_edited and panel.reset_button.isVisibleTo(panel.reset_button.parentWidget())
    panel.spin.setChecked(True)  # the settings do not overwrite the file edited by hand
    assert panel.preview.toPlainText() == edited
    tool.calc_title.setText('si-test')
    assert panel.start() is not None and (panel.folder / 'pw.in').read_text() == edited.rstrip('\n') + '\n'
    assert 'si-test' in panel.folder.name
    # the calculation in the place of the input file, with Quill counting (as for a molecule)
    from PySide6.QtGui import QImageReader

    webp = b'webp' in [bytes(f) for f in QImageReader.supportedImageFormats()]  # Quill is webp (no plugin — no picture)
    assert tool.job_card.isVisibleTo(tool.page) and tool.preview_card.isHidden()
    assert tool.job_card.picture_name == ('calc-running' if webp else None)
    deadline = time.monotonic() + 20
    while panel.result is None and time.monotonic() < deadline:
        time.sleep(0.1)
        panel.poll()
    assert panel.result is not None and panel.result.energy == -16.92417107 and 'Ry' in panel.summary.text()
    assert tool.job_card.picture_name == ('calc-done' if webp else None) and 'scf' in tool.job_card.stage_keys
    tool.job_card.input_button.click()
    assert tool.job_slot.isHidden() and not tool.preview_card.isHidden()
    panel.reset_input()
    assert not panel.input_edited and 'nspin = 2' in panel.preview.toPlainText()
    # another crystal tab while a job runs — the page keeps the crystal computed, its picture too, and
    # says why
    import types

    tab, job = window.crystal, panel.job
    tool.thumb.set_molecule(None)
    try:
        window.crystal = (types.SimpleNamespace(),) + tuple(tab[1:])
        panel.job = types.SimpleNamespace(running=True)
        tool.update_card()
        assert tool.thumb.molecule is None and 'Идёт расчёт этого кристалла' in tool.facts.text()
    finally:
        window.crystal, panel.job = tab, job
    tool.update_card()
    assert tool.thumb.molecule is not None and 'Идёт расчёт этого' not in tool.facts.text()
    # NiO started without spin — the question; «Включить АФМ» — the antiferromagnetic order, which needs a supercell
    # (the Ni of this cubic cell of P 1 — fcc, frustrated); «Считать без спина» — asked once for the crystal
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(qe_pseudo, 'table', lambda *a, **k: {'Si': ('Si.upf', 30.0, 240.0), 'Ni': ('ni.upf', 45.0, 360.0),
                                                             'O': ('O.upf', 50.0, 400.0)})
    asked = []
    answer = [QMessageBox.StandardButton.Yes]
    monkeypatch.setattr(QMessageBox, 'question', lambda parent, title, text, *rest: asked.append(text) or answer[0])
    panel.reset_input()
    panel.spin.setChecked(False)
    nio = nickel_oxide()
    assert panel.set_crystal(nio, 'NiO') is not False
    assert panel.ask_magnetism() is False and 'Ni' in asked[-1]  # no two sublattices in this cell
    assert panel.spin.isChecked() and panel.order.currentData() == 'afm' and 'Антиферромагнитный' in panel.status.text()
    panel.supercell[0].setValue(2)
    text = panel.preview.toPlainText()
    assert '  Ni1 ' in text and '  Ni2 ' in text and 'tot_magnetization = 0' in text, panel.status.text()
    assert 'спин: антиферромагнитный' in tool.options_summary.text() or not tool.active
    panel.spin.setChecked(False)
    answer[0] = QMessageBox.StandardButton.No
    count = len(asked)
    assert panel.ask_magnetism() is True and panel.ask_magnetism() is True and len(asked) == count + 1
    panel.supercell[0].setValue(1)
    # a molecule tab: the page of a molecule
    window.crystal_tool.set_compass_mode('molecule')
    assert not tool.active and window.calc_stack.currentWidget() is window.calc_body
    window.navigate(0)
    window.navigate(1)
    assert not tool.active and window.calc_stack.currentWidget() is window.calc_body
    window.navigate(0)


@pytest.mark.skipif(sys.platform == 'win32', reason='no build of CP2K for Windows (a calculation goes to a server or WSL), and the fake cp2k is a POSIX script')
def test_sextant_cp2k(window, tmp_path, monkeypatch):
    # CP2K as the second program of a
    # crystal in Sextant — its tasks and rows, its input, a run of a fake CP2K that prints the output and writes the
    # files of a cell optimisation of tests/data/cp2k (written by hand), the relaxed cell; back to Quantum ESPRESSO
    import shutil
    import sys
    import time

    from modules.compass.chemistry import surface
    from modules.sextant import install_tools
    from tests.sextant.test_qe_inputs import silicon

    data = Path(__file__).resolve().parents[1] / 'data' / 'cp2k'
    fake = tmp_path / 'cp2k.ssmp'
    fake.write_text(f"""#!{sys.executable}
import shutil, sys
assert sys.argv[1:] == ['-i', 'azimuth.inp'] and '&FORCE_EVAL' in open('azimuth.inp').read()
for name in ('azimuth-pos-1.xyz', 'azimuth-1.cell'):
    shutil.copy({str(data)!r} + '/' + name, name)
sys.stdout.write(open({str(data / 'cellopt.out')!r}).read())
""", encoding='utf-8')
    fake.chmod(0o755)
    monkeypatch.setattr(install_tools, 'cp2k_program', lambda *a, **k: fake)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    path = tmp_path / 'si.cif'
    path.write_text(surface.write_cif(silicon()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    window.crystal_window.reject()
    window.viewer.set_selection([])
    assert window.crystal_tool.to_calculation()
    tool = window.crystal_mode_tool
    panel = tool.panel
    assert [tool.program_combo.itemData(k) for k in range(tool.program_combo.count())] == ['qe', 'cp2k'] + (
        [] if os.name == 'nt' else ['gpaw', 'siesta'])  # GPAW: 0.368.0, not on Windows
    tool.program_combo.setCurrentIndex(tool.program_combo.findData('cp2k'))
    # the fourth task of CP2K — the frequencies at Γ (cp2k_inputs.TASKS)
    assert panel.program == 'cp2k' and panel.task.count() == 4 and 'CP2K' in tool.preview_title.text()
    # the rows the two pages
    # share stand in the order of the molecule page; the electronic state and the SCF — in «Дополнительные настройки…»
    from PySide6.QtWidgets import QFormLayout

    def captions(form):
        out = []
        for r in range(form.rowCount()):
            item = form.itemAt(r, QFormLayout.ItemRole.LabelRole)
            text = item.widget().text() if item is not None and item.widget() is not None else ''
            if text and (not out or out[-1] != text):
                out.append(text)
        return out

    molecule, crystal = captions(window.main_form), captions(panel.form)
    shared = [t for t in molecule if t in crystal]
    # «Название» of a molecule is in «Дополнительные настройки…» by default (setup_rows), so not shared
    assert shared[:4] == ['Программа', 'Задача', 'Метод', 'Базис'] and 'Ресурсы' in shared
    assert [t for t in crystal if t in shared] == shared
    assert 'Заряд ячейки' not in crystal and 'Сходимость SCF' not in crystal
    assert panel.form.contentsMargins().left() == 0 and panel.form.contentsMargins().top() == 0
    # one width of the captions
    first = [f.itemAt(0, QFormLayout.ItemRole.LabelRole).widget() for f in (panel.form, window.main_form)]
    assert first[0].minimumWidth() == first[1].minimumWidth() > 0
    assert tool.options_button.isVisibleTo(tool.page) and 'заряд 0' in tool.options_summary.text()
    assert tool.show_options() is tool.options_dialog
    tool.options_dialog.close()
    assert panel.task.findData('Частоты (точка Γ)') >= 0
    assert panel.form.isRowVisible(panel.basis) and not panel.form.isRowVisible(panel.k_line)
    text = panel.preview.toPlainText()
    # the primitive cell of 3.84 Å at the Γ point — the supercell 3 × 3 × 3 of 11.5 Å, chosen by itself
    assert [b.value() for b in panel.supercell] == [3, 3, 3] and 'Осторожно' not in panel.note.text()
    assert '&FORCE_EVAL' in text and 'DZVP-MOLOPT-SR-GTH' in text and text.count('      Si ') == 54
    # the functional of CP2K — its own row (that of Quantum ESPRESSO hidden)
    assert panel.form.isRowVisible(panel.cp2k_functional) and not panel.form.isRowVisible(panel.functional_line)
    panel.cp2k_functional.setCurrentIndex(panel.cp2k_functional.findData('BLYP'))
    assert 'POTENTIAL GTH-BLYP' in panel.preview.toPlainText() and panel.options().functional == 'BLYP'
    # GFN1-xTB — no rows of the basis, the density grid and the D3 choice
    panel.cp2k_functional.setCurrentIndex(panel.cp2k_functional.findData('GFN1-XTB'))
    assert 'METHOD xTB' in panel.preview.toPlainText() and not panel.form.isRowVisible(panel.basis)
    extra = next(f for f in panel.extra_forms if f.indexOf(panel.hubbard) >= 0)  # «Дополнительные настройки…»
    assert not panel.form.isRowVisible(panel.cp2k_cut_line) and not extra.isRowVisible(panel.hubbard)
    panel.cp2k_functional.setCurrentIndex(panel.cp2k_functional.findData('PBE'))
    assert panel.preview.toPlainText() == text and panel.form.isRowVisible(panel.basis)
    panel.supercell[0].setValue(1)  # the user's own choice stays, and is warned about
    assert [b.value() for b in panel.supercell] == [1, 3, 3] and 'Осторожно' in panel.note.text()
    panel.supercell[0].setValue(3)
    panel.task.setCurrentIndex(panel.task.findData('Оптимизация с ячейкой'))
    assert 'RUN_TYPE CELL_OPT' in panel.preview.toPlainText() and 'CP2K найден' in panel.status.text()
    assert panel.start() is not None and panel.folder.name.startswith('cp2k-')
    deadline = time.monotonic() + 20
    while panel.result is None and time.monotonic() < deadline:
        time.sleep(0.1)
        panel.poll()
    r = panel.result
    assert r is not None and r.done and r.energy_hartree == -31.5813, panel.status.text()
    assert 'a = 5.4700' in panel.summary.text() and panel.open_button.isEnabled()
    # a finished run — «Перейти в Компас» and «Перейти в Спектр», as after the run of a molecule
    assert tool.job_card.compass_button.isVisibleTo(tool.job_card) and tool.job_card.spectrum_button.isVisibleTo(tool.job_card)
    steps = panel.optimization_steps()  # the three frames of azimuth-pos-1.xyz with their cells
    assert [round(s.crystal.cell.a, 4) for s in steps] == [5.431, 5.45, 5.47]
    # no Molden file of the fake CP2K — no button of AIM; with the file for Multiwfn of the real CsCl and
    # the points Multiwfn found in it (the program itself is not run here) — the table of the kinds of bonds and its CSV
    assert panel.aim_button.isHidden() and 'Multiwfn' not in panel.summary.text()
    from azimuth import tasks
    from modules.spectrum.wavefunction import multiwfn

    data = Path(__file__).resolve().parents[1] / 'data' / 'multiwfn'
    cps = multiwfn.parse_cps((data / 'crystal_topology_cp2k-CsCl-20261112-144541__CPprop.txt').read_text(encoding='utf-8'))
    panel.multiwfn_file = data / 'crystal_cscl333_geometry.molden'
    monkeypatch.setattr(panel, 'multiwfn_found', lambda: Path('/opt/Multiwfn'))
    monkeypatch.setattr(multiwfn, 'run_topology', lambda *a, **k: (cps, '', '2026.10.28', []))
    monkeypatch.setattr(tasks, 'run_waiting', lambda parent, title, work, total=0, alone=True: work(lambda *a: True))
    aim = panel.show_aim()
    assert aim is not None and aim.table.rowCount() == 3 and aim.table.item(0, 0).text() == 'Cl–Cs'
    assert aim.table.item(0, 1).text() == '3.59' and 'замкнутые оболочки' in aim.table.item(0, 7).text()
    assert aim.table.item(0, 2).text() == 'Cl: 8, Cs: 8'
    assert 'Найдены не все' in aim.note.text() and '= 17' in aim.note.text()  # 17 points Cs–Cs missed by Multiwfn
    assert (panel.folder / 'aim-bonds.csv').read_text(encoding='utf-8').splitlines()[1].startswith('Cl–Cs,3.59,')
    aim.close()
    from modules.spectrum.wavefunction import crystal_aim

    recorded = crystal_aim.parse_charges((data / 'crystal_cm5_a_cp2k-CsCl-20261112-144541.txt').read_text(encoding='utf-8'))
    monkeypatch.setattr(crystal_aim, 'run_charges', lambda *a, **k: (recorded, '', '2026.10.28'))
    charges = panel.show_charges()
    assert charges is not None and charges.table.rowCount() == 2 and charges.table.item(0, 3).text() == '+0.547'
    assert (panel.folder / 'charges.csv').read_text(encoding='utf-8').splitlines()[1] == '1,Cs,0.299477,0.546776'
    charges.close()
    # the run of a project shown again — the panel opened later finds the last finished CP2K run in the
    # project of the crystal, shows its summary and the buttons of Multiwfn (no new run needed)
    from azimuth import crystal_projects
    from modules.compass.chemistry import surface

    manifest = crystal_projects.create(tmp_path / 'projects', 'CsCl', surface.write_cif(panel.crystal))
    run = Path(manifest).parent / 'calculations' / panel.folder.name
    shutil.copytree(panel.folder, run)
    shutil.copyfile(data / 'crystal_cscl333_geometry.molden', run / 'azimuth-MOS-1_0.molden')
    crystal_projects.record_run(manifest, {'folder': f'calculations/{run.name}', 'program': 'cp2k'})
    monkeypatch.setattr(panel, 'jobs_root', lambda: Path(manifest).parent / 'calculations')
    panel.aim_button.hide()
    panel.summary.setText('')
    assert panel.show_last_run() and panel.folder == run
    assert 'Последний расчёт проекта' in panel.summary.text() and 'Волновая функция для Multiwfn' in panel.summary.text()
    # the buttons of Multiwfn are not on
    # the page of Sextant (nor windows of their own) — the analysis is in Compass and Spectrum
    assert not panel.aim_button.isVisibleTo(tool.page) and not panel.charges_button.isVisibleTo(tool.page)
    assert not panel.aim_button.isWindow() and not panel.charges_button.isWindow()
    tool.program_combo.setCurrentIndex(tool.program_combo.findData('qe'))
    assert panel.program == 'qe' and panel.task.count() == 16 and not panel.form.isRowVisible(panel.basis)  # + E(V), E(ε), five series, Bader, optics
    assert [b.value() for b in panel.supercell] == [1, 1, 1]  # the k points of pw.x: no supercell of the Γ point
    shutil.rmtree(tmp_path / 'jobs', ignore_errors=True)
    tool.job_card.compass_button.click()  # back to the crystal in Compass
    assert window.stack.currentIndex() == 0 and window.compass_mode == 'crystal'


def test_the_steps_of_the_optimization_of_a_crystal(window):
    # the vc-relax of silicon (pw.x 7.6) step by step in «Компас · Кристалл»
    from modules.compass.chemistry import crystal_steps
    from modules.spectrum.readers import qe

    window.dirty = False
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
    window.crystal_window.reject()
    text = (Path(__file__).resolve().parents[1] / 'data' / 'qe' / 'si2_vcrelax_pw76.out').read_text(encoding='utf-8')
    steps = crystal_steps.make_steps(qe.steps(text), 'Si')
    window.trajectory_tool.load_crystal_steps(steps, 'оптимизация QE · Si')
    drawer = window.drawer
    assert len(drawer.steps) == 3 and drawer.current == 2 and window.browsing and window.trajectory_button.isChecked()
    assert [a.symbol for a in window.viewer.molecule.atoms] == ['Si', 'Si']
    assert window.viewer.ghost is not None and 'ΔV +2.05 %' in drawer.detail.text()
    edges = window.viewer.cell_lines
    drawer.select(0)
    assert window.viewer.ghost is None and window.viewer.cell_lines != edges
    drawer.select(2)
    window.trajectory_tool.adopt_trajectory_step()
    assert not window.browsing and abs(window.crystal[0].cell.a - 3.866076314) < 1e-6
    assert [s.symbol for s in window.crystal[0].sites] == ['Si', 'Si']
    # the real CELL_OPT of CsCl (CP2K 2026.2): «Взять» gives the cell of the file in its group P m -3 m, in this tab
    from modules.compass.chemistry import crystal as cr
    from modules.spectrum.readers import cp2k

    # a crystal opened in a crystal project goes into it, in its tab — the step taken above is
    # a change of that tab, and «Заменить структуру?» would be asked; it is let go here
    window.dirty = False
    window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
    window.crystal_window.reject()
    projects_before = list(window.project_sessions)
    original = window.crystal[0]
    found = crystal_steps.make_steps(cp2k.steps(Path(__file__).resolve().parents[1] / 'data' / 'cp2k' / 'cscl_cellopt'),
                                     'CsCl', original)
    window.trajectory_tool.load_crystal_steps(found, 'оптимизация CP2K · CsCl')
    assert len(drawer.steps) == 11 and 'P m -3 m' in drawer.detail.text()
    window.trajectory_tool.adopt_trajectory_step()
    kept = window.crystal[0]
    assert kept.space_group == original.space_group and abs(kept.cell.a - 5.2841042045) < 1e-6
    assert [s.label for s in kept.sites] == [s.label for s in original.sites] and window.project_sessions == projects_before
    for d in window.all_documents():
        d.dirty = False


def test_the_last_run_of_a_crystal_project_in_its_program(window, tmp_path, monkeypatch):
    # a crystal put into the panel — the program of its last run, that run with its buttons and its optimized cell; a
    # program the user picks stays; the item «авто» of the occupations says what it chose (CsCl — an insulator); the
    # card — CsCl, not the block
    import shutil

    from azimuth import crystal_projects
    from modules.compass.actions.qe_window import QePanel
    from modules.compass.chemistry import crystal as cr
    from modules.compass.chemistry import crystal_symmetry

    cif = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'CsCl.cif'
    manifest = crystal_projects.create(tmp_path, 'CsCl', cif.read_text(encoding='utf-8'))
    shutil.copytree(Path(__file__).resolve().parents[1] / 'data' / 'cp2k' / 'cscl_cellopt',
                    Path(manifest).parent / 'calculations' / 'cp2k-CsCl-1')
    crystal_projects.record_run(manifest, {'folder': 'calculations/cp2k-CsCl-1', 'program': 'cp2k'})
    crystal = cr.parse_cif(cif.read_text(encoding='utf-8'))
    assert crystal_symmetry.empirical_formula(crystal) == 'CsCl'
    panel = QePanel(window, None, '', None, compact=False, where_in_form=False)
    monkeypatch.setattr(panel, 'jobs_root', lambda: Path(manifest).parent / 'calculations')
    assert panel.program == 'qe'
    panel.set_crystal(crystal, 'CsCl')
    assert panel.program == 'cp2k' and panel.program_box.currentData() == 'cp2k'
    assert 'Последний расчёт проекта: cp2k-CsCl-1' in panel.summary.text() and panel.open_button.isEnabled()
    assert len(panel.optimization_steps()) == 11
    assert panel.occupations.itemText(panel.occupations.findData('auto')) == 'авто: изолятор — фиксированные'
    panel.program_box.setCurrentIndex(panel.program_box.findData('qe'))  # the user's choice
    assert panel.program == 'qe' and 'Последний расчёт' not in panel.summary.text()
    panel.deleteLater()


def test_an_energy_of_a_crystal_has_its_tab_in_spectrum(window, monkeypatch):
    # «Энергия и шаги» is there for every run — an energy has its one row, no plots; an output with no step —
    # Quill says where the result is
    from types import SimpleNamespace

    from modules.compass.chemistry import crystal_results
    from modules.spectrum.views.crystal_view import CrystalResultsView

    view = CrystalResultsView(window)
    row = {'step': 0, 'energy': -192.306765, 'a': 2.9475, 'b': 2.9475, 'c': 2.9475, 'volume': 18.1}
    monkeypatch.setattr(crystal_results, 'steps', lambda run: [(None, None, [0, 1])])
    monkeypatch.setattr(crystal_results, 'steps_table', lambda raw: [row] if raw else [])
    view.show_empty(False)
    view.show_optimization(SimpleNamespace())
    tab = view.optimization_tab
    view.tabs.setCurrentIndex(tab)
    assert view.tabs.isTabVisible(tab) and view.tabs.tabText(tab) == 'Энергия и шаги'
    assert view.steps_table.rowCount() == 1 and view.steps_table.item(0, 1).text() == '−192.30676500'
    assert view.steps_table.isVisibleTo(view) and not view.energy_plot.isVisibleTo(view)
    assert view.empty.isVisibleTo(view) and 'один шаг' in view.empty_text.text()  # Quill in the card of the plots
    monkeypatch.setattr(crystal_results, 'steps', lambda run: [])
    view.show_optimization(SimpleNamespace())
    assert view.tabs.isTabVisible(tab) and view.empty.isVisibleTo(view) and 'строке внизу' in view.empty_text.text()
    assert view.steps_table.rowCount() == 0
    view.show_empty(True)
    assert 'Секстанте' in view.empty_text.text()


def test_a_crystal_output_opens_with_its_steps(window, monkeypatch):
    # solid chlorine at 10 GPa (CRYSTAL17) — its last structure in
    # its cell and group (C m c e), the 23 points of the optimization in the drawer, a line of what the run gave; the
    # elastic tensor of another run in a table; the critical points of TOPOND in a table
    from modules.compass.actions import crystal_code_window

    data = Path(__file__).resolve().parents[1] / 'data' / 'crystal'
    said = []
    monkeypatch.setattr(window, 'notify', lambda text, ms=8000: said.append(text))
    assert window.opening_tool.file_kind(str(data / 'chlorine-10gpa.out')) == 'crystal_output'
    window.opening_tool.open_path(str(data / 'chlorine-10gpa.out'))
    assert window.crystal[0].number == 64 and len(window.drawer.steps) == 23
    assert any('CRYSTAL17' in t and 'давление 10.00 ГПа' in t and 'щель 3.334 эВ' in t for t in said)
    # the method and the energy of the output in its project
    from azimuth import crystal_projects

    method, energy, *_ = crystal_projects.cells(window.research_path(), crystal_projects.info(window.research_path()))
    assert method.startswith('CRYSTAL17') and 'свой базис' in method and energy == '-1839.604326'
    window.opening_tool.open_path(str(data / 'rubsud-elastic.out'))
    table = crystal_code_window.WINDOWS['elastic'].table
    assert table.rowCount() == 6 and table.item(0, 1).text() == '149.49'
    crystal_code_window.WINDOWS['elastic'].close()
    assert window.opening_tool.file_kind(str(data / 'brbenz-topond.outp')) == 'crystal_output'
    window.opening_tool.open_path(str(data / 'brbenz-topond.outp'))
    table = crystal_code_window.WINDOWS['topond'].table
    assert table.rowCount() == 10 and table.item(7, 1).text() == 'связь' and table.item(7, 2).text().startswith('C')
    crystal_code_window.WINDOWS['topond'].close()


def test_crystal_input_window(window, tmp_path, monkeypatch):
    # «Расчёт → Входной файл CRYSTAL…» — the input
    # of the crystal shown, as the choices make it; a pressure only for the optimization of the cell; saved as .d12
    from PySide6.QtWidgets import QFileDialog

    from modules.compass.actions import crystal_code_window

    window.opening_tool.open_path(str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' /
                                      'benzoic_acid.cif'))
    shown = crystal_code_window.show(window)
    text = shown.preview.toPlainText()
    assert '\nCRYSTAL\n0 0 0\n14\n' in text and 'OPTGEOM\nFULLOPTG' in text and 'BASISSET\nPOB-TZVP' in text
    shown.pressure.setValue(1.5)
    assert 'EXTPRESS' in shown.preview.toPlainText()
    shown.task.setCurrentIndex(list(crystal_code_window.ci.TASKS).index('Упругие константы'))
    assert not shown.pressure.isEnabled() and shown.pressure.value() == 0 and 'ELASTCON' in shown.preview.toPlainText()
    target = tmp_path / 'benzoic.d12'
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', lambda *a, **k: (str(target), ''))
    assert shown.save() == str(target) and target.read_text(encoding='utf-8') == shown.preview.toPlainText()
    shown.close()


@pytest.mark.skipif(sys.platform == 'win32', reason='no build of CP2K for Windows (a calculation goes to a server or WSL), and the fake cp2k is a POSIX script')
def test_the_quick_xtb_of_a_crystal(window, tmp_path, monkeypatch):
    # «Расчёт → Быстрый расчёт xtb» of a crystal — GFN1-xTB of CP2K at once, without the page of Sextant (its settings
    # untouched), the progress on the pill, a line at the end, the steps of an optimization in the tab
    import sys
    import time

    from PySide6.QtWidgets import QApplication

    from modules.compass.actions import crystal_quick
    from modules.compass.chemistry import surface
    from modules.sextant import install_tools
    from tests.sextant.test_qe_inputs import silicon

    data = Path(__file__).resolve().parents[1] / 'data' / 'cp2k'
    fake = tmp_path / 'cp2k.ssmp'
    fake.write_text(f"""#!{sys.executable}
import shutil, sys
text = open('azimuth.inp').read()
assert sys.argv[1:] == ['-i', 'azimuth.inp'] and 'METHOD xTB' in text and 'CELL_OPT' in text
for name in ('azimuth-pos-1.xyz', 'azimuth-1.cell'):
    shutil.copy({str(data)!r} + '/' + name, name)
sys.stdout.write(open({str(data / 'cellopt.out')!r}).read())
""", encoding='utf-8')
    fake.chmod(0o755)
    monkeypatch.setattr(install_tools, 'cp2k_program', lambda *a, **k: fake)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    said = []
    monkeypatch.setattr(window, 'notify', lambda text, *a, **k: said.append(text))
    path = tmp_path / 'si.cif'
    path.write_text(surface.write_cif(silicon()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    if window.crystal_window.isVisible():
        window.crystal_window.reject()
    assert [t for t, _, _ in crystal_quick.TASKS] == ['Энергия', 'Оптимизация атомов', 'Оптимизация с ячейкой']
    panel = crystal_quick.run(window, 'Оптимизация с ячейкой')
    assert panel is not None and panel.program == 'cp2k' and panel.cp2k_functional.currentData() == 'GFN1-XTB'
    assert crystal_quick.running(window) and crystal_quick.run(window, 'Энергия') is None  # one at a time
    end = time.monotonic() + 30
    while crystal_quick.running(window) and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.05)
    end = time.monotonic() + 5
    while not any('закончен' in t for t in said) and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.05)
    assert any(t.startswith('Быстрый расчёт кристалла закончен: E = ') for t in said), said
    assert window.crystal_mode_tool.panel is None or window.crystal_mode_tool.panel.cp2k_functional.currentData() != 'GFN1-XTB'
    if window.browsing:
        window.trajectory_tool.leave_trajectory()
    window.crystal_tool.set_compass_mode('molecule')
    window.dirty = False
    window.new_molecule()


def test_the_fields_of_the_crystal_setup_move_into_the_dialog(window, app, tmp_path):
    # the page of a crystal as that of a molecule (0.222.0): no scrolling, the rarer fields in «Дополнительные
    # настройки…» → «Задача», «Поля…» chooses; every task of both programs fits the window of 1133 × 730
    from modules.compass.chemistry import surface
    from modules.sextant import setup_rows as sr
    from tests.sextant.test_qe_inputs import silicon

    path = tmp_path / 'si.cif'
    path.write_text(surface.write_cif(silicon()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    window.crystal_window.reject()
    window.viewer.set_selection([])
    assert window.crystal_tool.to_calculation()
    tool = window.crystal_mode_tool
    panel, rows = tool.panel, tool.setup_rows
    # Quantum ESPRESSO is compared with the literature (docs/plans/CRYSTAL_VALIDATION.md) — no mark; CP2K is not yet:
    # marked in the title, the reason in its tip
    assert tool.unverified.text() == 'Постановка задачи' and tool.unverified.toolTip() == ''
    assert panel.set_program('cp2k') and tool.unverified.text().endswith('не проверено')
    assert 'числа ещё не сверены с литературой' in tool.unverified.toolTip()
    assert panel.set_program('qe') and tool.unverified.text() == 'Постановка задачи'
    try:
        rows.reset()
        inside = tool.options_dialog.forms[-1]
        assert tool.options_dialog.groups[-1][0] == 'Задача'
        assert rows.form_of(tool.calc_title) is inside and rows.form_of(panel.relax_line) is inside
        assert rows.form_of(panel.k_line) is panel.form and rows.form_of(panel.vdw) is panel.form
        rows.toggle('relax', True)
        assert rows.form_of(panel.relax_line) is panel.form
        rows.toggle('vdw', False)
        assert rows.form_of(panel.vdw) is inside and rows.form_of(panel.cp2k_vdw) is inside  # both programs' rows
        assert window.preferences.value(sr.CRYSTAL_KEY) is not None
        rows.reset()
        # as the page of a molecule: no colons after the names (polish.colon_labels takes a widget whose own layout is
        # a form), the values of the fields in their middle
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QAbstractSpinBox

        from azimuth import polish

        holder = panel.form.parentWidget()
        assert polish._form_of(holder) is None  # so no colons are added when it is shown
        assert all(s.alignment() & Qt.AlignmentFlag.AlignHCenter for s in holder.findChildren(QAbstractSpinBox))
        window.resize(1133, 730)
        window.show()
        for program in ('qe', 'cp2k'):
            tool.program_combo.setCurrentIndex(tool.program_combo.findData(program))
            for k in range(panel.task.count()):
                panel.task.setCurrentIndex(k)
                app.processEvents()
                need = holder.minimumSizeHint().height()
                assert need <= holder.height(), (program, panel.task.itemText(k), need, holder.height())
                assert window.height() <= 731, (program, panel.task.itemText(k), window.height())
        # the window of the installation of the programs — in the place of the input file of the crystal (it went into the
        # hidden card of the molecule), «Входной файл» brings the file back
        jw = window.show_job_window()
        assert tool.shows_install(window.job_window) and tool.install_slot.isVisible() and not tool.preview_card.isVisible()
        window.show_input_card()
        assert tool.preview_card.isVisible() and not tool.install_slot.isVisible()
        del jw
        # a program hides the rows of the other wherever they stand
        tool.program_combo.setCurrentIndex(tool.program_combo.findData('qe'))
        rows.toggle('vdw', False)
        assert panel.cp2k_vdw.isHidden() and not panel.vdw.isHidden()
    finally:
        rows.reset()
        tool.program_combo.setCurrentIndex(tool.program_combo.findData('qe'))


@pytest.mark.skipif(sys.platform == 'win32', reason='the fake pw.x is a POSIX script (Windows runs only .exe)')
def test_crystal_series_shown_by_the_panel(window, tmp_path, monkeypatch):
    # the panel of Quantum ESPRESSO with a pw.x that prints, for the n-th input of a series, the n-th real run of
    # tests/data/qe: the elastic constants of MgO, the grids N × N × 1 of graphene and its Dirac cone — what the
    # summary says and which plot the button opens
    import sys
    import time

    from modules.compass.chemistry import crystal as cr, surface
    from modules.sextant import install_tools, qe_inputs, qe_pseudo
    from tests.compass.test_layer import graphene

    data = Path(__file__).resolve().parents[1] / 'data' / 'qe'
    tools = tmp_path / 'bin'
    tools.mkdir()
    fake = tools / 'pw.x'
    fake.write_text(f"""#!{sys.executable}
import re, sys
name = sys.argv[sys.argv.index('-in') + 1]
source = {{'ela': 'mgo_elastic_pw76.out', 'kpt': 'graphene_kpt_pw76.out', 'scf': 'graphene_bands_pw76.out',
          'ban': 'graphene_bands_pw76.out'}}[name[:3]]
runs = open({str(data)!r} + '/' + source, encoding='utf-8').read().split('Program PWSCF')[1:]
index = 1 if name == 'bands.in' else 0 if name == 'scf.in' else int(re.search(r'\\d+', name).group()) - 1
sys.stdout.write('     Program PWSCF' + runs[index])
""", encoding='utf-8')
    fake.chmod(0o755)
    monkeypatch.setattr(install_tools, 'qe_program', lambda *a, **k: fake)
    monkeypatch.setattr(qe_pseudo, 'installed', lambda *a, **k: True)
    monkeypatch.setattr(qe_pseudo, 'table', lambda *a, **k: {'Mg': ('Mg.upf', 30.0, 240.0), 'O': ('O.upf', 50.0, 400.0),
                                                           'C': ('C.upf', 45.0, 360.0)})
    pseudo = tmp_path / 'pseudo-library'  # Windows copies the files beside the job (qe_run.copy_pseudo)
    pseudo.mkdir()
    for name in ('Mg.upf', 'O.upf', 'C.upf'):
        (pseudo / name).write_text('<UPF/>', encoding='utf-8')
    monkeypatch.setattr(qe_pseudo, 'folder', lambda *a, **k: pseudo)
    monkeypatch.setattr(qe_inputs, 'valence', lambda *a, **k: 4.0)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')

    def opened(crystal, name):
        path = tmp_path / name
        path.write_text(surface.write_cif(crystal), encoding='utf-8')
        window.dirty = False
        window.opening_tool.open_path(str(path))
        panel = window.crystal_window.show_qe()
        panel.processes.setValue(1)
        return panel

    def finish(panel, task):
        panel.task.setCurrentIndex(panel.task.findData(task))
        time.sleep(1.1)  # the folder of a run is named to the second: the fake pw.x ends within it
        assert panel.start() is not None, panel.status.text()
        deadline = time.monotonic() + 60
        while panel.result is None and time.monotonic() < deadline:
            time.sleep(0.1)
            panel.poll()
        assert panel.result is not None and panel.result.done and not panel.result.error, panel.status.text()

    magnesia = cr.parse_cif('data_MgO\n_cell_length_a 4.2486\n_cell_length_b 4.2486\n_cell_length_c 4.2486\n'
                            "_space_group_name_H-M_alt 'F m -3 m'\nloop_\n_atom_site_label\n_atom_site_fract_x\n"
                            '_atom_site_fract_y\n_atom_site_fract_z\nMg1 0 0 0\nO1 0.5 0.5 0.5\n')
    panel = opened(magnesia, 'mgo.cif')
    finish(panel, qe_inputs.ELASTIC_TASK)
    assert (panel.folder / 'elastic.json').is_file() and (panel.folder / 'ela19.in').is_file()
    assert 'C₁₁ = 276.3' in panel.summary.text() and '153.5' in panel.summary.text()
    assert panel.plot_button.isVisible() and panel.plot_button.text() == 'Показать E(ε)'
    plot = panel.show_plot()
    assert len(plot.plot.series) == 3 and all(len(points) == 7 for _, _, points, _ in plot.plot.series)
    plot.plot.resize(640, 420)
    plot.plot.grab()
    assert len(Path(plot.save(str(tmp_path / 'elastic.csv'))).read_text(encoding='utf-8').splitlines()) == 22
    plot.reject()
    panel.reject()

    panel = opened(graphene(), 'graphene.cif')
    finish(panel, qe_inputs.KGRID_TASK)
    assert panel.plot_button.text() == 'Показать сходимость' and 'кратным 3' in panel.summary.text()
    plot = panel.show_plot()
    assert plot.plot.labels[0] == '6 × 6 × 1' and plot.plot.marked == [True, False, True, False, True, True, True, True]
    assert 'Уровень Ферми' in plot.note.text() and '-1.6887' in plot.note.text()
    plot.plot.resize(640, 420)
    plot.plot.grab()
    plot.reject()
    finish(panel, qe_inputs.BANDS_TASK)
    assert 'Конус Дирака' in panel.summary.text() and '0.831' in panel.summary.text()
    plot = panel.show_plot()
    assert [t[1] for t in plot.plot.ticks] == ['Γ', 'M', 'K', 'Γ'] and len(plot.plot.model) == len(plot.plot.x) == 162
    cone = panel.cone_window
    assert cone.plot.xrange is not None and 't = 2ħv_F' in cone.note.text() and 'Наклоны зон' in cone.note.text()
    for shown in (plot, cone):
        shown.plot.resize(640, 420)
        shown.plot.grab()
        shown.reject()
    panel.reject()


def test_the_grid_of_cp2k_follows_the_elements(window):
    # the box «CUTOFF» takes what the elements need while nobody typed in it; a value typed stays
    from modules.compass.chemistry import crystal as cr

    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.dirty = False
    window.opening_tool.open_example_path(str(examples / 'Si_diamond.cif'))
    window.crystal_window.reject()
    panel = window.crystal_mode_tool.panel
    salt = cr.parse_cif((examples / 'NaCl_rock_salt.cif').read_text(encoding='utf-8'))
    silicon = cr.parse_cif((examples / 'Si_diamond.cif').read_text(encoding='utf-8'))
    assert panel.set_crystal(silicon, 'Si') and panel.cutoff.value() == 400
    assert panel.set_crystal(salt, 'NaCl') and panel.cutoff.value() == 950
    assert panel.set_crystal(silicon, 'Si') and panel.cutoff.value() == 400
    panel.cutoff.setValue(600)
    assert panel.set_crystal(salt, 'NaCl') and panel.cutoff.value() == 600
    for d in window.all_documents():
        d.dirty = False


def test_an_output_of_pw_x_opens_as_its_crystal(window, tmp_path, monkeypatch):
    # 0.249.1 (the feedback of 2026-11-18: «Файл → Открыть…» or a drop of a pw.out did nothing — it was taken for an
    # output of ORCA): a pw.out alone — its crystal in a project of its own, the run in it, Spectrum on its results; a
    # pw.out of a run of a crystal project — that project, Spectrum on that run
    import shutil

    from azimuth import crystal_projects
    from modules.compass.chemistry.surface import write_cif
    from modules.spectrum.readers import qe

    data = Path(__file__).resolve().parents[1] / 'data' / 'qe'
    run = tmp_path / 'qe-graphite_scf-20261118'
    run.mkdir()
    shutil.copy(data / 'graphite_scf_pw76_mpi.out', run / 'pw.out')
    (run / 'out').mkdir()  # the wave functions: left where they are
    (run / 'out' / 'wfc1.hdf5').write_bytes(b'0' * 16)
    warned = []
    monkeypatch.setattr(window, 'error', lambda exc: warned.append(exc))
    assert window.opening_tool.file_kind(str(run / 'pw.out')) == 'qe_output'
    window.dirty = False
    window.opening_tool.open_path(str(run / 'pw.out'))
    assert not warned and window.crystal[0].title.startswith('qe_graphite')  # the name of the folder, as CIF writes it
    project = Path(window.research_path())
    assert crystal_projects.is_crystal(project) and (project.parent / 'calculations' / run.name / 'pw.out').is_file()
    assert not (project.parent / 'calculations' / run.name / 'out').exists()
    view = window.crystal_results
    assert window.results_stack.currentWidget() is view and len(view.run_list) == 1
    assert '-36.884726 Eh' in view.line.text() and 'a = 2.4640' in view.line.text()
    # a run of a crystal project
    cif = write_cif(qe.crystal_of((data / 'si_primitive_scf_pw76.out').read_text(encoding='utf-8'), 'Si'))
    manifest = crystal_projects.create(tmp_path / 'projects', 'Si', cif)
    for name, source in (('first', 'si_scf_pw76.out'), ('second', 'si_primitive_scf_pw76.out')):
        folder = Path(manifest).parent / 'calculations' / name
        folder.mkdir(parents=True)
        shutil.copy(data / source, folder / 'pw.out')
        crystal_projects.record_run(manifest, {'folder': f'calculations/{name}', 'task': 'Энергия', 'time': '',
                                               'program': 'qe'})
    window.opening_tool.open_path(str(Path(manifest).parent / 'calculations' / 'first' / 'pw.out'))
    assert not warned and Path(window.research_path()).resolve() == Path(manifest).resolve()
    assert window.crystal_results.run.folder.name == 'first' and window.crystal_results.runs.currentIndex() == 0


def test_a_crystal_in_siesta(window, tmp_path, monkeypatch):
    # 0.369.0: SIESTA as the fourth program of a crystal — the script as the input, a run of a fake Python that prints
    # the real vc-relax of silicon (tests/data/siesta_crystal), the summary, the steps of the relaxation
    import os
    import sys
    import time

    import pytest

    if os.name == 'nt':
        pytest.skip('SIESTA has no build for Windows here: the program is not offered there')
    from modules.compass.chemistry import surface
    from modules.sextant import install_tools
    from tests.sextant.test_qe_inputs import silicon

    data = Path(__file__).resolve().parents[1] / 'data' / 'siesta_crystal' / 'si_vc.out'
    fake = tmp_path / 'python'
    fake.write_text(f"""#!{sys.executable}
import sys
assert sys.argv[1:] == ['-u', 'azimuth.py'] and 'kgrid_Monkhorst_Pack' in open('azimuth.py').read()
sys.stdout.write(open({str(data)!r}).read())
""", encoding='utf-8')
    fake.chmod(0o755)
    monkeypatch.setattr(install_tools, 'siesta_program', lambda *a, **k: fake)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    path = tmp_path / 'si.cif'
    path.write_text(surface.write_cif(silicon()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    panel = window.crystal_window.show_qe()
    panel.processes.setValue(1)
    assert panel.set_program('siesta') and panel.program == 'siesta'
    assert [panel.task.itemData(k) for k in range(panel.task.count())] == ['Энергия', 'Оптимизация атомов',
                                                                           'Оптимизация с ячейкой']
    panel.task.setCurrentIndex(panel.task.findData('Оптимизация с ячейкой'))
    text = panel.preview.toPlainText()
    assert "'task': 'vc-relax'" in text and 'MD.VariableCell true' in text and panel.run_button.isEnabled()
    assert panel.start() is not None and (panel.folder / 'azimuth.py').is_file()
    deadline = time.monotonic() + 20
    while panel.result is None and time.monotonic() < deadline:
        time.sleep(0.1)
        panel.poll()
    r = panel.result
    assert r is not None and r.done and r.version == 'SIESTA 5.4.2'
    assert (panel.folder / 'siesta.out').is_file() and len(panel.optimization_steps()) == 4
    assert panel.set_program('qe') and panel.program == 'qe'


def test_a_crystal_in_gpaw(window, tmp_path, monkeypatch):
    # 0.368.0: GPAW as the third program of a crystal — its tasks, the script as the input, a run of a fake Python
    # that prints the real vc-relax of silicon (tests/data/gpaw_crystal), the summary, the steps of the relaxation
    import os
    import sys
    import time

    import pytest

    if os.name == 'nt':
        pytest.skip('GPAW has no build for Windows: the program is not offered there')
    from modules.compass.chemistry import surface
    from modules.sextant import install_tools
    from tests.sextant.test_qe_inputs import silicon

    data = Path(__file__).resolve().parents[1] / 'data' / 'gpaw_crystal' / 'si_vc.out'
    fake = tmp_path / 'python'
    fake.write_text(f"""#!{sys.executable}
import sys
assert sys.argv[1:] == ['-u', 'azimuth.py'] and 'SETTINGS' in open('azimuth.py').read()
sys.stdout.write(open({str(data)!r}).read())
""", encoding='utf-8')
    fake.chmod(0o755)
    monkeypatch.setattr(install_tools, 'gpaw_program', lambda *a, **k: fake)
    # 0.378.2: the input of Quantum ESPRESSO at the end needs its pseudopotentials — on a computer without them (the
    # runners of GitHub) the preview was empty and the test failed from 0.368.0 on; as the other tests of pw.x here
    from modules.sextant import qe_pseudo

    monkeypatch.setattr(qe_pseudo, 'installed', lambda *a, **k: True)
    monkeypatch.setattr(qe_pseudo, 'table', lambda *a, **k: {'Si': ('Si.upf', 30.0, 240.0)})
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    path = tmp_path / 'si.cif'
    path.write_text(surface.write_cif(silicon()), encoding='utf-8')
    window.dirty = False
    window.opening_tool.open_path(str(path))
    panel = window.crystal_window.show_qe()
    panel.processes.setValue(1)
    assert panel.set_program('gpaw') and panel.program == 'gpaw'
    assert [panel.task.itemData(k) for k in range(panel.task.count())] == ['Энергия', 'Оптимизация атомов',
                                                                           'Оптимизация с ячейкой',
                                                                           'Фононные ветви и плотность состояний']  # 0.372.0
    panel.task.setCurrentIndex(panel.task.findData('Оптимизация с ячейкой'))
    text = panel.preview.toPlainText()
    assert "'task': 'vc-relax'" in text and 'from gpaw import GPAW, PW' in text and panel.run_button.isEnabled()
    assert panel.start() is not None and (panel.folder / 'azimuth.py').is_file()
    deadline = time.monotonic() + 20
    while panel.result is None and time.monotonic() < deadline:
        time.sleep(0.1)
        panel.poll()
    r = panel.result
    assert r is not None and r.done and r.energy_hartree == pytest.approx(-580.032417232813)
    assert (panel.folder / 'gpaw.out').is_file() and len(panel.optimization_steps()) == 3
    assert panel.set_program('qe') and panel.program == 'qe' and 'nat = 2' in panel.preview.toPlainText()
