"""The outputs of the SIESTA jobs of Sextant read by Spectrum (modules/spectrum/readers/siesta_out.py, 0.367.0).

Oracles: the records of the script (SIESTA 5.4.2, PseudoDojo PBE psml, linux-aarch64; tests/data/siesta/README.md);
the force constants of SIESTA itself (MD.TypeOfRun FC, ±0.02 Å) at its CG geometry of water gave 1572.5, 3638.5 and
3813.0 cm⁻¹ with the harmonic analysis of Spectrum (readers/dftb_out.harmonic) — the stretches agree with the central
differences of the script within 3 cm⁻¹, the bend within 13 cm⁻¹ (the two geometries differ: CG to 0.02 eV/Å, Broyden to
0.04); the spin of OH fixed to 1; a fixed atom stays.
"""

from pathlib import Path

import pytest

from modules.spectrum.readers.outputs import program, read_any

DATA = Path(__file__).parents[1] / 'data' / 'siesta'


def read(name):
    return read_any((DATA / name).read_text(encoding='utf-8'))


def test_the_optimization_and_the_frequencies_of_water():
    text = (DATA / 'water_optfreq.out').read_text(encoding='utf-8')
    assert program(text) == 'SIESTA'
    out = read_any(text)
    assert out.program == 'SIESTA 5.4.2' and out.optimization_converged and len(out.steps) == 3
    assert [m.index for m in out.modes] == [6, 7, 8]
    assert [m.frequency for m in out.modes] == pytest.approx([1572.5, 3638.5, 3813.0], abs=15)  # SIESTA's own FC
    assert [m.frequency for m in out.modes][1:] == pytest.approx([3638.5, 3813.0], abs=3)
    assert [m.intensity for m in out.modes] == pytest.approx([54.13, 2.57, 72.84], abs=0.01)
    assert out.properties.charges['hirshfeld'] == pytest.approx((-0.241761, 0.120879, 0.120879))
    assert out.properties.dipole_debye == pytest.approx(0.564894 * 2.541746, abs=1e-3)


def test_a_fixed_atom_an_open_shell_and_an_error():
    fixed = read('water_fixed.out')
    assert fixed.optimization_converged
    assert fixed.geometry.atoms[1].position == pytest.approx(fixed.initial_geometry.atoms[1].position, abs=1e-6)
    oh = read('oh_szp.out')
    assert oh.optimization_converged and oh.energies[-1] == pytest.approx(-16.946366893306983, abs=1e-7)
    assert 'Spin.Total 1' in (DATA / 'oh_szp.out').read_text(encoding='utf-8')
    assert read('water_energy.out').energies == (pytest.approx(-17.629285721183305, abs=1e-7),)
    error = read_any('@@AZIMUTH {"kind": "start", "program": "SIESTA", "version": "5.4.2", "method": "PBE"}\n'
                     '@@AZIMUTH {"kind": "geometry", "atoms": [["He", 0, 0, 0]]}\n'
                     '@@AZIMUTH {"kind": "error", "type": "FileNotFoundError", "message": "no pseudopotential He.psml"}\n')
    assert error.error_module == 'SIESTA' and 'He.psml' in error.notes[0]
