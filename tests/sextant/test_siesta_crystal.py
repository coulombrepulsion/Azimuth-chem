"""The calculation of a crystal in SIESTA (modules/sextant/siesta_crystal.py, 0.369.0) and the reading of its output
(modules/spectrum/readers/gpaw_crystal.py — the records of GPAW).

Oracles: the k-points of Quantum ESPRESSO for the same spacing (qe_inputs.grid_of); the PBE lattice parameter of
silicon, 5.47 Å of plane waves — 5.48 with the DZP orbitals of SIESTA (tests/data/siesta_crystal: a = |a1|·√2 of the
fcc primitive cell); the PBE gap of silicon ≈ 0.6 eV; NaCl an insulator with a gap of some 5 eV.
"""

import ast
from pathlib import Path

import numpy as np
import pytest

from modules.compass.chemistry import crystal as cr
from modules.sextant import qe_inputs, siesta_crystal
from modules.spectrum.readers import gpaw_crystal as reader
from modules.spectrum.readers.outputs import program

ROOT = Path(__file__).parents[2]
DATA = ROOT / 'tests' / 'data' / 'siesta_crystal'


def crystal(name):
    return cr.primitive(cr.parse_cif((ROOT / 'examples' / '10-crystals' / name).read_text(encoding='utf-8')))


def settings(script):
    line = next(l for l in script.splitlines() if l.startswith('SETTINGS = '))
    return ast.literal_eval(line[len('SETTINGS = '):])


def test_the_script_of_silicon_and_its_settings():
    si = crystal('Si_diamond.cif')
    script = siesta_crystal.siesta_crystal_script(si, 'Оптимизация с ячейкой', qe_inputs.Options(forces=1e-3), 0.25)
    compile(script, 'azimuth.py', 'exec')
    s = settings(script)
    assert s['task'] == 'vc-relax' and s['kpts'] == list(qe_inputs.grid_of(si, 0.25)) and not s['metal']
    assert s['fmax'] == pytest.approx(0.0257110, abs=1e-6) and [a[0] for a in s['atoms']] == ['Si', 'Si']
    assert 'MD.VariableCell true' in script and 'kgrid_Monkhorst_Pack' in script
    metal = settings(siesta_crystal.siesta_crystal_script(
        si, 'Энергия', qe_inputs.Options(occupations='smearing', smearing='mv', degauss=0.02), 0.3))
    assert metal['metal'] and metal['smearing'] == 'MP' and metal['temperature_ry'] == pytest.approx(0.02)


@pytest.mark.parametrize('task, options, words', [
    ('Зонная структура', qe_inputs.Options(), 'задачу'),
    ('Энергия', qe_inputs.Options(vdw='d3'), 'дисперсионной'),
    ('Энергия', qe_inputs.Options(hubbard=(('Si', '3p', 1.0),)), 'DFT\\+U'),
    ('Оптимизация с ячейкой', qe_inputs.Options(dofree='2Dxy'), 'всю ячейку'),
])
def test_what_is_not_written_for_siesta(task, options, words):
    with pytest.raises(ValueError, match=words):
        siesta_crystal.siesta_crystal_script(crystal('Si_diamond.cif'), task, options, 0.25)


def test_the_outputs_read_as_those_of_pw_x():
    vc_text = (DATA / 'si_vc.out').read_text(encoding='utf-8')
    assert reader.is_siesta_crystal(vc_text) and not reader.is_gpaw_crystal(vc_text)
    assert program(vc_text) != 'SIESTA'  # not a molecule job of Spectrum
    vc = reader.read(vc_text)
    assert vc.done and vc.converged and vc.version == 'SIESTA 5.4.2' and vc.calculation == 'vc-relax'
    assert vc.steps == 4 and abs(vc.pressures[-1]) < 1.0 and vc.pressures[0] > 20  # kbar: the cell grew
    assert np.linalg.norm(vc.cell[0]) * np.sqrt(2) == pytest.approx(5.48, abs=0.01)
    assert vc.lowest - vc.highest == pytest.approx(0.60, abs=0.05)
    assert vc.energy == pytest.approx(vc.energy_hartree * 2)
    steps = reader.steps(vc_text)
    assert len(steps) == 4 and steps[0][0] > steps[-1][0] and steps[-1][2][0][0] == 'Si'
    nacl = reader.read((DATA / 'nacl_scf.out').read_text(encoding='utf-8'))
    assert nacl.done and nacl.calculation == 'scf' and nacl.steps == 0
    assert nacl.lowest - nacl.highest == pytest.approx(5.15, abs=0.1) and nacl.fermi is None
    assert nacl.pressures and abs(nacl.pressures[-1]) > 0  # the stress of an energy too (MD.VariableCell, 0 steps)
    failed = reader.read('@@AZIMUTH {"kind": "start", "program": "SIESTA", "version": "5.4.2", "task": "scf"}\n'
                         '@@AZIMUTH {"kind": "error", "type": "RuntimeError", "message": "SIESTA ended with code 1"}\n')
    assert not failed.done and failed.error.startswith('SIESTA:') and failed.energy is None
