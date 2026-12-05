"""Superposition of two proteins: their sequences aligned, then the Cα of the aligned residues superposed — as
MatchMaker of UCSF Chimera.

§1 THEORY
    The sequences — the residues of a chain (one letter each) — are aligned globally by the algorithm of Needleman and
    Wunsch with affine gaps (Gotoh, J. Mol. Biol. 162, 705 (1982)): the score of a pair from BLOSUM62 (Henikoff &
    Henikoff, PNAS 89, 10915 (1992)), a gap of length k costs open + (k − 1)·extend (−10 and −1 by default, as
    Chimera); the end gaps are free (one chain may be a fragment of the other). The aligned pairs give pairs of Cα; the
    rotation of Kabsch superposes them; as MatchMaker, the pairs farther apart than 2 Å after the fit are dropped (at
    most a tenth of them a round) and the fit done again until none is dropped — the RMSD of the kept pairs (the core)
    and of all of them is told. The identity — the share of identical residues among the aligned pairs.
§2 ALGORITHM
    as §1; three matrices of Gotoh (match, gap in A, gap in B) and the trace back; numpy for the fit.
§4 SPECIFICATION
    BLOSUM62 (data/blosum62.json); chains(molecule) -> {chain: [(residue key, letter, Cα atom | None)]};
    align(a, b, open=-10, extend=-1) -> (score, [(i | None, j | None)]); superpose(reference, mobile,
    chain_a=None, chain_b=None, cutoff=2.0) -> Match(pairs, kept, rmsd_all, rmsd_core, identity, rotation, shift,
    text_a, text_b); moved(molecule, match) -> the mobile structure turned and moved onto the reference.
§7 TESTS tests/compass/test_protein_align.py — against PairwiseAligner of Biopython on sequences; ubiquitin turned
    and moved superposed back (RMSD 0); a fragment; a mutant.
"""

import json
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from azimuth.i18n import tr

TABLE = Path(__file__).with_name('data') / 'blosum62.json'
ONE = {'ALA': 'A', 'ARG': 'R', 'ASN': 'N', 'ASP': 'D', 'CYS': 'C', 'GLN': 'Q', 'GLU': 'E', 'GLY': 'G', 'HIS': 'H',
       'ILE': 'I', 'LEU': 'L', 'LYS': 'K', 'MET': 'M', 'PHE': 'F', 'PRO': 'P', 'SER': 'S', 'THR': 'T', 'TRP': 'W',
       'TYR': 'Y', 'VAL': 'V', 'SEC': 'U', 'PYL': 'O', 'MSE': 'M', 'HSD': 'H', 'HSE': 'H', 'HIE': 'H', 'HID': 'H',
       'HIP': 'H', 'CYX': 'C', 'ASH': 'D', 'GLH': 'E'}
_BLOSUM = {}


def blosum(a, b):
    if not _BLOSUM:
        _BLOSUM.update(json.loads(TABLE.read_text(encoding='utf-8'))['scores'])
    row = _BLOSUM.get(a) or _BLOSUM['X']
    return row.get(b, row['X'])


@dataclass(frozen=True)
class Match:
    pairs: tuple  # (atom of a Cα of the reference, atom of the mobile) of the aligned residues
    kept: tuple  # those of the core after the pruning
    rmsd_all: float
    rmsd_core: float
    identity: float
    rotation: object
    shift: object
    text_a: str
    text_b: str
    score: float


def chains(molecule):
    """{chain: [(key, letter, Cα atom or None)]} of the amino acids of the structure, in order."""
    from modules.compass.chemistry.selection import residues as group

    info = molecule.residues
    if not info:
        raise ValueError(tr('В структуре нет остатков (она не из PDB) — выравнивать нечего.'))
    out = {}
    for key, atoms in group(info).items():
        name = info[atoms[0]].residue.upper()
        if name not in ONE:
            continue
        alpha = next((k for k in atoms if info[k].name.upper() == 'CA'), None)
        out.setdefault(info[atoms[0]].chain, []).append((key, ONE[name], alpha))
    if not out:
        raise ValueError(tr('В структуре нет аминокислот.'))
    return out


def align(a, b, open_=-10.0, extend=-1.0):
    """(score, [(i | None, j | None)]) — the global alignment of the texts a and b with free end gaps (Gotoh: the
    states 0 — a pair, 1 — a residue of a against a gap, 2 — a residue of b against a gap; pointers kept)."""
    n, m = len(a), len(b)
    low = -1e18
    score = np.full((3, n + 1, m + 1), low)
    back = np.zeros((3, n + 1, m + 1), dtype=np.int8)
    score[0, 0, 0] = 0.0
    for i in range(1, n + 1):  # leading gaps are free
        score[1, i, 0] = 0.0
        back[1, i, 0] = 1 if i > 1 else 0
    for j in range(1, m + 1):
        score[2, 0, j] = 0.0
        back[2, 0, j] = 2 if j > 1 else 0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            prev = score[:, i - 1, j - 1]
            k = int(np.argmax(prev))
            score[0, i, j] = prev[k] + blosum(a[i - 1], b[j - 1])
            back[0, i, j] = k
            o, e = (0.0, 0.0) if j == m else (open_, extend)  # trailing gaps are free
            options = (score[0, i - 1, j] + o, score[1, i - 1, j] + e, score[2, i - 1, j] + o)
            k = int(np.argmax(options))
            score[1, i, j], back[1, i, j] = options[k], k
            o, e = (0.0, 0.0) if i == n else (open_, extend)
            options = (score[0, i, j - 1] + o, score[1, i, j - 1] + o, score[2, i, j - 1] + e)
            k = int(np.argmax(options))
            score[2, i, j], back[2, i, j] = options[k], k
    state = int(np.argmax(score[:, n, m]))
    best = float(score[state, n, m])
    i, j, out = n, m, []
    while i > 0 or j > 0:
        previous = int(back[state, i, j])
        if state == 0:
            out.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif state == 1:
            out.append((i - 1, None))
            i -= 1
        else:
            out.append((None, j - 1))
            j -= 1
        state = previous
        if i == 0 and j > 0:
            state = 2
        elif j == 0 and i > 0:
            state = 1
    return best, out[::-1]


def _kabsch(p, q):
    """(rotation, shift) with q ≈ p @ rotation.T + shift."""
    a, b = p.mean(axis=0), q.mean(axis=0)
    u, _, vt = np.linalg.svd((p - a).T @ (q - b))
    d = np.sign(np.linalg.det(vt.T @ u.T))
    rotation = vt.T @ np.diag([1.0, 1.0, d]) @ u.T
    return rotation, b - a @ rotation.T


def _rmsd(p, q):
    return float(np.sqrt(((p - q) ** 2).sum(axis=1).mean())) if len(p) else 0.0


def superpose(reference, mobile, chain_a=None, chain_b=None, cutoff=2.0):
    """The mobile structure fitted onto the reference by their aligned Cα (§1)."""
    ca, cb = chains(reference), chains(mobile)
    chain_a = chain_a if chain_a in ca else max(ca, key=lambda c: len(ca[c]))
    chain_b = chain_b if chain_b in cb else max(cb, key=lambda c: len(cb[c]))
    ra, rb = ca[chain_a], cb[chain_b]
    text_a, text_b = ''.join(x[1] for x in ra), ''.join(x[1] for x in rb)
    score, path = align(text_a, text_b)
    aligned = [(i, j) for i, j in path if i is not None and j is not None]
    same = sum(text_a[i] == text_b[j] for i, j in aligned)
    pairs = [(ra[i][2], rb[j][2]) for i, j in aligned if ra[i][2] is not None and rb[j][2] is not None]
    if len(pairs) < 3:
        raise ValueError(tr('Выровнено меньше трёх пар Cα — наложить нельзя.'))
    xa = np.array([reference.atoms[k].position for k, _ in pairs])
    xb = np.array([mobile.atoms[k].position for _, k in pairs])
    kept = np.ones(len(pairs), dtype=bool)
    for _ in range(50):
        rotation, shift = _kabsch(xb[kept], xa[kept])
        far = np.linalg.norm(xb @ rotation.T + shift - xa, axis=1)
        drop = kept & (far > cutoff)
        if not drop.any() or kept.sum() <= 3:
            break
        limit = max(1, int(0.1 * kept.sum()))  # at most a tenth a round, the farthest first
        worst = np.argsort(-np.where(drop, far, -1.0))[:limit]
        kept[worst[drop[worst]]] = False
    rotation, shift = _kabsch(xb[kept], xa[kept])
    fitted = xb @ rotation.T + shift
    path_a = ''.join(text_a[i] if i is not None else '-' for i, _ in path)
    path_b = ''.join(text_b[j] if j is not None else '-' for _, j in path)
    return Match(tuple(pairs), tuple(p for p, k in zip(pairs, kept) if k), _rmsd(fitted, xa),
                 _rmsd(fitted[kept], xa[kept]), same / max(1, len(aligned)), rotation, shift, path_a, path_b, score)


def moved(molecule, match):
    """The mobile structure turned and moved onto the reference (its residues kept)."""
    xyz = np.array([a.position for a in molecule.atoms]) @ match.rotation.T + match.shift
    atoms = tuple(replace(a, x=float(p[0]), y=float(p[1]), z=float(p[2])) for a, p in zip(molecule.atoms, xyz))
    return replace(molecule, atoms=atoms)


def report(match, name_a, name_b, width=60):
    lines = [tr('Наложение {} на {}: пар Cα {}, ядро {} (дальше 2 Å — отброшены).').format(
                 name_b, name_a, len(match.pairs), len(match.kept)),
             tr('RMSD ядра: {:.3f} Å; всех пар: {:.3f} Å; идентичность последовательностей {:.0f} %.').format(
                 match.rmsd_core, match.rmsd_all, 100 * match.identity), '']
    for k in range(0, len(match.text_a), width):
        a, b = match.text_a[k:k + width], match.text_b[k:k + width]
        marks = ''.join('|' if x == y and x != '-' else (':' if x != '-' and y != '-' and blosum(x, y) > 0 else ' ')
                        for x, y in zip(a, b))
        lines += [a, marks, b, '']
    lines.append(tr('Выравнивание: Нидлман — Вунш с аффинными штрафами (−10, −1), BLOSUM62; наложение Кабша по Cα, '
                    'отсев пар дальше 2 Å, как в MatchMaker.'))
    return '\n'.join(lines)
