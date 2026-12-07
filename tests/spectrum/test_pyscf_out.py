"""The outputs of the PySCF jobs of Sextant read by Spectrum (modules/spectrum/readers/pyscf_out.py, 0.359.0).

Oracles: the outputs of PySCF 2.15.1 in tests/data/pyscf (README there); the frequencies and IR intensities of water
against ORCA 6.0.1 at the same level (B3LYP/def2-SVP, tests/data/orca601/h2o_optfreq.out: 1637.62/55.30,
3786.94/4.67, 3881.92/26.51) — within 6 cm⁻¹ and 1 km/mol (the grids and the B3LYP of the two programs differ);
NEVPT2 = CASSCF + its correction; a CASSCF(2,2) of ethylene has natural occupations about 1.91 and 0.09.
"""

from pathlib import Path

import pytest

from modules.spectrum.readers.outputs import program, read_any

DATA = Path(__file__).parents[1] / 'data' / 'pyscf'


def read(name):
    return read_any((DATA / name).read_text(encoding='utf-8'))


def test_an_energy_with_its_charges_and_dipole():
    text = (DATA / 'water_energy.out').read_text(encoding='utf-8')
    assert program(text) == 'PySCF'
    out = read_any(text)
    assert out.program == 'PySCF 2.15.1' and out.normal_exit and not out.optimization_converged
    assert out.energies == (pytest.approx(-76.358699, abs=1e-6),) and out.final_energy is None
    charges = out.properties.charges['mulliken']
    assert charges[0] < 0 < charges[1] and charges[1] == pytest.approx(charges[2]) and sum(charges) == pytest.approx(0, abs=1e-9)
    assert out.properties.dipole_debye == pytest.approx(1.98, abs=0.01)


def test_an_optimization_and_its_frequencies_against_orca():
    out = read('water_optfreq.out')
    assert out.optimization_converged and len(out.steps) == 4 and out.steps[0].energy > out.energies[-1]
    assert [i for i, _ in out.frequencies] == [6, 7, 8]  # numbered as ORCA numbers them
    orca = ((1637.62, 55.30), (3786.94, 4.67), (3881.92, 26.51))
    for mode, (nu, ir) in zip(out.modes, orca):
        assert mode.frequency == pytest.approx(nu, abs=6) and mode.intensity == pytest.approx(ir, abs=1.0)
        assert len(mode.vectors) == 3
    assert out.vibration_geometry is not None and abs(out.geometry.atoms[0].z - 0.1268) < 1e-3


def test_excited_states_singlets_and_triplets():
    singlets = read('water_td.out').absorption
    assert len(singlets) == 5 and singlets[0].energy_ev == pytest.approx(7.6306, abs=1e-3)
    assert singlets[0].fosc == pytest.approx(0.0180, abs=1e-3) and singlets[0].wavelength == pytest.approx(162.5, abs=0.5)
    both = read('water_triplets.out').absorption
    assert [e.multiplicity for e in both] == [1, 1, 1, 3, 3, 3] and all(e.fosc == 0 for e in both[3:])


def test_correlated_methods():
    mp2 = read('water_mp2opt.out')
    assert mp2.final_energy == ('MP2', pytest.approx(-76.230989, abs=1e-6)) and mp2.optimization_converged
    assert read('water_ccsdt.out').final_energy[0] == 'CCSD(T)'
    nevpt2 = read('ethylene_nevpt2.out')
    occupations, casscf, correction = nevpt2.cas
    assert occupations == (pytest.approx(1.913, abs=1e-3), pytest.approx(0.087, abs=1e-3))
    assert casscf + correction == pytest.approx(nevpt2.final_energy[1])


def test_a_radical_a_solvent_and_constraints():
    radical = read('oh_uks_optfreq.out')
    assert radical.frequencies and radical.frequencies[0][0] == 5  # a diatomic: 3N − 5 = 1 vibration
    solvated = read('water_pcm.out')
    assert solvated.energies[-1] < read('water_optfreq.out').energies[-1]  # stabilized by the solvent
    fixed = read('water_fixed.out')
    atoms = fixed.geometry.atoms
    distance = sum((getattr(atoms[0], c) - getattr(atoms[1], c)) ** 2 for c in 'xyz') ** 0.5
    assert distance == pytest.approx(0.9573, abs=1e-3)  # the frozen O1–H2 kept


def test_an_error_and_not_a_pyscf_output():
    error = ('@@AZIMUTH {"kind": "start", "program": "PySCF", "version": "2.15.1", "method": "B3LYP"}\n'
             '@@AZIMUTH {"kind": "geometry", "atoms": [["He", 0, 0, 0]]}\n'
             '@@AZIMUTH {"kind": "error", "type": "RuntimeError", "message": "SCF not converged"}\n')
    out = read_any(error)
    assert out.error_module == 'PySCF' and not out.normal_exit and 'SCF not converged' in out.notes[0]
    assert program('    print(\'@@AZIMUTH \' + json.dumps(x))') != 'PySCF'
