"""The protonation states at a pH (protonation.py)."""

import pytest

from modules.compass.chemistry import protonation as pr
from modules.compass.chemistry.formats_smiles import from_smiles


def kinds(molecule, ph=7.4):
    return [(g.kind, g.protonated) for g in pr.plan(molecule, ph).groups]


@pytest.mark.parametrize('smiles,groups,charge', [
    ('NCC(=O)O', [('amine1', False), ('carboxyl', True)], 0),  # glycine → the zwitterion
    ('CC(=O)O', [('carboxyl', True)], -1),
    ('CC(=O)[O-]', [('carboxyl', False)], 0),
    ('c1ccccc1O', [('phenol', True)], 0),
    ('c1ccccc1[O-]', [('phenol', False)], +1),
    ('c1ccncc1', [('pyridine', False)], 0),
    ('c1cc[nH+]cc1', [('pyridine', True)], -1),
    ('CN', [('amine1', False)], +1),
    ('C1CCNCC1', [('amine2', False)], +1),
    ('CC(C)N(C)C', [('amine3', False)], +1),
    ('Nc1ccccc1', [('aniline', False)], 0),
    ('NC(N)=N', [('guanidine', False)], +1),
    ('CC(=N)N', [('amidine', False)], +1),
    ('c1c[nH]cn1', [('imidazole', False)], 0),
    ('c1c[nH]c[nH+]1', [('imidazole', True)], -1),
    ('CS', [('thiol', True)], 0),
    ('OS(=O)(=O)c1ccccc1', [('sulfonic', True)], -1),
    ('OP(=O)(O)O', [('phosphate', True), ('phosphate2', True), ('phosphate2', True)], -2),  # HPO4²⁻ above 7.2
    ('CC(=O)NC', [], 0),  # an amide is not basic
    ('c1ccc2[nH]ccc2c1', [], 0),  # nor the N of indole
])
def test_groups_and_the_charge_at_74(smiles, groups, charge):
    molecule = from_smiles(smiles)
    plan = pr.plan(molecule, 7.4)
    assert [(g.kind, g.protonated) for g in plan.groups] == groups
    assert plan.charge == charge
    after = pr.apply(molecule, plan)
    assert len(after.atoms) == len(molecule.atoms) + charge
    again = pr.plan(after, 7.4)  # the structure made is the one of that pH
    assert not again.add and not again.remove


def test_glycine_at_three_ph():
    glycine = from_smiles('NCC(=O)O')
    assert pr.plan(glycine, 1.0).charge == +1  # NH3⁺ and COOH
    assert pr.plan(glycine, 7.4).charge == 0  # NH3⁺ and COO⁻
    assert pr.plan(glycine, 13.0).charge == -1  # NH2 and COO⁻
    text = pr.text(glycine, pr.plan(glycine, 7.4))
    assert 'карбоксильная группа, pKa 4.2' in text and 'заряд меняется на +0' in text


def test_a_group_near_the_ph_is_flagged():
    histamine = from_smiles('NCCc1c[nH]cn1')
    plan = pr.plan(histamine, 7.4)
    assert [g.kind for g in plan.groups] == ['amine1', 'imidazole'] and plan.charge == +1
    assert 'неочевидно' in pr.text(histamine, plan)  # the imidazole, pKa 7.0


def test_the_pka_of_a_residue_of_a_protein():
    from dataclasses import replace

    from azimuth.core import AtomInfo

    lysine_like = from_smiles('CCCCN')
    residues = tuple(AtomInfo('X', 'LYS', 'A', 1) for _ in lysine_like.atoms)
    plan = pr.plan(replace(lysine_like, residues=residues), 10.5, residues)
    assert plan.groups[0].pka == 10.4 and not plan.add  # Lys 10.4 (Thurlkill et al.): neutral at 10.5
    assert pr.plan(lysine_like, 10.5).add  # a plain amine (10.6) is still protonated
