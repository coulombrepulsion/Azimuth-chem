"""R/S and E/Z (modules/compass/chemistry/stereo.py) against the CIP labeler of RDKit; the check that an edit kept the
configurations; «Инструменты → Стереохимия» and the labels on the model."""

from dataclasses import replace
from pathlib import Path

import pytest

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import stereo
from modules.compass.chemistry.formats import read_sdf_records, sdf_properties

DATA = Path(__file__).resolve().parents[1] / 'data' / 'stereo' / 'cip_rdkit.sdf'


def records():
    text = DATA.read_text(encoding='utf-8')
    return list(zip(read_sdf_records(text), sdf_properties(text)))


def expected(props):
    centres = {int(k): c for k, c in (x.split(':') for x in props.get('CIP_ATOMS', '').split(';') if x)}
    bonds = {}
    for x in props.get('CIP_BONDS', '').split(';'):
        if x:
            pair, c = x.split(':')
            i, j = (int(k) for k in pair.split('-'))
            bonds[(min(i, j), max(i, j))] = c
    return centres, bonds


@pytest.mark.parametrize('molecule,props', records(), ids=[m.title for m, _ in records()])
def test_labels_match_the_cip_labeler_of_rdkit(molecule, props):
    centres, bonds = expected(props)
    found = stereo.assign(molecule)
    assert found.centres == centres
    assert found.bonds == bonds
    assert not found.undetermined


def mirrored(molecule):
    return replace(molecule, atoms=tuple(replace(a, x=-a.x) for a in molecule.atoms))


def bromochlorofluoromethane(sign=1.0):
    # C at the origin; H, F, Cl, Br at the corners of a tetrahedron
    corners = ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))
    atoms = [Atom('C', 0.0, 0.0, 0.0)]
    for symbol, (x, y, z) in zip(('H', 'F', 'Cl', 'Br'), corners):
        atoms.append(Atom(symbol, 0.6 * x * sign, 0.6 * y, 0.6 * z))
    return Molecule('CHFClBr', tuple(atoms), ((0, 1, 1), (0, 2, 1), (0, 3, 1), (0, 4, 1)))


def test_a_mirror_image_turns_every_centre_over():
    one = bromochlorofluoromethane()
    other = bromochlorofluoromethane(-1.0)
    a, b = stereo.assign(one).centres, stereo.assign(other).centres
    assert set(a) == set(b) == {0} and {a[0], b[0]} == {'R', 'S'}
    turned = stereo.flipped(one, other)
    assert turned == [f'C1: {a[0]} → {b[0]}']
    assert stereo.flipped(one, one) == []


def test_a_cholesterol_and_its_mirror_image():
    molecule = next(m for m, _ in records() if m.title == 'cholesterol')
    centres = stereo.assign(molecule).centres
    assert len(centres) == 8
    turned = stereo.flipped(molecule, mirrored(molecule))
    assert len(turned) == 8
    # another molecule (other atoms) is no edit of this one
    assert stereo.flipped(molecule, bromochlorofluoromethane()) == []


def test_report_text():
    molecule = bromochlorofluoromethane()
    text = stereo.text(molecule, stereo.assign(molecule))
    assert 'Стереоцентры (1)' in text and 'C1 — ' in text
    water = Molecule('water', (Atom('O', 0, 0, 0), Atom('H', 0.96, 0, 0), Atom('H', -0.24, 0.93, 0)))
    assert 'нет' in stereo.text(water, stereo.assign(water))
