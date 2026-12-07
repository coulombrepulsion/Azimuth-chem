"""Outputs of OpenMolcas read by Spectrum (modules/spectrum/readers/molcas.py, 0.364.0).

Oracle: cclib 1.8 on the same files (tests/data/molcas/README.md) — the numbers below are those it read too.
"""

import gzip
from pathlib import Path

import numpy as np
import pytest

from modules.spectrum.readers.outputs import program, read_any

DATA = Path(__file__).parents[1] / 'data' / 'molcas'


def text(name):
    path = DATA / name
    return gzip.decompress(path.read_bytes()).decode('utf-8') if name.endswith('.gz') else path.read_text(encoding='utf-8')


def test_an_energy_charges_and_the_dipole():
    t = text('dvb_sp.out')
    assert program(t) == 'OpenMolcas'
    out = read_any(t)
    assert out.program == 'OpenMolcas 18.09' and out.normal_exit and len(out.geometry.atoms) == 20
    assert out.energies == (pytest.approx(-382.3002322193, abs=1e-9),)
    q = out.properties.charges['mulliken']
    assert len(q) == 20 and sum(q) == pytest.approx(0, abs=1e-3) and q[:2] == (-0.0041, -0.0792)
    cation = read_any(text('dvb_sp_un.out')).properties.charges['mulliken']
    assert sum(cation) == pytest.approx(1, abs=1e-3)


def test_an_optimization():
    out = read_any(text('dvb_gopt.out.gz'))
    assert out.optimization_converged and len(out.steps) == 24
    assert out.steps[0].energy == pytest.approx(-382.3002322193) and out.energies[-1] == pytest.approx(-382.3082310051)
    first, last = out.steps[0].geometry.atoms[0].position, out.geometry.atoms[0].position
    assert np.linalg.norm(np.subtract(first, last)) > 0.01  # it moved


def test_frequencies_with_imaginary_modes():
    out = read_any(text('dvb_ir.out.gz'))
    assert len(out.modes) == 54 and out.modes[0].index == 6
    assert [m.frequency for m in out.modes[:3]] == [-60.14, -57.39, 128.18]
    assert out.modes[-1].frequency == 3518.22 and out.modes[-1].intensity == pytest.approx(0.2682)
    assert len(out.modes[3].vectors) == 20 and out.modes[3].vectors[0] == (-0.05921, 0.00889, 0.00001)


def test_correlated_energies():
    ccsd = read_any(text('water_ccsd.out'))
    assert ccsd.final_energy == ('CCSD', pytest.approx(-75.01515936)) and ccsd.energies[-1] == pytest.approx(-75.01515936)
    assert read_any(text('water_mbpt2.out')).final_energy == ('MP2', pytest.approx(-75.0008801966))
