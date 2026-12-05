"""The superposition of proteins by their aligned sequences (protein_align.py)."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import protein_align as pa
from modules.compass.chemistry.formats import read_pdb

DATA = Path(__file__).resolve().parents[1] / 'data' / 'protein'


def ubiquitin():
    return read_pdb((DATA / '1ubq.pdb').read_text())


def turned(molecule, seed=1, shift=(5.0, -3.0, 8.0)):
    rng = np.random.default_rng(seed)
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    q *= np.sign(np.linalg.det(q))
    xyz = np.array([a.position for a in molecule.atoms]) @ q.T + np.array(shift)
    return replace(molecule, atoms=tuple(Atom(a.symbol, *p) for a, p in zip(molecule.atoms, xyz)))


@pytest.mark.parametrize('a,b,score,first,second', [
    # the scores and paths checked against PairwiseAligner of Biopython 1.88 (BLOSUM62, gaps −10/−1, end gaps free)
    ('MQIFVKTLTGK', 'QIFVKTLT', 38.0, 'MQIFVKTLTGK', '-QIFVKTLT--'),
    ('MQIFVKTLTGKTITLEV', 'MQIFVKTATGKTITLEV', 76.0, 'MQIFVKTLTGKTITLEV', 'MQIFVKTATGKTITLEV'),
    ('ACDEFGHIK', 'ACDGHIK', 31.0, 'ACDEFGHIK', 'ACD--GHIK'),
])
def test_alignments(a, b, score, first, second):
    found, path = pa.align(a, b)
    assert found == score
    assert ''.join(a[i] if i is not None else '-' for i, _ in path) == first
    assert ''.join(b[j] if j is not None else '-' for _, j in path) == second


def test_blosum62():
    assert pa.blosum('W', 'W') == 11 and pa.blosum('A', 'R') == -1 and pa.blosum('C', 'C') == 9
    assert pa.blosum('U', 'C') == pa.blosum('X', 'C')  # a letter not in the table scores as X


def test_a_copy_turned_and_moved_comes_back():
    m = ubiquitin()
    copy = turned(m)
    match = pa.superpose(m, copy)
    assert len(match.pairs) == len(match.kept) == 76 and match.identity == 1.0
    assert match.rmsd_core < 1e-9 and match.rmsd_all < 1e-9
    back = pa.moved(copy, match)
    assert max(abs(p - q) for a, b in zip(m.atoms, back.atoms) for p, q in zip(a.position, b.position)) < 1e-9
    assert back.residues == m.residues


def test_a_fragment_and_a_moved_loop():
    m = ubiquitin()
    keep = [k for k, r in enumerate(m.residues) if r.residue != 'HOH' and 10 <= r.number <= 60]
    fragment = Molecule('part', tuple(m.atoms[k] for k in keep), None, tuple(m.residues[k] for k in keep))
    loop = {k for k, r in enumerate(fragment.residues) if 30 <= r.number <= 33}
    bent = replace(fragment, atoms=tuple(replace(a, x=a.x + (6.0 if k in loop else 0.0))
                                         for k, a in enumerate(fragment.atoms)))
    match = pa.superpose(m, turned(bent, seed=3))
    assert len(match.pairs) == 51 and match.identity == 1.0
    assert len(match.kept) == 47 and match.rmsd_core < 1e-6 and match.rmsd_all > 1.0  # the loop dropped from the core
    text = pa.report(match, '1UBQ', 'part')
    assert 'RMSD ядра: 0.000' in text and 'идентичность последовательностей 100 %' in text


def test_no_protein_is_said():
    water = Molecule('w', (Atom('O', 0, 0, 0), Atom('H', 0.96, 0, 0), Atom('H', -0.24, 0.93, 0)))
    with pytest.raises(ValueError, match='остатков'):
        pa.superpose(water, water)
