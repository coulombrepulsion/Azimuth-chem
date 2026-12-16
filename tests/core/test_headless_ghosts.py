"""Ghost atoms and the counterpoise queue without the window (azimuth/headless_ghosts.py, headless.py).

Oracles: the input of the window for the same pair — binding.input_text with the ghosts of interaction.plan (the lines
«Sym : x y z» of ORCA); ΔE, BSSE and ΔE(CP) by hand from five energies: with E_AB = −152.80, E_A(AB) = −76.398,
E_B(AB) = −76.397, E_A = −76.396, E_B = −76.395 Eh — ΔE = −0.009, ΔE(CP) = −0.005, BSSE = +0.004 Eh (× 627.5094740631).
"""

import pytest

from azimuth import headless, headless_ghosts
from azimuth.core import INTERACTION_TASK, Calculation
from modules.sextant import binding, interaction

XYZ = ('6\nwater dimer\nO -1.551007 -0.114520 0.000000\nH -1.934259 0.762503 0.000000\nH -0.599677 0.040712 0.000000\n'
       'O 1.350625 0.111469 0.000000\nH 1.680398 -0.373741 -0.758561\nH 1.680398 -0.373741 0.758561')
PAIR = {'xyz': XYZ, 'title': 'water dimer'}
LEVEL = {'method': 'B3LYP', 'basis': 'def2-SVP', 'cores': 1}


def test_ghosts_by_number_and_in_the_text():
    made, _, _ = headless.molecule(PAIR)
    text = headless.preview('orca', PAIR, {**LEVEL, 'task': 'Энергия', 'ghosts': [4, 5, 6]})
    assert text == binding.input_text('orca', made, Calculation(cores=1, task='Энергия', dispersion='D3BJ'), [3, 4, 5])
    assert text.count(' : ') == 3 and '\nO : 1.35062500' in text and '* xyz 0 1' in text
    written = {'xyz': XYZ.replace('\nO 1.35', '\nO: 1.35').replace('\nH 1.68', '\nH : 1.68')}
    assert headless.preview('orca', written, {**LEVEL, 'task': 'Энергия'}).splitlines()[1:] == text.splitlines()[1:]
    assert headless.preview('orca', PAIR, {**LEVEL, 'task': 'Энергия', 'ghosts': '4-6'}) == text
    # a ghost of an odd nucleus: the electrons counted are those of the real atoms
    odd = headless.preview('orca', PAIR, {**LEVEL, 'task': 'Энергия', 'ghosts': [5], 'multiplicity': 2})
    assert '* xyz 0 2' in odd and odd.count(' : ') == 1


def test_what_is_refused():
    for wrong, word in (({'ghosts': [1, 2, 3, 4, 5, 6]}, 'real'), ({'ghosts': [9]}, 'from 1 to 6'), ({'ghosts': 'x'}, 'numbers'),
                        ({'ghosts': [5]}, 'Электронов'), ({'fragment_a': [1, 2, 3]}, 'fragment_a')):
        with pytest.raises(ValueError, match=word):
            headless.preview('orca', PAIR, {**LEVEL, 'task': 'Энергия', **wrong})
    with pytest.raises(ValueError, match='ORCA'):
        headless.preview('psi4', PAIR, {'task': 'Энергия', 'ghosts': [4, 5, 6]})
    # the queues of the window were computed as one single point, silently (the owner, 2026-12-16)
    for task in headless_ghosts.queue_tasks():
        with pytest.raises(ValueError, match='queue'):
            headless.preview('orca', PAIR, {**LEVEL, 'task': task})
    with pytest.raises(ValueError, match='ghosts'):
        headless.preview('orca', PAIR, {**LEVEL, 'task': INTERACTION_TASK, 'ghosts': [4]})


def test_the_five_inputs_are_those_of_the_window():
    made, _, _ = headless.molecule(PAIR)
    calc = Calculation(cores=1, task=INTERACTION_TASK, dispersion='D3BJ')
    made_here = headless_ghosts.items(made, calc, {**LEVEL, 'task': INTERACTION_TASK})
    planned = interaction.plan(made, calc)
    assert [i['role'] for i in made_here] == [p.props['role'] for p in planned] == ['ab', 'a_ab', 'b_ab', 'a', 'b']
    assert [[k - 1 for k in i['settings'].get('ghosts', [])] for i in made_here] == [p.props.get('ghosts', []) for p in planned]
    assert all(i['settings']['task'] == 'Энергия' and i['program'] == 'orca' for i in made_here)
    whole = headless.preview('orca', PAIR, {**LEVEL, 'task': INTERACTION_TASK})
    assert whole.count('# ===== ') == 5 and whole.count(' : ') == 6
    single = Calculation(cores=1, task='Энергия', dispersion='D3BJ')
    assert '\n'.join(binding.input_text('orca', made, single, [3, 4, 5]).splitlines()[1:]) in whole
    assert headless.preview('orca', PAIR, {**LEVEL, 'task': INTERACTION_TASK, 'fragment_a': '1-3'}) == whole
    with pytest.raises(ValueError):  # a wrong split: each part with an odd number of electrons
        headless_ghosts.items(made, calc, LEVEL, [1, 2])


def test_the_numbers_of_the_queue():
    rows = [{'role': role, 'energy_hartree': e} for role, e in (('ab', -152.80), ('a_ab', -76.398), ('b_ab', -76.397),
                                                               ('a', -76.396), ('b', -76.395))]
    found = headless_ghosts.summary(rows)
    assert found['dE_kcal'] == pytest.approx(-0.009 * 627.5094740631, abs=2e-3)
    assert found['dE_cp_kcal'] == pytest.approx(-0.005 * 627.5094740631, abs=2e-3)
    assert found['bsse_kcal'] == pytest.approx(0.004 * 627.5094740631, abs=2e-3) and found['bsse_kj'] > 0
    part = headless_ghosts.summary(rows[:3])  # the monomers alone not there yet
    assert part['dE_cp_kcal'] is not None and part['dE_kcal'] is None and part['bsse_kcal'] is None
    assert headless_ghosts.summary([{'energy_hartree': -1.0}]) is None  # not a counterpoise queue
