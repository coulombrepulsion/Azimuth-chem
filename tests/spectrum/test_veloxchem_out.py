"""The outputs of the VeloxChem jobs of Sextant read by Spectrum (modules/spectrum/readers/veloxchem_out.py, 0.363.0).

Oracles: water B3LYP/def2-SVP of PySCF 2.15.1 and ORCA 6.0.1 (tests/data/veloxchem/README.md); the rotatory strengths
of a chiral molecule (methyloxirane) are signed and of the size of 10⁻⁴⁰ cgs; a frozen bond keeps its length.
"""

from pathlib import Path

import numpy as np
import pytest

from modules.spectrum.readers.outputs import program, read_any

DATA = Path(__file__).parents[1] / 'data' / 'veloxchem'


def read(name):
    return read_any((DATA / name).read_text(encoding='utf-8'))


def test_frequencies_against_pyscf_and_orca():
    text = (DATA / 'water_optfreq.out').read_text(encoding='utf-8')
    assert program(text) == 'VeloxChem'
    out = read_any(text)
    assert out.program == 'VeloxChem 1.0rc4' and out.optimization_converged and len(out.steps) == 4
    assert [m.index for m in out.modes] == [6, 7, 8]
    assert [m.frequency for m in out.modes] == pytest.approx([1638.7, 3791.5, 3886.6], abs=1.0)  # PySCF
    assert [m.frequency for m in out.modes] == pytest.approx([1637.6, 3786.9, 3881.9], abs=6.0)  # ORCA
    assert [m.intensity for m in out.modes] == pytest.approx([55.5, 4.9, 27.0], abs=0.3)


def test_a_solvent_and_dispersion_lower_the_energy():
    gas = read('water_optfreq.out').energies[0]
    assert read('water_d4_pcm.out').energies[-1] < gas


def test_uv_vis_and_ecd():
    tda = read('formaldehyde_tda.out').absorption
    assert len(tda) == 5 and tda[0].fosc < 1e-6 and max(e.fosc for e in tda) > 0.1  # n → π* dark, π → π* bright
    ecd = read('methyloxirane_ecd.out').absorption
    assert len(ecd) == 5 and all(e.rotatory is not None and 1 < abs(e.rotatory) < 100 for e in ecd)
    assert {np.sign(e.rotatory) for e in ecd} == {-1.0, 1.0}


def test_a_frozen_bond_an_open_shell_and_an_error():
    fixed = read('water_fixed.out')
    a, b = fixed.initial_geometry.atoms, fixed.geometry.atoms
    assert np.linalg.norm(np.subtract(a[0].position, a[1].position)) == pytest.approx(
        np.linalg.norm(np.subtract(b[0].position, b[1].position)), abs=1e-6)
    assert read('oh_uks.out').energies == (pytest.approx(-75.66733482, abs=1e-7),)
    error = read_any('@@AZIMUTH {"kind": "start", "program": "VeloxChem", "version": "1.0rc4", "method": "B3LYP"}\n'
                     '@@AZIMUTH {"kind": "geometry", "atoms": [["He", 0, 0, 0]]}\n'
                     '@@AZIMUTH {"kind": "error", "type": "RuntimeError", "message": "SCF not converged"}\n')
    assert error.error_module == 'VeloxChem' and 'SCF not converged' in error.notes[0]
