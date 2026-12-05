"""Residues and chains of a structure (Molecule.residues) and the language of selection (selection.py)."""

from dataclasses import replace
from pathlib import Path

import pytest

from azimuth.core import Calculation, project_text, read_project
from modules.compass.chemistry import selection
from modules.compass.chemistry.formats import read_pdb, write_pdb

DATA = Path(__file__).resolve().parents[1] / 'data'


def crambin():
    return read_pdb((DATA / 'protein' / '1crn.pdb').read_text())


def ubiquitin():
    return read_pdb((DATA / 'protein' / '1ubq.pdb').read_text())


def pick(text, molecule, selected=()):
    return selection.select(text, molecule, molecule.residues, selected)


def test_a_pdb_keeps_its_residues_and_chains():
    m = crambin()
    assert len(m.residues) == len(m.atoms) == 327
    first = m.residues[0]
    assert (first.name, first.residue, first.chain, first.number, first.hetero) == ('N', 'THR', 'A', 1, False)
    assert len(selection.residues(m.residues)) == 46
    assert selection.describe(m.residues, 1) == 'A:Thr1 CA'


@pytest.mark.parametrize('rule,count', [
    ('атом CA', 46), ('name CA', 46),  # one Cα per residue
    ('остов', 185), ('backbone', 185),  # N, CA, C, O of 46 residues and the OXT of the last
    ('элемент S', 6), ('цепь A', 327), ('chain B', 0),
    ('остаток CYS и атом SG', 6), ('resn CYS and name SG', 6),
    ('номер 1–20', 20), ('index 1-20', 20),
    ('остатки 1, 3, 5', 20), ('resi 1+3+5', 20),
    ('остатки 1–3', 7 + 7 + 6), ('resi 1-3', 20),
    ('не остов', 327 - 185), ('боковые цепи', 327 - 185),
    ('остов и (остаток 1 или остаток 2)', 8),
    ('вода', 0), ('ионы', 0), ('лиганд', 0),
])
def test_the_rules_on_crambin(rule, count):
    assert len(pick(rule, crambin())) == count


def test_within_and_whole_residues():
    m = crambin()
    near = pick('в 5 Å от остатка 12', m)
    assert set(pick('остаток 12', m)) <= set(near)
    assert pick('within 5 of resi 12', m) == near
    whole = pick('целые остатки в 5 Å от остатка 12', m)
    assert set(near) <= set(whole) and whole == pick('byres within 5 of resi 12', m)
    keys = {m.residues[k].key for k in whole}
    assert len(whole) == sum(len(v) for k, v in selection.residues(m.residues).items() if k in keys)
    assert pick('выделенные', m, selected=[3, 5]) == [3, 5]
    assert pick('остатки с выделенными', m, selected=[0]) == pick('остаток 1', m)


def test_water_of_ubiquitin_and_or_by_comma():
    m = ubiquitin()
    water = pick('вода', m)
    assert len(water) == 58 and all(m.atoms[k].symbol == 'O' for k in water)
    assert pick('остов, вода', m) == sorted(set(pick('остов', m)) | set(water))
    assert pick('не (белок или вода)', m) == []


@pytest.mark.parametrize('rule', ['', 'цепь', 'в 5 от', '(остов', 'летучие мыши', 'within 5 остов'])
def test_rules_not_understood_are_said(rule):
    with pytest.raises(ValueError):
        pick(rule, crambin())


def test_a_structure_without_residues():
    m = replace(crambin(), residues=None)
    assert len(pick('элемент S', m)) == 6 and len(pick('водороды', m)) == 0
    with pytest.raises(ValueError, match='нет остатков'):
        pick('остов', m)


def test_residues_carried_through_edits_and_saved():
    m = crambin()
    moved = replace(m, atoms=tuple(replace(a, x=a.x + 1.0) for a in m.atoms), residues=None)
    assert selection.carried(m, moved).residues == m.residues  # a geometry changed
    fewer = replace(m, atoms=m.atoms[1:], residues=None)  # the first atom deleted: the others by their place
    assert selection.carried(m, fewer).residues == m.residues[1:]
    assert selection.carried(m, replace(moved, atoms=moved.atoms[1:])).residues is None  # nothing in its place
    assert m == replace(m, residues=None)  # not compared
    again, _ = read_project(project_text(m, Calculation()))
    assert again.residues == m.residues
    written = read_pdb(write_pdb(m, ()))
    assert written.residues == m.residues
    assert 'ATOM      2  CA  THR A   1' in write_pdb(m, ())
