"""«Расчёт → Молекулярная динамика (GROMACS)…» of Compass (modules/compass/actions/gromacs_window.py).

A fake gmx (a Python script) does what each command of run.sh leaves behind: solvate — system.gro and «SOL n» in
topol.top; grompp — the .tpr; mdrun -deffnm X — X.gro, X.cpt, X.edr, X.xtc; energy — md_energy.xvg of a real run of
GROMACS 2026.3 (tests/data/gromacs); trjconv — the XTC and GRO of a real water box. The window runs the real run.sh with
it: the stages said in order, the averages of the real run summed up, the plot filled, the trajectory opened in Compass
with its 6 frames of 648 atoms. A fake that fails in NVT: its code and output said, no result.
"""

import os
import sys
from pathlib import Path

import pytest

from tests.gui_support import *  # noqa: F401,F403

DATA = Path(__file__).resolve().parents[1] / 'data' / 'gromacs'
POSIX = pytest.mark.skipif(os.name == 'nt', reason='run.sh is a POSIX script')

FAKE_GMX = '''#!{python}
import os, shutil, sys
DATA = {data!r}
args = sys.argv[1:]
command = args[0]
def option(name):
    return args[args.index(name) + 1] if name in args else None
print('fake gmx', command)
if command == 'pdb2gmx':
    assert os.path.isfile(option('-f')) and option('-ff') and option('-water')
    shutil.copy(os.path.join(DATA, 'md.gro'), option('-o'))
    open(option('-p'), 'w').write('[ molecules ]\\nProtein_chain_A 1\\n')
elif command in ('editconf', 'genion'):
    if command == 'genion':
        sys.stdin.read()
    shutil.copy(os.path.join(DATA, 'md.gro'), option('-o'))
elif command == 'rms':
    sys.stdin.read()
    open(option('-o'), 'w').write('@    title "RMSD"\\n0 0.0\\n1 0.08\\n2 0.1\\n')
elif command == 'solvate':
    shutil.copy(os.path.join(DATA, 'md.gro'), option('-o'))
    with open(option('-p'), 'a') as top:
        top.write('SOL 216\\n')
elif command == 'grompp':
    open(option('-o'), 'w').write('tpr')
elif command == 'mdrun':
    name = option('-deffnm')
    if os.environ.get('FAKE_GMX_FAIL') == name:
        print('Fatal error: the fake failed in', name)
        sys.exit(1)
    shutil.copy(os.path.join(DATA, 'md.gro'), name + '.gro')
    shutil.copy(os.path.join(DATA, 'md.xtc'), name + '.xtc')
    open(name + '.log', 'w').write(':-) GROMACS - gmx mdrun, 2026.3-conda_forge (-:\\nFinished mdrun on rank 0\\n')
    for suffix in ('.cpt', '.edr'):
        open(name + suffix, 'w').write('x')
elif command == 'energy':
    sys.stdin.read()
    shutil.copy(os.path.join(DATA, 'md_energy.xvg'), option('-o'))
elif command == 'trjconv':
    sys.stdin.read()
    out = option('-o')
    shutil.copy(os.path.join(DATA, 'md.xtc' if out.endswith('.xtc') else 'md.gro'), out)
'''


FAKE_ACPYPE = '''#!{python}
import os, shutil, sys
args = sys.argv[1:]
base = args[args.index('-b') + 1]
assert os.environ.get('AMBERHOME') and args[args.index('-a') + 1] == 'gaff2'
print('fake acpype', ' '.join(args))
os.makedirs(base + '.acpype', exist_ok=True)
shutil.copy(os.path.join({data!r}, 'md.gro'), os.path.join(base + '.acpype', base + '_GMX.gro'))
for name in (base + '_GMX.itp', 'posre_' + base + '.itp'):
    open(os.path.join(base + '.acpype', name), 'w').write('; fake\\n')
'''


def fake_acpype(folder):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'acpype'
    path.write_text(FAKE_ACPYPE.format(python=sys.executable, data=str(DATA)), encoding='utf-8')
    path.chmod(0o755)
    return path


def fake_gmx(folder):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'gmx'
    path.write_text(FAKE_GMX.format(python=sys.executable, data=str(DATA)), encoding='utf-8')
    path.chmod(0o755)
    return path


def wait_for(window, app, seconds=60):
    import time

    end = time.monotonic() + seconds
    while window.process is not None and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.02)
    assert window.process is None


@POSIX
def test_a_run_of_water_and_its_result(window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from modules.compass.actions.gromacs_window import GromacsWindow

    opened = []
    md = GromacsWindow(window, fake_gmx(tmp_path / 'bin'), opened.append, root=tmp_path / 'runs')
    md.threads.setValue(1)
    stages = []
    monkeypatch.setattr(md, '_say_stage', lambda: stages.append(md.stage_shown))
    folder = md.start()
    assert folder is not None and folder.parent == tmp_path / 'runs' and (folder / 'run.sh').is_file()
    assert md.start() is None  # one run at a time
    wait_for(md, QApplication.instance())
    assert md.finished_code == 0, md.log.toPlainText()
    assert stages == ['prepare', 'em', 'nvt', 'npt', 'md', 'analysis', 'done']
    assert 'SOL 216' in (folder / 'topol.top').read_text()
    assert 'fake gmx mdrun' in md.log.toPlainText()
    summary = md.summary.text()
    assert summary.startswith('Рабочая МД: 501 кадров энергии') and 'Плотность: 0.99' in summary
    assert md.quantity.currentData() == 'Density' and len(md.plot.values) == 501
    assert 0.99 < md.plot.values[0] < 1.01  # g/cm³
    md.quantity.setCurrentIndex(md.quantity.findData('Temperature'))
    assert md.plot.title.startswith('Температура, K')
    md.plot.grab()  # painted without an error
    assert md.trajectory_button.isEnabled() and md.open_trajectory_of_run()
    assert opened == [str(folder / 'md.log')]  # 0.322.0: the result — the frames in Compass, the plots in Spectrum
    window.opening_tool.open_path(opened[0])  # the trajectory with the atoms of md_whole.gro beside
    assert len(window.molecule.atoms) == 648 and window.result_tabs.isTabVisible(window.md_tab)


@POSIX
def test_a_protein_of_a_pdb_file(window, tmp_path):
    # 0.320.0: crambin (tests/data/protein/1crn.pdb) — the run.sh of a protein run by the fake gmx; the window says the
    # RMSD of the backbone beside the energies and plots it on its own time axis
    from PySide6.QtWidgets import QApplication

    from modules.compass.actions.gromacs_window import GromacsWindow

    pdb = Path(__file__).resolve().parents[1] / 'data' / 'protein' / '1crn.pdb'
    md = GromacsWindow(window, fake_gmx(tmp_path / 'bin'), None, root=tmp_path / 'runs', structure=pdb)
    assert md.system.currentData() == 'protein' and md.structure_name.text() == '1crn.pdb'
    assert md.form.isRowVisible(md.margin) and not md.form.isRowVisible(md.box)
    md.salt.setValue(0.1)
    folder = md.start()
    assert folder.name.startswith('1crn-')
    wait_for(md, QApplication.instance())
    assert md.finished_code == 0, md.log.toPlainText()
    run = (folder / 'run.sh').read_text()
    assert '-ff oplsaa -water spce -ignh' in run and '-neutral -conc 0.1' in run
    assert (folder / 'protein.pdb').read_text().count('\nATOM  ') + 1 == 327  # the 327 atoms of crambin
    assert 'RMSD остова белка: 0.06 nm' in md.summary.text()  # three values: too few for blocks
    md.quantity.setCurrentIndex(md.quantity.findData('RMSD'))
    assert md.plot.values == (0.0, 0.08, 0.1) and md.plot.title == 'RMSD остова белка, nm'
    md.system.setCurrentIndex(md.system.findData('water'))
    assert md.form.isRowVisible(md.box) and not md.structure_button.isVisibleTo(md)
    empty = GromacsWindow(window, fake_gmx(tmp_path / 'bin2'), None, root=tmp_path / 'runs2')
    empty.system.setCurrentIndex(empty.system.findData('protein'))
    assert empty.start() is None and 'нужен файл PDB' in empty.stage.text()
    assert not (tmp_path / 'runs2').exists()  # nothing made for a refused run


@POSIX
def test_a_molecule_of_the_tab_in_water(window, tmp_path, monkeypatch):
    # 0.321.0: the structure of the tab (methanol with its hydrogens) → molecule.pdb → acpype (GAFF2) → the chain
    from PySide6.QtWidgets import QApplication

    from modules.compass.actions.gromacs_window import GromacsWindow

    window.opening_tool.load_smiles('CO')
    md = GromacsWindow(window, fake_gmx(tmp_path / 'bin'), None, root=tmp_path / 'runs',
                       acpype=fake_acpype(tmp_path / 'amber' / 'bin'), tab_molecule=lambda: window.molecule)
    stages = []
    monkeypatch.setattr(md, '_say_stage', lambda: stages.append(md.stage_shown))
    md.system.setCurrentIndex(md.system.findData('molecule'))
    assert md.forcefield.currentData() == 'amber99sb-ildn' and md.water.currentData() == 'tip3p'
    assert md.form.isRowVisible(md.charge) and md.form.isRowVisible(md.margin) and not md.form.isRowVisible(md.box)
    md.charge.setValue(1)
    folder = md.start()
    assert folder.name.startswith('molecule-')
    wait_for(md, QApplication.instance())
    assert md.finished_code == 0, md.log.toPlainText()
    assert stages == ['prepare', 'parameters', 'em', 'nvt', 'npt', 'md', 'analysis', 'done']
    pdb = (folder / 'molecule.pdb').read_text()
    assert pdb.count('HETATM') == 6 and ' MOL ' in pdb  # CH3OH
    assert '-c bcc -a gaff2 -n 1 -o gmx' in (folder / 'run.sh').read_text()
    assert (folder / 'MOL.itp').is_file() and md.summary.text().startswith('Рабочая МД')
    lonely = GromacsWindow(window, fake_gmx(tmp_path / 'bin3'), None, root=tmp_path / 'runs3',
                           tab_molecule=lambda: window.molecule)
    lonely.system.setCurrentIndex(lonely.system.findData('molecule'))
    assert lonely.start() is None and 'Нет acpype' in lonely.stage.text()


@POSIX
def test_a_failed_run_and_no_gromacs(window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from modules.compass.actions.gromacs_window import GromacsWindow

    monkeypatch.setenv('FAKE_GMX_FAIL', 'nvt')
    md = GromacsWindow(window, fake_gmx(tmp_path / 'bin'), None, root=tmp_path / 'runs')
    md.start()
    wait_for(md, QApplication.instance())
    assert md.finished_code != 0
    assert 'остановился с кодом' in md.stage.text() and 'the fake failed in nvt' in md.stage.text()
    assert md.summary.text() == '' and not md.trajectory_button.isEnabled()
    assert md.show_folder(md.folder) is False and 'нет md_energy.xvg' in md.summary.text()
    missing = GromacsWindow(window, None)
    assert not missing.start_button.isEnabled() and missing.start() is None
    assert 'Установить программы' in missing.stage.text()


def test_the_menu_opens_the_window(window, monkeypatch):
    from modules.sextant import install_tools

    monkeypatch.setattr(install_tools, 'gromacs_program', lambda root=None: None)
    shown = window.gromacs_tool.open_window()
    assert shown.isVisible() and shown is window.gromacs_tool.open_window()
    shown.close()
