"""Outputs of Dalton read by Spectrum (modules/spectrum/readers/dalton.py, 0.364.0).

Oracle: cclib 1.8 on the same files (tests/data/dalton/README.md) — the numbers below are those it read too.
"""

from pathlib import Path

import pytest

from modules.spectrum.readers.outputs import program, read_any

DATA = Path(__file__).parents[1] / 'data' / 'dalton'


def read(name):
    return read_any((DATA / name).read_text(encoding='utf-8'))


def test_energies_and_an_optimization():
    text = (DATA / 'dvb_sp_hf.out').read_text(encoding='utf-8')
    assert program(text) == 'Dalton'
    out = read_any(text)
    assert out.program == 'Dalton 2014.0' and out.normal_exit and len(out.geometry.atoms) == 20
    assert out.energies == (pytest.approx(-379.768962931196),)
    opt = read('dvb_gopt_ks.out')
    assert opt.optimization_converged and len(opt.steps) == 4 and opt.energies[-1] == pytest.approx(-382.050740793859)


def test_frequencies_sorted_with_ir():
    out = read('dvb_ir.out')
    assert len(out.modes) == 54 and out.modes[0].index == 6
    assert [m.frequency for m in out.modes] == sorted(m.frequency for m in out.modes)
    top = out.modes[-1]
    assert top.frequency == 3546.72 and top.intensity == 0.0 and out.modes[-10].intensity == pytest.approx(98.616)


def test_excited_states_of_all_symmetries():
    states = read('dvb_td.out').absorption
    assert len(states) == 20 and [s.energy_ev for s in states] == sorted(s.energy_ev for s in states)
    assert states[0].energy_ev == pytest.approx(5.3359879) and states[0].fosc == pytest.approx(0.16101834, abs=1e-7)
    assert states[1].fosc == pytest.approx(0.6829007426, abs=1e-9) and states[2].fosc == 0  # Ag: dipole-forbidden


def test_correlated_energies():
    assert read('water_mp2.out').final_energy == ('MP2', pytest.approx(-73.4463732665))
    assert read('water_ccsdt.out').final_energy == ('CCSD(T)', pytest.approx(-73.4491137256))
