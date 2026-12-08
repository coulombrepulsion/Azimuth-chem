"""The calculation of a crystal in GPAW (modules/sextant/gpaw_crystal.py) and its reader
(modules/spectrum/readers/gpaw_crystal.py), 0.368.0.

Oracles: the k-points of Quantum ESPRESSO for the same spacing (qe_inputs.grid_of) — the same grid; the PBE lattice
parameter of silicon of the literature, 5.47 Å (the relaxed cell of tests/data/gpaw_crystal, a = |a1|·√2 of the fcc
primitive cell); the gap of silicon on the grid ≈ 0.6 eV (PBE); NaCl is no metal (fixed occupations).
"""

import ast
from pathlib import Path

import numpy as np
import pytest

from modules.compass.chemistry import crystal as cr
from modules.sextant import gpaw_crystal, qe_inputs
from modules.spectrum.readers import gpaw_crystal as reader
from modules.spectrum.readers.outputs import program

ROOT = Path(__file__).parents[2]
DATA = ROOT / 'tests' / 'data' / 'gpaw_crystal'


def crystal(name):
    return cr.primitive(cr.parse_cif((ROOT / 'examples' / '10-crystals' / name).read_text(encoding='utf-8')))


def settings(script):
    line = next(l for l in script.splitlines() if l.startswith('SETTINGS = '))
    return ast.literal_eval(line[len('SETTINGS = '):])


def test_the_script_of_silicon_and_its_settings():
    si = crystal('Si_diamond.cif')
    script = gpaw_crystal.gpaw_script(si, 'Оптимизация с ячейкой', qe_inputs.Options(ecutwfc=40, forces=1e-3), 0.25)
    compile(script, 'azimuth.py', 'exec')
    s = settings(script)
    assert s['task'] == 'vc-relax' and s['kpts'] == list(qe_inputs.grid_of(si, 0.25)) and not s['metal']
    assert s['ecut'] == pytest.approx(40 * 13.605693122994) and s['fmax'] == pytest.approx(0.0257110, abs=1e-6)
    assert [a[0] for a in s['atoms']] == ['Si', 'Si'] and s['xc'] == 'PBE'
    metal = settings(gpaw_crystal.gpaw_script(si, 'Энергия', qe_inputs.Options(occupations='smearing', smearing='mv'),
                                              0.3))
    assert metal['metal'] and metal['smearing'] == 'marzari-vanderbilt' and metal['ecut'] == gpaw_crystal.ECUT_DEFAULT


@pytest.mark.parametrize('task, options, words', [
    ('Зонная структура', qe_inputs.Options(), 'задачу'),
    ('Энергия', qe_inputs.Options(functional='pbesol'), 'PBE и LDA'),
    ('Энергия', qe_inputs.Options(vdw='d3'), 'дисперсионной'),
    ('Энергия', qe_inputs.Options(hubbard=(('Si', '3p', 1.0),)), 'DFT\\+U'),
    ('Оптимизация с ячейкой', qe_inputs.Options(dofree='2Dxy'), 'всю ячейку'),
])
def test_what_is_not_written_for_gpaw(task, options, words):
    with pytest.raises(ValueError, match=words):
        gpaw_crystal.gpaw_script(crystal('Si_diamond.cif'), task, options, 0.25)


def test_the_outputs_read_as_those_of_pw_x():
    scf = (DATA / 'si_scf.out').read_text(encoding='utf-8')
    assert reader.is_gpaw_crystal(scf) and program(scf) != 'GPAW'  # not a molecule job of Spectrum
    r = reader.read(scf)
    assert r.done and r.converged and r.version == 'GPAW 26.11.0' and r.calculation == 'scf'
    assert r.energy_hartree == pytest.approx(-580.0321577447429) and r.energy == pytest.approx(r.energy_hartree * 2)
    assert r.lowest - r.highest == pytest.approx(0.58, abs=0.05)  # the gap of PBE on the grid
    vc = reader.read((DATA / 'si_vc.out').read_text(encoding='utf-8'))
    assert vc.converged and vc.steps == 3 and abs(vc.pressures[-1]) < 1.0  # kbar
    assert np.linalg.norm(vc.cell[0]) * np.sqrt(2) == pytest.approx(5.47, abs=0.01)
    steps = reader.steps((DATA / 'si_vc.out').read_text(encoding='utf-8'))
    assert len(steps) == 3 and steps[0][0] > steps[-1][0] and steps[-1][2][0][0] == 'Si'
    nacl = reader.read((DATA / 'nacl_scf.out').read_text(encoding='utf-8'))
    assert nacl.lowest - nacl.highest > 4 and nacl.fermi is None
    failed = reader.read('@@AZIMUTH {"kind": "start", "program": "GPAW", "version": "26.11.0", "task": "scf"}\n'
                         '@@AZIMUTH {"kind": "error", "type": "KohnShamConvergenceError", "message": "Did not converge!"}\n')
    assert not failed.done and 'Did not converge' in failed.error and failed.energy is None


def test_the_phonons_by_phonopy_0_372_0():
    """«Фононные ветви и плотность состояний»: the supercell of edges ≥ 10 Å, its k-grid divided, the q of the path
    given (those of path.json — one count), the files of matdyn.x."""
    from modules.sextant import qe_paths

    si = crystal('Si_diamond.cif')
    assert gpaw_crystal.TASKS[qe_inputs.DISPERSION_TASK] == 'phonons'
    assert gpaw_crystal.supercell(si) == (3, 3, 3)  # |a| = 3.84 Å of the fcc primitive cell
    path = qe_paths.path(si).fractions
    script = gpaw_crystal.gpaw_script(si, qe_inputs.DISPERSION_TASK, qe_inputs.Options(), 0.25, qpoints=path[:5])
    compile(script, 'azimuth.py', 'exec')
    s = settings(script)
    assert s['task'] == 'phonons' and s['supercell'] == [3, 3, 3] and len(s['qpoints']) == 5
    assert s['supercell_kpts'] == [-(-k // 3) for k in s['kpts']]
    assert (s['freq_file'], s['phdos_file']) == (qe_inputs.FREQ_FILE, qe_inputs.PHDOS_FILE)
    whole = settings(gpaw_crystal.gpaw_script(si, qe_inputs.DISPERSION_TASK, qe_inputs.Options(), 0.25))
    assert len(whole['qpoints']) == len(path)
    assert "&plot nbnd={:4d}, nks={:4d} /\\n" in script  # one line of the header in the script


def test_the_phonons_of_silicon_shown_as_those_of_matdyn_x():
    """A run of Phonopy + GPAW (tests/data/gpaw_crystal/si_phonons: the primitive cell of Si_diamond.cif, a = 5.43 Å,
    300 eV, a supercell 2×2×2 of 16 atoms, its grid 2×2×2 centred on Γ): read by the window as the files of matdyn.x.
    Oracles: the optical mode at Γ of silicon ≈ 517 cm⁻¹ (experiment; PBE ≈ 510), threefold; no imaginary frequency;
    the density of states integrates to 3N = 6 per cell."""
    from types import SimpleNamespace

    from modules.compass.actions import qe_results

    folder = DATA / 'si_phonons'
    branches, path, dos = qe_results.phonon_data(SimpleNamespace(folder=folder))
    assert len(branches) == len(path['x']) == 297 and [t[1] for t in path['ticks']][:2] == ['Γ', 'X']
    gamma = branches[0]
    assert gamma[:3] == pytest.approx([0, 0, 0], abs=1e-3) and gamma[3:] == pytest.approx([511.9] * 3, abs=0.5)
    assert min(v for row in branches for v in row) > -1.0
    nu, g = np.array(dos[0]), np.array(dos[1])
    assert float(np.sum(g) * (nu[1] - nu[0])) == pytest.approx(6.0, abs=0.1)
    done = reader.read((folder / 'gpaw.out').read_text(encoding='utf-8'))
    assert done.done and done.calculation == 'phonons' and done.energy_hartree == pytest.approx(-580.032, abs=1e-3)
