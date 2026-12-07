"""The outputs of the SCINE Sparrow jobs of Sextant read by Spectrum (modules/spectrum/readers/sparrow_out.py, 0.362.0).

Oracles (tests/data/sparrow/README.md): the frequencies «sparrow -H» prints at the optimized PM6 geometry of water; DFTB+
25.1 with mio at the same geometry of water (frequencies and IR intensities of DFTB2) and with 3ob (the energy of
DFTB3) — two programs, one answer.
"""

from pathlib import Path

import pytest

from modules.spectrum.readers.outputs import program, read_any

DATA = Path(__file__).parents[1] / 'data' / 'sparrow'


def read(name):
    return read_any((DATA / name).read_text(encoding='utf-8'))


def test_an_energy_its_charges_and_dipole():
    text = (DATA / 'water_pm6_energy.out').read_text(encoding='utf-8')
    assert program(text) == 'Sparrow'
    out = read_any(text)
    assert out.program == 'Sparrow 3.1.0' and out.normal_exit and out.energies == (pytest.approx(-11.7255877736, abs=1e-9),)
    q = out.properties.charges['mulliken']
    assert q[0] < 0 < q[1] and sum(q) == pytest.approx(0, abs=1e-9)
    assert read('water_dftb3_energy.out').energies[-1] == pytest.approx(-4.0709615121, abs=1e-8)  # = DFTB+ with 3ob


def test_frequencies_against_the_program_and_against_dftb_plus():
    pm6 = read('water_pm6_optfreq.out')
    assert pm6.optimization_converged and len(pm6.steps) == 7
    assert [m.frequency for m in pm6.modes] == pytest.approx([1336.52, 2528.64, 2615.07], abs=0.5)
    dftb2 = read('water_dftb2_freq.out')
    assert [m.index for m in dftb2.modes] == [6, 7, 8]
    assert [m.frequency for m in dftb2.modes] == pytest.approx([1534.98, 3855.25, 4112.91], abs=0.5)
    assert [m.intensity for m in dftb2.modes] == pytest.approx([75.7, 35.2, 20.8], abs=0.2)


def test_excited_states_of_cis_and_td_dftb():
    cis = read('formaldehyde_pm6_uvvis.out').absorption
    assert len(cis) == 12 and [e.multiplicity for e in cis].count(3) == 6 and all(e.fosc == 0 for e in cis if e.multiplicity == 3)
    assert cis[0].energy_ev == pytest.approx(2.56845, abs=1e-4)  # n → π*, forbidden
    td = read('ethylene_dftb2_uvvis.out').absorption
    bright = max(td, key=lambda e: e.fosc)
    assert len(td) == 4 and bright.energy_ev == pytest.approx(7.6985, abs=1e-3) and bright.fosc > 0.2  # π → π*


def test_fixed_atoms_an_open_shell_and_dftb0():
    fixed = read('water_am1_fixed.out')
    start, end = fixed.initial_geometry.atoms, fixed.geometry.atoms
    assert fixed.optimization_converged and len(fixed.steps) == 10
    assert start[0].position == pytest.approx(end[0].position, abs=1e-6) and start[1].position == pytest.approx(end[1].position, abs=1e-6)
    radical = read('oh_pm6_uhf_opt.out')
    assert radical.optimization_converged and radical.energies[-1] < radical.energies[0]
    assert read('water_dftb0_opt.out').optimization_converged


def test_an_error_record():
    text = ('@@AZIMUTH {"kind": "start", "program": "Sparrow", "version": "3.1.0", "method": "PM6"}\n'
            '@@AZIMUTH {"kind": "geometry", "atoms": [["He", 0, 0, 0]]}\n'
            '@@AZIMUTH {"kind": "error", "type": "RuntimeError", "message": "SCF not converged"}\n')
    out = read_any(text)
    assert out.error_module == 'Sparrow' and not out.normal_exit and 'SCF not converged' in out.notes[0]


def test_the_mac_build_gives_the_same_numbers():
    for mac, linux in (('mac_water_pm6_optfreq.out', 'water_pm6_optfreq.out'),
                       ('mac_formaldehyde_pm6_uvvis.out', 'formaldehyde_pm6_uvvis.out')):
        a, b = read(mac), read(linux)
        assert a.normal_exit and a.energies[-1] == pytest.approx(b.energies[-1], abs=1e-9)
        assert [m.frequency for m in a.modes] == pytest.approx([m.frequency for m in b.modes], abs=0.01)
        assert [e.energy_ev for e in a.absorption] == pytest.approx([e.energy_ev for e in b.absorption], abs=1e-4)
