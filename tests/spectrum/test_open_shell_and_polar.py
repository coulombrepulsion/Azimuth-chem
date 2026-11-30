"""⟨S²⟩ and the SCF iterations of an ORCA output (0.250.0, practicum 9 of the course): read, said in the status line of
Spectrum, a contaminated solution named in the assessment; the start of the SCF chosen in Sextant (ORCA keywords). The
polarizability of practicum 5: asked for with an energy, read, said in the status line."""

from dataclasses import replace
from pathlib import Path

import pytest

from azimuth.core import SCF_GUESSES, Calculation, orca_input
from modules.sextant import inputs
from modules.spectrum.readers.orca import read_output, read_spin_squared
from tests.sextant.test_inputs import WATER

DATA = Path(__file__).parents[1] / 'data' / 'orca_open_shell'


def triplet():
    return (DATA / 'ch2_triplet_b3lyp.out').read_text(encoding='utf-8')


def test_the_triplet_carbene_has_its_spin_squared_and_its_iterations():
    # ORCA 6.0.1, B3LYP/def2-SVP, CH2 triplet: «Expectation value of <S**2> : 2.005309», S(S+1) = 2, 10 cycles
    output = read_output(triplet())
    assert output.spin_squared == pytest.approx((2.005309, 2.0))
    assert output.scf_cycles == 10
    assert not output.spin_contaminated and 'spin_contaminated' not in output.facts
    assert '⟨S²⟩' not in output.assessment


def test_a_closed_shell_has_no_spin_squared():
    text = triplet()
    start = text.index('UHF SPIN CONTAMINATION')
    assert read_spin_squared(text[:start]) is None


def test_a_contaminated_solution_is_named():
    text = triplet().replace('Expectation value of <S**2>     :     2.005309',
                             'Expectation value of <S**2>     :     2.415000')
    output = read_output(text)
    assert output.spin_contaminated and 'spin_contaminated' in output.facts
    assert '⟨S²⟩ = 2.415' in output.assessment and 'загрязнение' in output.assessment
    # 10 % of S(S+1): 2.19 is still a clean triplet, 2.21 is not
    assert not replace(output, spin_squared=(2.19, 2.0)).spin_contaminated
    assert replace(output, spin_squared=(2.21, 2.0)).spin_contaminated
    # a doublet: 0.75 → 0.83 is contaminated
    assert replace(output, spin_squared=(0.83, 0.75)).spin_contaminated


def test_the_status_line_of_spectrum_says_them():
    from modules.spectrum.workspace import SpectrumWorkspace

    text = SpectrumWorkspace.property_text(read_output(triplet()))
    assert text.startswith('\nИтераций SCF: 10\nμ = ') and text.endswith('\n⟨S²⟩ = 2.005 (S = 1: S(S+1) = 2.000)')


@pytest.mark.parametrize('key', [k for k in SCF_GUESSES if k])
def test_the_start_of_the_scf_is_an_orca_keyword(key):
    text = orca_input(WATER, Calculation(task='Энергия', scf_guess=key))
    assert text.splitlines()[1].split()[-1] == key
    assert inputs.read_settings('orca', text)['scf_guess'] == key


def test_the_orbitals_of_an_earlier_calculation_win():
    text = orca_input(WATER, Calculation(task='Энергия', scf_guess='HCore', guess='/x/earlier.gbw'))
    assert 'MORead' in text and 'HCore' not in text
    assert 'PModel' not in orca_input(WATER, Calculation(task='Энергия'))  # the default writes nothing


def test_an_unknown_start_is_refused():
    with pytest.raises(ValueError):
        Calculation(task='Энергия', scf_guess='Random').validate_settings()


POLAR = Path(__file__).parents[1] / 'data' / 'orca_polar'


def test_the_polarizability_of_water_is_read():
    # ORCA 6.0.1, B3LYP/def2-SVP: the raw tensor diagonal 3.1199, 7.1817, 5.3224; «Isotropic polarizability : 5.20800»
    output = read_output((POLAR / 'water_polar_b3lyp.out').read_text(encoding='utf-8'))
    tensor, principal, mean = output.polarizability
    assert mean == pytest.approx(5.208) and principal == pytest.approx((3.119899784, 5.322425260, 7.181675113))
    assert tensor[1][1] == pytest.approx(7.181675113) and sum(tensor[i][i] for i in range(3)) / 3 == pytest.approx(mean, abs=1e-4)
    # diffuse functions (def2-SVPD) and HF: larger, nearer the 9.8 bohr³ of experiment
    hf = read_output((POLAR / 'water_polar_hf_dip.out').read_text(encoding='utf-8')).polarizability[2]
    assert 7.0 < hf < 9.8 and hf > mean
    assert read_output(triplet()).polarizability is None


def test_the_status_line_gives_the_polarizability_in_both_units():
    from modules.spectrum.workspace import BOHR3_ANGSTROM3, SpectrumWorkspace

    output = read_output((POLAR / 'water_polar_b3lyp.out').read_text(encoding='utf-8'))
    text = SpectrumWorkspace.property_text(output)
    assert '\nα = 5.208 бор³ = 0.772 Å³ (3.12, 5.32, 7.18)' in text and '\nμ = ' in text
    assert BOHR3_ANGSTROM3 == pytest.approx(0.148185, abs=1e-6)


def test_the_polarizability_is_asked_for_with_an_energy():
    text = orca_input(WATER, Calculation(task='Энергия', polar=True))
    assert '%elprop\n  Polar 1\nend\n' in text
    assert inputs.read_settings('orca', text).get('polar') is True
    assert 'polar' in inputs.task_options('orca', 'Энергия') and 'polar' not in inputs.task_options('gaussian', 'Энергия')
    assert '%elprop' not in orca_input(WATER, Calculation(task='Оптимизация', polar=True))  # an energy only
    assert 'polar' not in inputs.read_settings('orca', orca_input(WATER, Calculation(task='Энергия')))
