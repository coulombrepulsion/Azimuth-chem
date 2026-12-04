"""modules/compass/chemistry/nucleic_templates.json — the base pairs and the helical step of B-DNA and A-RNA for the
builder of nucleic acids (modules/compass/chemistry/nucleic.py), taken from two crystal structures of the PDB.

§1 SOURCES
    B-DNA: 1BNA, d(CGCGAATTCGCG)₂, the Dickerson–Drew dodecamer (Drew et al., PNAS 78, 2179 (1981)).
    A-RNA: 1SDR, r(UAAGGAGGUGAU)·r(AUCACCUCCUUA), a Watson–Crick RNA duplex (Schindelin et al., J. Mol. Biol. 249, 595
    (1995)). The files are in tests/data/nucleic (the PDB is free, CC0).
§2 ALGORITHM
    Chain A residue i pairs with chain B residue 25 − i in both. The frame of a pair: the origin halfway between the C1′
    of its two nucleotides, x along C1′(1) → C1′(2), y towards the middle of their glycosidic N (N9 of a purine, N1 of a
    pyrimidine) square to x, z = x × y. One pair of every kind (A·T, T·A, G·C, C·G; A·U, U·A, G·C, C·G) from the middle
    of the duplex: the atoms of the two bases in the frame of the pair. The step: the motion from the frame of pair i to
    that of pair i + 1 in the frame of pair i, averaged over the inner steps (rotations by their quaternions, the same
    sign; shifts by their mean) — the mean helix of the crystal.
    The backbone — one sugar-phosphate unit (P … C1′) for every nucleotide, as the fibre models of Arnott have it: the
    pairs of the crystal differ, and a backbone of each pair put on the mean step left joints O3′–P from 0.9 to 3.2 Å.
    Of the inner nucleotides of both strands (the second one turned onto the place of the first by the dyad of the
    pair, 180° about y) the one whose O3′ comes nearest to closing the joint with its copy one step on (C3′···P
    nearest to 2.60 Å, O3′–P to 1.60 Å) is taken, and its O3′ put where C3′–O3′ is 1.43 Å and O3′–P 1.60 Å (the point
    of that circle nearest to where it was). The second strand is the dyad image of the first.
    The bases of the crystals are not quite ideal (N···N, N···O of the pairs of 1SDR 2.5–2.6 Å, of 1BNA 2.6–2.9 Å),
    and those of different pairs put on the mean step may come too near (2.2 Å). So the bases are moved a little as rigid
    bodies (settle): the hydrogen bonds of a pair to 2.90 Å, its other atoms no nearer than 3.2 Å, their C1′ onto that
    of the backbone, no heavy atoms of the bases a step apart nearer than 3.2 Å (the stacking of nucleic acids:
    3.3–3.4 Å), nor of a base and the backbone of another nucleotide nearer than 3.5 Å.
§4 SPECIFICATION
    python tools/nucleic_templates.py — writes the JSON: {form: {source, twist, rise, step: {rotation, shift},
    backbone: [[name, x, y, z] …] (the place of the first strand), unit (the nucleotide it came from), joint (O3′–P,
    C3′···P before the mending, Å), pairs: {'AT': {'first': [[name, x, y, z] …], 'second': […]} …} — the bases}}.
"""

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'tests' / 'data' / 'nucleic'
OUT = ROOT / 'modules' / 'compass' / 'chemistry' / 'nucleic_templates.json'
PURINES = {'A', 'G'}
FORMS = {
    'B-DNA': ('1BNA', {'AT': (5, 20), 'TA': (7, 18), 'GC': (4, 21), 'CG': (3, 22)}, range(2, 10)),
    'A-RNA': ('1SDR', {'AU': (2, 23), 'UA': (9, 16), 'GC': (4, 21), 'CG': (15, 10)}, range(2, 10)),
}


def read(code):
    residues = {}
    for line in (DATA / f'{code}.pdb').read_text(encoding='ascii').splitlines():
        if not line.startswith('ATOM'):
            continue
        if line[16] not in ' A':  # the first of alternative positions
            continue
        name = line[12:16].strip()
        if name.startswith('H'):
            continue
        number = int(line[22:26])
        base = line[17:20].strip()[-1]  # DA → A, U → U
        xyz = np.array([float(line[30:38]), float(line[38:46]), float(line[46:54])])
        residues.setdefault(number, {'base': base, 'atoms': {}})['atoms'][name] = xyz
    return residues


def glycosidic(residue):
    return residue['atoms']['N9' if residue['base'] in PURINES else 'N1']


def frame(first, second):
    a, b = first['atoms']["C1'"], second['atoms']["C1'"]
    origin = (a + b) / 2
    x = (b - a) / np.linalg.norm(b - a)
    toward = (glycosidic(first) + glycosidic(second)) / 2 - origin
    y = toward - np.dot(toward, x) * x
    y /= np.linalg.norm(y)
    return origin, np.vstack([x, y, np.cross(x, y)])  # rows: the axes


def quaternion(m):
    w = np.sqrt(max(0.0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    x = np.copysign(np.sqrt(max(0.0, 1 + m[0, 0] - m[1, 1] - m[2, 2])) / 2, m[2, 1] - m[1, 2])
    y = np.copysign(np.sqrt(max(0.0, 1 - m[0, 0] + m[1, 1] - m[2, 2])) / 2, m[0, 2] - m[2, 0])
    z = np.copysign(np.sqrt(max(0.0, 1 - m[0, 0] - m[1, 1] + m[2, 2])) / 2, m[1, 0] - m[0, 1])
    return np.array([w, x, y, z])


def matrix(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


BACKBONE = ('P', 'OP1', 'OP2', "O5'", "C5'", "C4'", "O4'", "C3'", "O3'", "C2'", "O2'", "C1'")
DYAD = np.diag([-1.0, 1.0, -1.0])


def mend(c3, p, o3, bond=1.43, joint=1.60):
    """The point at bond from c3 and joint from p nearest to o3."""
    axis = p - c3
    d = np.linalg.norm(axis)
    axis /= d
    along = (bond ** 2 - joint ** 2 + d ** 2) / (2 * d)
    radius = np.sqrt(max(0.0, bond ** 2 - along ** 2))
    centre = c3 + along * axis
    side = o3 - centre
    side -= np.dot(side, axis) * axis
    return centre + radius * side / np.linalg.norm(side)


# the Watson–Crick hydrogen bonds (the first base, the second one)
HBONDS = {'AT': [('N1', 'N3'), ('N6', 'O4')], 'AU': [('N1', 'N3'), ('N6', 'O4')],
          'GC': [('N1', 'N3'), ('N2', 'O2'), ('O6', 'N4')]}
# Å: N···N, N···O of a Watson–Crick pair; the nearest heavy atoms of stacked bases; of a base and the backbone of
# another nucleotide (with their H: C2′···C8 of the next purine 3.5 Å keeps H2″···H8 at 2.1 Å and more)
HBOND, STACK, SUGAR = 2.90, 3.20, 3.50


def rotate(vector):
    angle = np.linalg.norm(vector)
    if angle < 1e-12:
        return np.eye(3)
    k = vector / angle
    cross = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(angle) * cross + (1 - np.cos(angle)) * cross @ cross


def settle(bases, c1, rotation, shift, backbone):
    """The bases moved a little as rigid bodies (6 numbers each): the hydrogen bonds of a pair to HBOND, its C1′
    onto that of the backbone (c1[side]), no heavy atoms of the bases of two pairs a step apart nearer than STACK, nor
    of a base and the backbone (the unit of each strand) of the other nucleotides of its pair and of the pairs next to
    it nearer than SUGAR, as little a motion as can be — least squares by Levenberg–Marquardt."""
    keys = [(kind, side) for kind in bases for side in ('first', 'second')]
    names = {key: list(bases[key[0]][key[1]]) for key in keys}
    start = {key: np.array([bases[key[0]][key[1]][n] for n in names[key]]) for key in keys}
    centre = {key: start[key].mean(axis=0) for key in keys}

    def placed(x):
        out = {}
        for k, key in enumerate(keys):
            r, t = rotate(x[6 * k:6 * k + 3]), x[6 * k + 3:6 * k + 6]
            out[key] = (start[key] - centre[key]) @ r.T + centre[key] + t
        return out

    def residuals(x):
        at = placed(x)
        res = [0.5 * x[6 * k:6 * k + 3] for k in range(len(keys))] + [0.2 * x[6 * k + 3:6 * k + 6]
                                                                        for k in range(len(keys))]
        for kind in bases:
            a, b = at[(kind, 'first')], at[(kind, 'second')]
            bonded = set()
            for x1, x2 in HBONDS[kind if kind in HBONDS else kind[::-1]]:
                if kind not in HBONDS:
                    x1, x2 = x2, x1
                bonded.add((x1, x2))
                d = np.linalg.norm(a[names[(kind, 'first')].index(x1)] - b[names[(kind, 'second')].index(x2)])
                res.append([3.0 * (d - HBOND)])
            d = np.linalg.norm(a[:, None] - b[None], axis=2)
            for i, n1 in enumerate(names[(kind, 'first')]):
                for j, n2 in enumerate(names[(kind, 'second')]):
                    if (n1, n2) not in bonded:
                        res.append([3.0 * max(0.0, STACK - d[i, j])])
            for side, xyz in (('first', a), ('second', b)):
                res.append(2.0 * (xyz[names[(kind, side)].index("C1'")] - c1[side]))
        heavy = {kind: np.vstack([at[(kind, 'first')], at[(kind, 'second')]]) for kind in bases}
        for p in bases:
            for q in bases:
                d = np.linalg.norm(heavy[p][:, None] - (heavy[q] @ rotation.T + shift)[None], axis=2)
                res.append(3.0 * np.clip(STACK - d, 0, None).ravel())
        for (kind, side), xyz in at.items():
            ring = np.array([v for n, v in zip(names[(kind, side)], xyz) if n != "C1'"])
            d = np.linalg.norm(ring[:, None] - around[side][None], axis=2)
            res.append(3.0 * np.clip(SUGAR - d, 0, None).ravel())
        return np.concatenate([np.ravel(v) for v in res])

    sugars = {side: np.array([xyz for n, xyz in units.items() if n != "C1'"]) for side, units in backbone.items()}
    around = {side: np.vstack([sugars['first' if side == 'second' else 'second']]
                              + [s @ rotation.T + shift for s in sugars.values()]
                              + [(s - shift) @ rotation for s in sugars.values()]) for side in sugars}
    x = np.zeros(6 * len(keys))
    damping = 1e-2
    cost = np.sum(residuals(x) ** 2)
    for _ in range(200):
        r0 = residuals(x)
        jac = np.empty((len(r0), len(x)))
        for k in range(len(x)):
            dx = np.zeros_like(x)
            dx[k] = 1e-6
            jac[:, k] = (residuals(x + dx) - r0) / 1e-6
        normal = jac.T @ jac
        step = np.linalg.solve(normal + damping * np.diag(np.diag(normal) + 1e-9), -jac.T @ r0)
        trial = np.sum(residuals(x + step) ** 2)
        if trial < cost:
            x, cost, damping = x + step, trial, damping / 3
            if np.linalg.norm(step) < 1e-7:
                break
        else:
            damping *= 4
    at = placed(x)
    return {kind: {side: {n: at[(kind, side)][i] for i, n in enumerate(names[(kind, side)])}
                   for side in ('first', 'second')} for kind in bases}


def form(code, pairs, steps):
    residues = read(code)
    out = {'source': code, 'pairs': {}}
    bases = {}
    for kind, (i, j) in pairs.items():
        first, second = residues[i], residues[j]
        assert first['base'] + second['base'] == kind, (code, kind, first['base'], second['base'])
        origin, axes = frame(first, second)
        bases[kind] = {side: {name: axes @ (xyz - origin) for name, xyz in residue['atoms'].items()
                              if name not in BACKBONE or name == "C1'"}
                       for side, residue in (('first', first), ('second', second))}
    quats, shifts = [], []
    for i in steps:
        o1, a1 = frame(residues[i], residues[25 - i])
        o2, a2 = frame(residues[i + 1], residues[24 - i])
        rotation = a1 @ a2.T  # the axes of pair i + 1 in the frame of pair i (columns)
        shift = a1 @ (o2 - o1)
        q = quaternion(rotation)
        if quats and np.dot(q, quats[0]) < 0:
            q = -q
        quats.append(q)
        shifts.append(shift)
    rotation = matrix(np.mean(quats, axis=0))
    shift = np.mean(shifts, axis=0)
    angle = np.degrees(np.arccos(max(-1.0, min(1.0, (np.trace(rotation) - 1) / 2))))
    out['step'] = {'rotation': [[round(float(v), 6) for v in row] for row in rotation],
                   'shift': [round(float(v), 4) for v in shift]}
    out['turn'] = round(float(angle), 2)  # the angle of the screw, °
    best = None
    for i in range(min(steps), max(steps) + 2):
        for a, b, flip in ((i, 25 - i, False), (25 - i, i, True)):
            origin, axes = frame(residues[b], residues[a]) if flip else frame(residues[a], residues[b])
            unit = {n: axes @ (x - origin) for n, x in residues[a]['atoms'].items() if n in BACKBONE}
            if flip:
                unit = {n: DYAD @ v for n, v in unit.items()}
            if 'P' not in unit:
                continue
            p_next = rotation @ unit['P'] + shift
            joint = (float(np.linalg.norm(unit["O3'"] - p_next)), float(np.linalg.norm(unit["C3'"] - p_next)))
            score = abs(joint[1] - 2.60) + abs(joint[0] - 1.60)
            if best is None or score < best[0]:
                best = (score, f"{'B' if flip else 'A'}{a}", unit, joint, p_next)
    _, name, unit, joint, p_next = best
    unit["O3'"] = mend(unit["C3'"], p_next, unit["O3'"])
    out['backbone'] = [[n, *map(lambda v: round(float(v), 4), unit[n])] for n in BACKBONE if n in unit]
    bases = settle(bases, {'first': unit["C1'"], 'second': DYAD @ unit["C1'"]}, rotation, shift,
                   {'first': unit, 'second': {n: DYAD @ v for n, v in unit.items()}})
    out['pairs'] = {kind: {side: [[n, *map(lambda v: round(float(v), 4), xyz)] for n, xyz in atoms.items()
                               if n != "C1'"] for side, atoms in pair.items()} for kind, pair in bases.items()}
    out['unit'] = name
    out['joint'] = [round(joint[0], 3), round(joint[1], 3)]
    axis = np.array([rotation[2, 1] - rotation[1, 2], rotation[0, 2] - rotation[2, 0], rotation[1, 0] - rotation[0, 1]])
    axis /= np.linalg.norm(axis)
    out['rise'] = round(float(abs(np.dot(shift, axis))), 3)  # along the screw axis, Å
    return out


def main():
    data = {name: form(*spec) for name, spec in FORMS.items()}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    for name, d in data.items():
        print(name, d['source'], 'turn', d['turn'], 'rise', d['rise'], 'unit', d['unit'], 'joint', d['joint'])


if __name__ == '__main__':
    main()
