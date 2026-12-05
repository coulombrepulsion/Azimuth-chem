"""A run of GROMACS as a result (modules/spectrum/readers/gromacs.py) and the tab «МД» of Spectrum (views/md_view.py).

Oracles: the files of real runs of GROMACS 2026.3 (tests/data/gromacs/NOTICE.md) — the energies of a box of SPC/E
(md_energy.xvg, 501 frames, density ≈ 0.9996 g/cm³), the RMSD of crambin (101 frames), the six frames of 216 waters
(md.xtc with the atoms of md.gro, 648 atoms); the log is the banner and the last line mdrun writes
(«:-) GROMACS - gmx mdrun, 2026.3-conda_forge (-:», «Finished mdrun on rank 0 …»).
"""

import shutil
from pathlib import Path

import pytest

from tests.gui_support import *  # noqa: F401,F403

DATA = Path(__file__).resolve().parents[1] / 'data' / 'gromacs'
LOG = ('                :-) GROMACS - gmx mdrun, 2026.3-conda_forge (-:\n\nGROMACS version:     2026.3-conda_forge\n'
       '   nsteps                         = 50000\n\nFinished mdrun on rank 0 Sat Dec  5 03:17:13 2026\n')


def run_folder(folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'md.log').write_text(LOG, encoding='utf-8')
    shutil.copy(DATA / 'md_energy.xvg', folder / 'md_energy.xvg')
    shutil.copy(DATA / 'crambin_rmsd.xvg', folder / 'md_rmsd.xvg')
    shutil.copy(DATA / 'md.xtc', folder / 'md_whole.xtc')
    shutil.copy(DATA / 'md.gro', folder / 'md_whole.gro')
    return folder / 'md.log'


def test_the_log_and_what_is_beside_it(tmp_path):
    from modules.spectrum.readers import outputs

    log = run_folder(tmp_path / 'run')
    assert outputs.program(LOG) == 'GROMACS'
    output = outputs.read_any(LOG, log)
    assert output.program == 'GROMACS 2026.3' and output.normal_exit and output.dynamics
    assert len(output.steps) == 6 and len(output.geometry.atoms) == 648
    assert output.steps[1].geometry.title == 'GROMACS · МД, 0.02 пс'
    assert [list(s.columns) for s in output.md_series] == [
        ['Potential', 'Kinetic En.', 'Total Energy', 'Temperature', 'Pressure', 'Density'], ['RMSD']]
    assert any(n.startswith('Плотность: 0.99') for n in output.notes)
    assert any(n.startswith('RMSD остова белка: 0.0') for n in output.notes)
    assert 'optimization_unconverged' not in output.facts and 'optimization_unconfirmed' not in output.facts
    # the log of another stage, a log alone, an unfinished one: what it says, no series
    nvt = tmp_path / 'run' / 'nvt.log'
    nvt.write_text(LOG, encoding='utf-8')
    assert outputs.read_any(LOG, nvt).md_series == () and outputs.read_any(LOG, nvt).steps == ()
    cut = LOG.replace('Finished mdrun', 'Step 1000')
    alone = outputs.read_any(cut, tmp_path / 'other' / 'md.log')
    assert not alone.normal_exit and alone.notes[0].startswith('mdrun не дошёл до конца')


def test_the_tab_md_of_spectrum(window, tmp_path):
    log = run_folder(tmp_path / 'run')
    assert window.open_output_path(str(log)) is True
    assert window.result_tabs.isTabVisible(window.md_tab)
    panel = window.md_panel
    assert panel.quantity.currentData() == 'Density' and panel.table.rowCount() == 7
    assert panel.table.item(5, 0).text() == 'Плотность' and panel.table.item(5, 3).text() == 'g/cm³'
    assert panel.table.item(5, 1).text().startswith('0.99')
    rows, header = panel.csv_rows()
    assert header == ['time_ps', 'Density_g/cm³'] and len(rows) == 501 and 0.99 < rows[0][1] < 1.01
    panel.quantity.setCurrentIndex(panel.quantity.findData('RMSD'))
    assert panel.plot.title == 'RMSD остова белка, nm' and len(panel.plot.values) == 101
    panel.plot.grab()
    assert panel.load(object()) is False and panel.table.rowCount() == 0  # a result of another program: no tab


def test_compass_opens_the_log_with_its_frames(window, tmp_path):
    log = run_folder(tmp_path / 'run')
    window.opening_tool.open_path(str(log))
    assert len(window.molecule.atoms) == 648 and len(window.drawer.steps) == 6
