"""The outputs of the DFTB+ jobs of Sextant read by Spectrum (modules/spectrum/readers/dftb_out.py, 0.360.0).

Oracles: the outputs of DFTB+ 25.1 in tests/data/dftbplus (README there); the frequencies of the program «modes» of
DFTB+ on the same Hessians (within 1 cm⁻¹ — its masses are not the isotopic ones); the IR intensity from the Born
charges equals |Σ Z L/√m|² by its definition — checked here against central differences of the dipole along the mode
(the dipoles of the output itself are not enough: an independent harmonic analysis of a model molecule instead).
"""

from pathlib import Path

import numpy as np
import pytest

from modules.spectrum.readers.dftb_out import harmonic, read_dftb
from modules.spectrum.readers.outputs import program, read_any

DATA = Path(__file__).parents[1] / 'data' / 'dftbplus'
MODES_WATER = (1381.01, 3653.72, 3921.99)
MODES_ETHANOL = (203.25, 263.42, 429.80, 840.23, 934.76, 1095.26, 1116.75, 1195.55, 1264.13, 1297.66, 1401.12,
                 1452.85, 1456.74, 1476.19, 1496.82, 2738.29, 2804.12, 2934.40, 3073.49, 3074.02, 3678.30)


def read(name):
    return read_any((DATA / name).read_text(encoding='utf-8'))


def test_an_energy_with_charges_and_dipole():
    text = (DATA / 'water_energy.out').read_text(encoding='utf-8')
    assert program(text) == 'DFTB+'
    out = read_any(text)
    assert out.program.startswith('DFTB+') and out.normal_exit and not out.optimization_converged
    assert out.energies == (pytest.approx(-4.0711825835, abs=1e-9),)
    q = out.properties.charges['mulliken']
    assert q[0] < 0 < q[1] and sum(q) == pytest.approx(0, abs=1e-6) and out.properties.dipole_debye == pytest.approx(1.9956, abs=1e-3)


def test_an_optimization_and_frequencies_against_modes():
    out = read('water_optfreq.out')
    assert out.optimization_converged and len(out.steps) == 16 and out.steps[0].energy > out.energies[-1]
    assert [m.index for m in out.modes] == [6, 7, 8]
    assert [m.frequency for m in out.modes] == pytest.approx(MODES_WATER, abs=1.0)
    assert all(m.intensity > 10 for m in out.modes) and len(out.modes[0].vectors) == 3
    o, h = out.geometry.atoms[0], out.geometry.atoms[1]
    assert np.linalg.norm(np.subtract(o.position, h.position)) == pytest.approx(0.9571, abs=1e-3)
    ethanol = read('ethanol_mio_optfreq.out')
    assert [m.frequency for m in ethanol.modes] == pytest.approx(MODES_ETHANOL, abs=1.0)


def test_the_frequencies_alone_take_the_energy_at_the_geometry():
    out = read('water_freq.out')
    assert out.energies == (pytest.approx(-4.0709615121, abs=1e-9),) and len(out.modes) == 3 and not out.steps


def test_a_charge_fixed_atoms_and_an_error():
    acetate = read('acetate_opt.out')
    assert sum(acetate.properties.charges['mulliken']) == pytest.approx(-1, abs=1e-6) and acetate.optimization_converged
    fixed = read('water_fixed.out')
    start, end = fixed.initial_geometry.atoms, fixed.geometry.atoms
    assert start[0].position == pytest.approx(end[0].position) and start[1].position == pytest.approx(end[1].position)
    assert end[2].position != pytest.approx(start[2].position)
    error = read('water_no_sets.out')
    assert not error.normal_exit and error.error_module == 'DFTB+' and 'SK file' in error.notes[0]


def test_harmonic_against_finite_differences():
    """A model: three atoms on springs with a dipole linear in the coordinates — the intensity of each mode equals the
    square of the derivative of the dipole along it, found by central differences."""
    rng = np.random.default_rng(7)
    positions = np.array([[0.0, 0.0, 0.0], [0.97, 0.0, 0.0], [-0.25, 0.94, 0.0]])
    a = rng.normal(size=(9, 9))
    hessian = a @ a.T * 0.05
    born = rng.normal(size=(9, 3)) * 0.3
    nu, vectors, ir = harmonic(['O', 'H', 'H'], positions, hessian, born)
    from modules.spectrum.analysis.thermo import MASSES

    m = np.repeat([MASSES['O'], MASSES['H'], MASSES['H']], 3)
    for k in range(len(nu)):
        cart = vectors[k].ravel()
        q = cart * np.sqrt(m)
        q /= np.linalg.norm(q)  # the mass-weighted normal coordinate of unit length
        dx = q / np.sqrt(m)  # the Cartesian step of dQ = 1 amu^1/2·bohr
        h = 1e-3
        mu = lambda s: (born.T @ (s * dx))  # noqa: E731 — the dipole linear in the displacement
        derivative = (mu(h) - mu(-h)) / (2 * h)
        assert ir[k] == pytest.approx(974.864 * derivative @ derivative, rel=1e-6)


def test_the_mac_build_gives_the_same_numbers():
    """DFTB+ 26.1 of osx-arm64 (installed by Sextant on the owner's Mac) and 25.1 of Linux: one job, one result."""
    for mac, linux in (('mac_water_optfreq.out', 'water_optfreq.out'),
                       ('mac_ethanol_mio_optfreq.out', 'ethanol_mio_optfreq.out')):
        a, b = read(mac), read(linux)
        assert a.program == 'DFTB+ 26.1' and a.normal_exit and a.energies[-1] == pytest.approx(b.energies[-1], abs=1e-9)
        assert [m.frequency for m in a.modes] == pytest.approx([m.frequency for m in b.modes], abs=0.01)
