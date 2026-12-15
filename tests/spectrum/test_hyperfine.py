"""The isotropic hyperfine coupling of a radical: the bases EPR-II and EPR-III, the block %eprnmr … { aiso } of ORCA
and its reader (azimuth/core_orca.py hyperfine_block, modules/spectrum/readers/orca_spectra.py read_hyperfine).

Oracles: the real runs of ORCA 6.0.1 on the hydrogen atom, UKS B3LYP (tests/data/orca601/hyperfine_h; the input kept
there) — «A(iso)= 1449.1836» MHz with EPR-III and 1188.6876 MHz with def2-SVP, read by eye; the experimental
1420.4058 MHz of the 21 cm line is 2 % from the first and 16 % from the second — what practicum 5 of the course shows.
"""

from pathlib import Path

import pytest

from azimuth import headless
from azimuth.core import Calculation, orca_input, read_xyz
from azimuth.core_bases import BASIS_TABLE, program_names
from modules.sextant import inputs
from modules.spectrum.readers.outputs import read_any

RUN = Path(__file__).resolve().parents[1] / 'data' / 'orca601' / 'hyperfine_h'
H = read_xyz('1\nH\nH 0.0 0.0 0.0')
WATER = read_xyz('3\nwater\nO 0 0 0.117\nH 0 0.757 -0.469\nH 0 -0.757 -0.469')


def radical(**changes):
    return Calculation(**{'method': 'B3LYP', 'basis': 'EPR-III', 'task': 'Энергия', 'multiplicity': 2, 'hyperfine': True,
                          'cores': 1, 'dispersion': '', **changes})


def test_the_input_is_the_one_orca_ran():
    text = orca_input(H, radical())
    assert text.splitlines()[1:] == (RUN / 'H_B3LYP_EPR-III.inp').read_text(encoding='utf-8').splitlines()[1:]
    assert text.endswith('*\n%eprnmr\n  Nuclei = all H { aiso }\nend\n')  # after the coordinates, as ORCA wants it
    cation = orca_input(WATER, radical(charge=1, basis='EPR-II'))
    assert 'Nuclei = all O { aiso }\n  Nuclei = all H { aiso }' in cation and ' EPR-II ' in cation.splitlines()[1]
    assert '%eprnmr' not in orca_input(H, radical(hyperfine=False))
    with pytest.raises(ValueError, match='открытой оболочки'):
        orca_input(WATER, radical(multiplicity=1))


def test_the_bases_of_barone():
    for name in ('EPR-II', 'EPR-III'):
        assert BASIS_TABLE[name][4] == ((1, 1), (5, 9))  # H and B–F
        assert program_names('orca', radical(basis=name))[1] == name == program_names('gaussian', radical(basis=name))[1]
        with pytest.raises(ValueError):
            program_names('psi4', radical(basis=name))
    with pytest.raises(ValueError):  # no EPR-III of sulfur
        radical().validate(read_xyz('2\nSH\nS 0 0 0\nH 0 0 1.34'))
    assert program_names('orca', radical(basis='def2-QZVPP'))[1] == 'def2-QZVPP'


def test_the_constant_orca_printed():
    for name, value in (('H_B3LYP_EPR-III.out', 1449.1836), ('H_B3LYP_def2-SVP.out', 1188.6876)):
        found = read_any((RUN / name).read_text(encoding='utf-8', errors='replace'), RUN / name)
        assert found.hyperfine == ((0, '1H', value),)
    summary = headless.result(RUN / 'H_B3LYP_EPR-III.out', 'orca')
    assert summary['hyperfine_mhz'] == [{'atom': 0, 'nucleus': '1H', 'a_iso': 1449.1836}]
    assert abs(1449.1836 / 1420.4058 - 1) < 0.021 and abs(1188.6876 / 1420.4058 - 1) > 0.16


def test_the_switch_of_sextant():
    assert 'hyperfine' in inputs.task_options('orca', 'Энергия') and 'hyperfine' not in inputs.task_options('gaussian', 'Энергия')
    assert inputs.read_settings('orca', orca_input(H, radical())).get('hyperfine') is True
    assert 'hyperfine' not in inputs.read_settings('orca', orca_input(H, radical(hyperfine=False)))
    assert inputs.read_settings('orca', orca_input(H, radical()))['basis'] == 'EPR-III'
