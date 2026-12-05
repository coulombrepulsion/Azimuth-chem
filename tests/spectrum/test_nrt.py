"""Resonance structures of the NBO computed here (modules/spectrum/analysis/natural_resonance.py).

Oracle: the example «NRT» of the NBO 7 manual (nbo7.chem.wisc.edu/ex_nrt.htm, its output nrt.pdf) — formamide
RHF/3-21G at its geometry (tests/data/nbo/formamide_rhf_321g.*, the same as the example «NLMO»): the amide structure
69.36 %, the zwitterion N⁺=C–O⁻ 24.39 %, C≡O with two lone pairs on N 2.37 %, the natural bond orders C–N 1.2422,
C–O 1.7904, C–H 0.9674, N–H 0.9959 and 0.9928. What is computed here is an approximation (§3 of the module): the two
leading structures in their order and the zwitterion to 1.5 %, the bond orders to 0.08; the exact numbers of now are
pinned so a change is seen.
"""

from pathlib import Path

import pytest

from modules.spectrum.analysis import natural_bonds, natural_resonance as nr
from modules.spectrum.readers.orbital_files import read_orbitals

DATA = Path(__file__).resolve().parents[1] / 'data' / 'nbo'


def test_formamide_as_the_example_of_nbo_7():
    o = read_orbitals((DATA / 'formamide_rhf_321g.molden.input').read_text(encoding='utf-8'))
    analysis = natural_bonds.analyse(o)
    found = nr.analyse(analysis.parts[0], analysis.symbols, [a.position for a in o.molecule.atoms])
    first, second = found.structures[:2]
    assert first.changes == '' and nr.label_of(first, analysis.symbols) == 'C4=O5, N3: 1 НП, O5: 2 НП'
    assert nr.label_of(second, analysis.symbols) == 'N3=C4, O5: 3 НП'  # the zwitterion N⁺=C–O⁻
    assert second.changes == 'N3–C4 +1, C4–O5 −1, НП N3 −1, НП O5 +1'
    assert second.weight == pytest.approx(0.2439, abs=0.015)
    assert 0.5 < first.weight < 0.75 and sum(s.weight for s in found.structures) == pytest.approx(1.0)
    orders = {(analysis.symbols[a] + str(a + 1), analysis.symbols[b] + str(b + 1)): v
              for (a, b), v in found.bond_orders.items()}
    for pair, nbo7 in ((('N3', 'C4'), 1.2422), (('C4', 'O5'), 1.7904), (('C4', 'H6'), 0.9674), (('H1', 'N3'), 0.9959)):
        assert orders[pair] == pytest.approx(nbo7, abs=0.08), pair
    # pinned: what this approximation gives now
    assert [round(s.weight * 100, 1) for s in found.structures] == [57.7, 23.8, 10.5, 8.0]
    assert orders[('N3', 'C4')] == pytest.approx(1.2628, abs=1e-3) and 0 < found.fit < 1
    assert found.valencies[3] == pytest.approx(4.0)  # carbon: four bonds in every structure


def test_the_kekule_structures_of_a_ring():
    # divinylbenzene (tests/data/nbo/dvb_sp.out, B3LYP/STO-3G of NBO 7.0.10): the other Kekulé structure of the ring is
    # found (its π bonds one place along it) and weighs as much as the reference; the vinyl C=C stay double
    o = read_orbitals((DATA / 'dvb_sp.out').read_text(encoding='utf-8'))
    analysis = natural_bonds.analyse(o)
    found = nr.analyse(analysis.parts[0], analysis.symbols, [a.position for a in o.molecule.atoms])
    assert [round(s.weight, 3) for s in found.structures] == [0.5, 0.5]
    assert found.bond_orders[(0, 2)] == pytest.approx(1.5) and found.bond_orders[(10, 14)] == pytest.approx(2.0)
    assert nr._rings({0: {1, 3}, 1: {0, 2}, 2: {1, 3}, 3: {2, 0}}, 4) == [(0, 1, 2, 3)]


def test_nbos_of_the_nbo_program_have_no_resonance():
    from modules.spectrum.analysis import nbo

    with pytest.raises(ValueError, match='нет матрицы плотности'):
        nr.analyse(nbo.Part('', {}, ()), (), [])
