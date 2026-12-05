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


PSEUDO = Path(__file__).resolve().parents[1] / 'data' / 'stereo' / 'cip_pseudo.sdf'


def pseudo_records():
    text = PSEUDO.read_text(encoding='utf-8')
    return list(zip(read_sdf_records(text), sdf_properties(text)))


@pytest.mark.parametrize('molecule,props', pseudo_records(), ids=[m.title for m, _ in pseudo_records()])
def test_pseudoasymmetric_centres_by_rule_five(molecule, props):
    # 0.335.0: r/s of an acyclic centre between mirror-image branches (rule 5), as the CIP labeler of RDKit; in a
    # ring (inositol, trans-1,4-dimethylcyclohexane) no label is given — said as not determined — never a wrong one
    centres, _ = expected(props)
    found = stereo.assign(molecule)
    assert found.centres == centres and not found.undetermined  # in rings too since 0.336.0


def test_a_centre_turned_over():
    m = next(m for m, _ in records() if m.title == 'cholesterol')
    before = stereo.assign(m).centres
    for centre in sorted(before):
        after = stereo.assign(stereo.invert(m, centre)).centres
        assert after[centre] == {'R': 'S', 'S': 'R'}[before[centre]]
        assert all(after[k] == v for k, v in before.items() if k != centre)
    sulfoxide = next(m for m, _ in records() if m.title == 'methyl phenyl sulfoxide')
    s = stereo.assign(sulfoxide).centres
    assert stereo.assign(stereo.invert(sulfoxide, 1)).centres[1] != s[1]  # the lone pair side
    from modules.compass.chemistry.formats_smiles import from_smiles

    spiro = from_smiles('C1CCC2(C1)CCCC2')  # spiro[4.4]nonane: every ligand of C4 in a ring with another
    with pytest.raises(ValueError, match='кольц'):
        stereo.invert(spiro, 3)
    water = Molecule('water', (Atom('O', 0, 0, 0), Atom('H', 0.96, 0, 0), Atom('H', -0.24, 0.93, 0)))
    with pytest.raises(ValueError):
        stereo.invert(water, 0)


RINGS = Path(__file__).resolve().parents[1] / 'data' / 'stereo' / 'cip_rings.sdf'


def ring_records():
    text = RINGS.read_text(encoding='utf-8')
    return list(zip(read_sdf_records(text), sdf_properties(text)))


@pytest.mark.parametrize('molecule,props', ring_records(), ids=[m.title for m, _ in ring_records()])
def test_centres_in_rings_by_auxiliary_descriptors(molecule, props):
    # 0.336.0: cis/trans-1,4-disubstituted cyclohexanes (s/r), 1,3-cyclobutanes, a cyclopropane, inositols — the
    # auxiliary descriptors of the digraph (stereo_aux.py); R/S where rule 4 decides, r/s where rule 5 does
    centres, _ = expected(props)
    found = stereo.assign(molecule)
    assert found.centres == centres and not found.undetermined
