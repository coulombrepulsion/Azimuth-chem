"""Outputs of CFOUR read by Spectrum (modules/spectrum/readers/cfour.py, 0.364.0).

Oracle: the values printed in the files themselves (tests/data/cfour/README.md).
"""

import gzip
from pathlib import Path

import pytest

from modules.spectrum.readers.outputs import program, read_any

DATA = Path(__file__).parents[1] / 'data' / 'cfour'


def read(name):
    path = DATA / name
    text = gzip.decompress(path.read_bytes()).decode('utf-8') if name.endswith('.gz') else path.read_text(encoding='utf-8')
    return read_any(text)


def test_coupled_cluster_energies():
    text = (DATA / 'water_ccsdpt.out').read_text(encoding='utf-8')
    assert program(text) == 'CFOUR'
    out = read_any(text)
    assert out.program == 'CFOUR 2.1' and out.normal_exit and len(out.geometry.atoms) == 3
    assert out.final_energy == ('CCSD(T)', pytest.approx(-75.017834877377)) and out.energies[-1] == pytest.approx(-75.017834877377)
    assert read('water_ccsd.out').final_energy[0] == 'CCSD'
    scf = read('dvb_sp.out')
    assert scf.final_energy is None and scf.energies[-1] == pytest.approx(-379.769106957917) and len(scf.geometry.atoms) == 20


def test_optimizations():
    cc = read('water_gopt.out.gz')
    assert cc.optimization_converged and len(cc.steps) == 5 and cc.final_energy == ('CCSD', pytest.approx(-76.240286551245))
    assert cc.steps[0].energy > cc.steps[-1].energy
    mp2 = read('water_mp2.out.gz')
    assert mp2.final_energy == ('MP2', pytest.approx(-76.230989373148)) and mp2.optimization_converged


def test_frequencies_without_rotations():
    out = read('dvb_ir.out.gz')
    assert len(out.modes) == 54 and out.modes[0].index == 6
    assert out.modes[0].frequency == 39.6075 and out.modes[0].intensity == 0.0016 and out.modes[7].frequency == 477.2137
