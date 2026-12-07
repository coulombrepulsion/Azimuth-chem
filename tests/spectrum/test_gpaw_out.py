"""The outputs of the GPAW jobs of Sextant read by Spectrum (modules/spectrum/readers/gpaw_out.py, 0.366.0).

Oracles: the records of the script (GPAW 26.11.0, gpaw-data 1.0.1, linux-aarch64; tests/data/gpaw/README.md): water PBE
— bend < symmetric < antisymmetric stretch, the bend the strongest in the IR; the total energy (the reference energy of
the atoms added back) about −76.4 Eh in every representation; a frozen bond keeps its length; the open shell of OH.
"""

from pathlib import Path

import numpy as np
import pytest

from modules.spectrum.readers.outputs import program, read_any

DATA = Path(__file__).parents[1] / 'data' / 'gpaw'


def read(name):
    return read_any((DATA / name).read_text(encoding='utf-8'))


def test_the_optimization_and_the_frequencies_of_water():
    text = (DATA / 'water_optfreq.out').read_text(encoding='utf-8')
    assert program(text) == 'GPAW'
    out = read_any(text)
    assert out.program == 'GPAW 26.11.0' and out.optimization_converged and len(out.steps) == 3
    assert [m.index for m in out.modes] == [6, 7, 8]
    assert [m.frequency for m in out.modes] == pytest.approx([1558.2, 3568.6, 3688.3], abs=0.1)
    assert [m.intensity for m in out.modes] == pytest.approx([57.65, 1.92, 28.01], abs=0.01)
    assert out.properties.charges['hirshfeld'][0] == pytest.approx(-0.2859, abs=1e-4)
    assert out.properties.dipole_debye == pytest.approx(0.6994 * 2.541746, abs=1e-3)


def test_the_representations_give_total_energies():
    energies = [read(name).energies[-1] for name in ('water_fd.out', 'water_pw_pbe0.out', 'water_optfreq.out')]
    assert all(-76.5 < e < -76.3 for e in energies)


def test_a_frozen_bond_an_open_shell_and_an_error():
    fixed = read('water_fixed.out')
    a, b = fixed.initial_geometry.atoms, fixed.geometry.atoms
    assert np.linalg.norm(np.subtract(a[0].position, a[1].position)) == pytest.approx(
        np.linalg.norm(np.subtract(b[0].position, b[1].position)), abs=1e-6)
    oh = read('oh_lcao.out')
    assert oh.optimization_converged and oh.energies[-1] == pytest.approx(-75.707323764999, abs=1e-7)
    error = read_any('@@AZIMUTH {"kind": "start", "program": "GPAW", "version": "26.11.0", "method": "PBE"}\n'
                     '@@AZIMUTH {"kind": "geometry", "atoms": [["He", 0, 0, 0]]}\n'
                     '@@AZIMUTH {"kind": "error", "type": "KohnShamConvergenceError", "message": "Did not converge!"}\n')
    assert error.error_module == 'GPAW' and 'Did not converge' in error.notes[0]
