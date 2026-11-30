"""CASSCF, NEVPT2 and broken symmetry in ORCA (0.251.0, practicum 7 of the course): the input of Sextant, the input read
back, what Spectrum reads from the outputs of ORCA 6.0.1 (tests/data/orca_casscf: ethylene CAS(2,2)/def2-SVP planar and
twisted by 90°, NEVPT2 written both ways, B3LYP BrokenSym 1,1 of the twisted one)."""

from pathlib import Path

import pytest

from azimuth.core import Atom, Calculation, Molecule, SCAN_TASK, methods_for, orca_input
from modules.sextant import inputs
from modules.spectrum.readers.orca import read_broken_symmetry, read_cas, read_output

DATA = Path(__file__).parents[1] / 'data' / 'orca_casscf'
ETHYLENE = Molecule('ethylene', (Atom('C', 0, 0, 0.667), Atom('C', 0, 0, -0.667), Atom('H', 0, 0.922, 1.237),
                                 Atom('H', 0, -0.922, 1.237), Atom('H', 0, 0.922, -1.237), Atom('H', 0, -0.922, -1.237)))


def out(name):
    return (DATA / f'{name}.out').read_text(encoding='utf-8')


def test_casscf_is_a_block_and_nevpt2_a_keyword():
    assert {'CASSCF', 'NEVPT2'} <= set(methods_for('orca')) and 'CASSCF' not in methods_for('gaussian')
    text = orca_input(ETHYLENE, Calculation(method='CASSCF', basis='def2-SVP', task='Энергия', dispersion='',
                                            cas_electrons=2, cas_orbitals=2))
    assert text.splitlines()[1] == '! def2-SVP TightSCF'  # the form that ran (ORCA refuses «! CASSCF(2,2)»)
    assert '%casscf\n  nel 2\n  norb 2\n  mult 1\nend\n' in text
    nevpt2 = orca_input(ETHYLENE, Calculation(method='NEVPT2', basis='def2-SVP', task='Энергия', dispersion=''))
    assert nevpt2.splitlines()[1] == '! NEVPT2 def2-SVP TightSCF' and '%casscf\n' in nevpt2
    for text, method in ((text, 'CASSCF'), (nevpt2, 'NEVPT2')):
        found = inputs.read_settings('orca', text)
        assert found['method'] == method and (found['cas_electrons'], found['cas_orbitals']) == (2, 2)


@pytest.mark.parametrize('settings, words', [
    (dict(method='NEVPT2', task='Оптимизация'), 'только энергию'),
    (dict(method='CASSCF', task='Оптимизация + частоты'), 'CASSCF здесь'),
    (dict(method='CASSCF', cas_electrons=5, cas_orbitals=2), 'Активное пространство'),
    (dict(method='CASSCF', cas_electrons=3), 'мультиплетность'),
    (dict(method='CASSCF', cas_electrons=20, cas_orbitals=10), 'больше, чем во всей молекуле'),
])
def test_a_wrong_active_space_is_explained(settings, words):
    calc = Calculation(**{'basis': 'def2-SVP', 'task': 'Энергия', 'dispersion': '', **settings})
    with pytest.raises(ValueError, match=words):
        orca_input(ETHYLENE, calc)


def test_casscf_scans_and_optimizes():
    for task in ('Оптимизация', SCAN_TASK):
        Calculation(method='CASSCF', basis='def2-SVP', task=task, dispersion='').validate_settings()


def test_broken_symmetry_starts_from_the_high_spin_state():
    text = orca_input(ETHYLENE, Calculation(method='B3LYP', basis='def2-SVP', task='Энергия', multiplicity=3,
                                            broken_sym='1,1'))
    assert '%scf\n  BrokenSym 1,1\nend\n' in text and '* xyz 0 3' in text
    assert inputs.read_settings('orca', text)['broken_sym'] == '1,1'
    with pytest.raises(ValueError, match='высокоспиновая: 3'):
        orca_input(ETHYLENE, Calculation(task='Энергия', broken_sym='1,1'))  # a singlet given
    for bad in ('1', 'a,b', '1,1,1'):
        with pytest.raises(ValueError, match='M,N'):
            Calculation(task='Энергия', multiplicity=3, broken_sym=bad).validate_settings()
    with pytest.raises(ValueError, match='HF или DFT'):
        Calculation(method='CASSCF', task='Энергия', dispersion='', multiplicity=3, broken_sym='1,1').validate_settings()


def test_the_occupations_say_how_far_from_one_determinant():
    # planar ethylene: π² mostly (1.912 / 0.088); twisted by 90°: a perfect diradical (1.000 / 1.000)
    planar, twisted = read_cas(out('ethylene_casscf22_planar')), read_cas(out('ethylene_casscf22_twisted'))
    assert planar[0] == pytest.approx((1.91171, 0.08829)) and planar[2] is None
    assert twisted[0] == pytest.approx((1.0, 1.0)) and twisted[1] == pytest.approx(-77.886453279)
    # the twist costs about 75 kcal/mol at CAS(2,2) — the barrier of practicum 7 is of that order
    barrier = (twisted[1] - planar[1]) * 627.5095
    assert 70 < barrier < 80
    output = read_output(out('ethylene_casscf22_twisted'))
    assert output.cas == twisted and output.energies[-1] == pytest.approx(twisted[1])


def test_nevpt2_lowers_the_casscf_reference():
    for name in ('ethylene_nevpt2_kw_twisted', 'ethylene_nevpt2_pt_twisted'):
        occupations, reference, correction = read_cas(out(name))
        output = read_output(out(name))
        assert correction == pytest.approx(-0.247811324, abs=1e-8)
        assert output.energies[-1] == pytest.approx(reference + correction, abs=1e-8) == pytest.approx(-78.134264602)


def test_the_broken_symmetry_coupling_is_read():
    found = read_broken_symmetry(out('ethylene_bs11_b3lyp_twisted'))
    assert found['j3'] == pytest.approx(-337.19) and found['j1'] == pytest.approx(-334.59)
    assert found['s2_hs'] == pytest.approx(2.0032) and found['s2_bs'] == pytest.approx(1.011)
    assert found['e_hs'] - found['e_bs'] == pytest.approx(334.589 / 219474.63, rel=1e-3)
    output = read_output(out('ethylene_bs11_b3lyp_twisted'))
    # ⟨S²⟩ = 1.01 of the broken-symmetry singlet is contaminated on purpose — no warning
    assert output.broken_symmetry == found and not output.spin_contaminated
    assert read_broken_symmetry(out('ethylene_casscf22_planar')) is None


def test_the_status_line_of_spectrum():
    from modules.spectrum.workspace import SpectrumWorkspace

    line = SpectrumWorkspace.property_text(read_output(out('ethylene_nevpt2_kw_twisted')))
    assert '\nЗаселённости активных орбиталей: 1.000, 1.000' in line
    assert '\nE(CASSCF) = -77.8864533 хартри, поправка NEVPT2 -0.2478113 хартри' in line
    line = SpectrumWorkspace.property_text(read_output(out('ethylene_bs11_b3lyp_twisted')))
    assert 'J (Ямагучи) = -337.2 см⁻¹' in line and 'E(HS) − E(BS) = 4.00 кДж/моль' in line
