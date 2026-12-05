"""Analysis of a trajectory of a protein: the fluctuations of its residues (RMSF), the occupancy of its hydrogen bonds,
its secondary structure frame by frame (DSSP) and the clusters of its conformations.

§1 THEORY
    The frames are first superposed on the atoms of the fit (Cα by default) — the rotation of Kabsch (Acta Cryst. A32,
    922 (1976)) that minimises the RMSD to the reference — so that the motion of the whole does not count. RMSF of an
    atom = √⟨|r(t) − ⟨r⟩|²⟩ about its mean position (the frames fitted on the first, then on their mean); a residue —
    its Cα (or the mean of its atoms). A hydrogen bond D–H···A: H···A ≤ 2.5 Å and the angle D–H···A ≥ 120° (as gmx hbond
    and VMD); its occupancy — the share of frames that have it. The secondary structure (Kabsch & Sander, Biopolymers
    22, 2577 (1983)): the electrostatic energy of C=O of residue i with N–H of residue j, E = 0.084·332·(1/r_ON + 1/r_CH
    − 1/r_OH − 1/r_CN) kcal/mol, a bond when E < −0.5; an n-turn at i — a bond i → i + n; two 4-turns at i − 1 and i — an
    α-helix H over i … i + 3 (3-turns — 3₁₀ helix G); a bridge of i and j (parallel: i − 1 → j and j → i + 1, or j − 1 → i
    and i → j + 1; antiparallel: i → j and j → i, or i − 1 → j + 1 and j − 1 → i + 1) — E when a neighbour is bridged
    too, B alone; a turn not in a helix — T; the rest — coil «-». The H of N is placed as DSSP does when the frame has
    none: 1.0 Å from N opposite to the C=O of the residue before. Clusters (the algorithm of GROMOS, Daura et al., Angew.
    Chem. 38, 236 (1999)): the RMSD of every pair of frames after their superposition; the frame with the most
    neighbours within the cutoff and those neighbours make a cluster, taken away; again until none is left; the central
    frame represents it.
§2 ALGORITHM
    as §1, with numpy: the superposition by the SVD of the 3 × 3 covariance (all pairs at once for the clusters), the
    hydrogen bonds by blocks of the H against the acceptors, the energies of DSSP of all pairs of residues of one
    frame at once (only pairs with Cα closer than 9 Å count).
§4 SPECIFICATION
    coordinates(frames) -> F × N × 3; superposed(xyz, fit) -> F × N × 3; rmsf(xyz, fit) -> N; residue_rmsf(values,
    residues, symbols) -> [(label, value)]; hbonds(xyz, symbols, among=None, bonds=None) -> [(d, h, a, occupancy)] by
    occupancy; dssp(frame_xyz, residues) -> {residue key: letter}; secondary(xyz, residues) -> (keys, [strings per
    frame]); shares(strings) -> [(helix, strand) per residue]; clusters(xyz, fit, cutoff) -> [(centre, [frames])].
§7 TESTS tests/compass/test_md_protein.py.
"""

import numpy as np

from azimuth.i18n import tr

HB_DISTANCE = 2.5  # Å, H···A
HB_ANGLE = 120.0  # °, D–H···A
DSSP_CUTOFF = -0.5  # kcal/mol
DSSP_FACTOR = 0.084 * 332.0


def coordinates(frames):
    """The frames (Molecule with the same atoms) as an F × N × 3 array."""
    if not frames:
        raise ValueError(tr('В траектории нет кадров.'))
    n = len(frames[0].atoms)
    if any(len(f.atoms) != n for f in frames):
        raise ValueError(tr('Число атомов меняется от кадра к кадру.'))
    return np.array([[a.position for a in f.atoms] for f in frames], dtype=float)


def _fit(mobile, reference):
    """The rotation (3 × 3) and the shifts bringing the points mobile (M × 3) onto reference (Kabsch)."""
    a, b = mobile.mean(axis=0), reference.mean(axis=0)
    h = (mobile - a).T @ (reference - b)
    u, _, vt = np.linalg.svd(h)
    d = np.sign(np.linalg.det(vt.T @ u.T))
    rotation = vt.T @ np.diag([1.0, 1.0, d]) @ u.T
    return rotation, a, b


def superposed(xyz, fit, reference=None):
    """Every frame turned and moved so that its atoms fit lie on those of reference (the first frame by default)."""
    fit = list(fit)
    if len(fit) < 3:
        raise ValueError(tr('Для наложения кадров нужно хотя бы три атома.'))
    reference = xyz[0][fit] if reference is None else reference
    out = np.empty_like(xyz)
    for k, frame in enumerate(xyz):
        rotation, a, b = _fit(frame[fit], reference)
        out[k] = (frame - a) @ rotation.T + b
    return out


def rmsf(xyz, fit):
    """The fluctuation of every atom about its mean position, Å (fitted on the first frame, then on the mean)."""
    first = superposed(xyz, fit)
    second = superposed(xyz, fit, first.mean(axis=0)[list(fit)])
    mean = second.mean(axis=0)
    return np.sqrt(((second - mean) ** 2).sum(axis=2).mean(axis=0))


def _label(info):
    from modules.compass.chemistry.formats import AMINO

    name = info.residue.capitalize() if info.residue.upper() in AMINO else info.residue
    return f'{info.chain + ":" if info.chain else ""}{name}{info.number}{info.insertion}'


def residue_rmsf(values, residues, symbols=None):
    """[(label, RMSF)] of the residues in their order: the Cα when the residue has one, else the mean of its atoms."""
    from modules.compass.chemistry.selection import residues as group

    out = []
    for key, atoms in group(residues).items():
        alpha = [k for k in atoms if residues[k].name.upper() == 'CA' and (symbols is None or symbols[k] == 'C')]
        value = float(values[alpha[0]]) if alpha else float(np.mean([values[k] for k in atoms]))
        out.append((_label(residues[atoms[0]]), value))
    return out


def _donors(first, symbols, bonds=None):
    """[(D, H)] — the hydrogens on N, O, S (by the bonds given, else by distance ≤ 1.25 Å in the first frame)."""
    pairs = []
    if bonds is not None:
        for i, j, _ in bonds:
            for d, h in ((i, j), (j, i)):
                if symbols[h] in ('H', 'D') and symbols[d] in ('N', 'O', 'S'):
                    pairs.append((d, h))
        return pairs
    heavy = [k for k, s in enumerate(symbols) if s in ('N', 'O', 'S')]
    hs = [k for k, s in enumerate(symbols) if s in ('H', 'D')]
    if not heavy or not hs:
        return []
    for start in range(0, len(hs), 2048):
        block = hs[start:start + 2048]
        d = np.linalg.norm(first[block][:, None, :] - first[heavy][None, :, :], axis=2)
        for row, h in enumerate(block):
            k = int(np.argmin(d[row]))
            if d[row, k] <= 1.25:
                pairs.append((heavy[k], h))
    return pairs


def hbonds(xyz, symbols, among=None, bonds=None, distance=HB_DISTANCE, angle=HB_ANGLE):
    """[(D, H, A, occupancy)] of the hydrogen bonds met in any frame, by falling occupancy; among — the atoms whose
    bonds count (a donor or an acceptor of the bond among them; all by default)."""
    chosen = None if among is None else set(among)
    donors = _donors(xyz[0], symbols, bonds)
    acceptors = [k for k, s in enumerate(symbols) if s in ('N', 'O')]
    if chosen is not None:
        donors = [(d, h) for d, h in donors if d in chosen]
        acceptors = [a for a in acceptors if a in chosen]
    if not donors or not acceptors:
        return []
    d_idx = np.array([d for d, _ in donors])
    h_idx = np.array([h for _, h in donors])
    a_idx = np.array(acceptors)
    limit = np.cos(np.radians(angle))
    counts = {}
    for frame in xyz:
        for start in range(0, len(h_idx), 1024):
            hs, ds = frame[h_idx[start:start + 1024]], frame[d_idx[start:start + 1024]]
            to_a = frame[a_idx][None, :, :] - hs[:, None, :]
            r = np.linalg.norm(to_a, axis=2)
            near = r <= distance
            if not near.any():
                continue
            to_d = ds - hs
            cos = np.einsum('ij,ikj->ik', to_d, to_a) / (np.linalg.norm(to_d, axis=1)[:, None] * np.maximum(r, 1e-9))
            hit = near & (cos <= limit) & (a_idx[None, :] != d_idx[start:start + 1024][:, None])
            for row, col in zip(*np.nonzero(hit)):
                key = (int(d_idx[start + row]), int(h_idx[start + row]), int(a_idx[col]))
                counts[key] = counts.get(key, 0) + 1
    total = len(xyz)
    return sorted(((d, h, a, n / total) for (d, h, a), n in counts.items()), key=lambda t: (-t[3], t[0], t[2]))


def _backbone(residues):
    """[(key, {'N': atom, 'CA': …, 'C': …, 'O': …, 'H': …})] of the amino acids with N, CA, C, O, in order."""
    from modules.compass.chemistry.formats import AMINO
    from modules.compass.chemistry.selection import residues as group

    out = []
    for key, atoms in group(residues).items():
        if residues[atoms[0]].residue.upper() not in AMINO:
            continue
        names = {residues[k].name.upper(): k for k in atoms}
        if all(n in names for n in ('N', 'CA', 'C', 'O')):
            h = names.get('H', names.get('HN', names.get('H1')))
            out.append((key, {'N': names['N'], 'CA': names['CA'], 'C': names['C'], 'O': names['O'], 'H': h}))
    return out


def dssp(frame, residues, backbone=None):
    """{residue key: 'H' | 'G' | 'E' | 'B' | 'T' | '-'} of one frame (N × 3)."""
    backbone = _backbone(residues) if backbone is None else backbone
    n = len(backbone)
    if n < 2:
        return {key: '-' for key, _ in backbone}
    pos = {name: np.array([frame[b[name]] for _, b in backbone]) for name in ('N', 'CA', 'C', 'O')}
    linked = np.zeros(n, dtype=bool)  # residue k is bonded to k − 1
    linked[1:] = np.linalg.norm(pos['N'][1:] - pos['C'][:-1], axis=1) < 2.0
    h = pos['N'].copy()
    for k, (_, b) in enumerate(backbone):
        if b['H'] is not None:
            h[k] = frame[b['H']]
        elif linked[k]:
            v = pos['C'][k - 1] - pos['O'][k - 1]
            h[k] = pos['N'][k] + v / np.linalg.norm(v)
    # E(i → j): C=O of i, N–H of j
    r_on = np.linalg.norm(pos['O'][:, None] - pos['N'][None], axis=2)
    r_ch = np.linalg.norm(pos['C'][:, None] - h[None], axis=2)
    r_oh = np.linalg.norm(pos['O'][:, None] - h[None], axis=2)
    r_cn = np.linalg.norm(pos['C'][:, None] - pos['N'][None], axis=2)
    with np.errstate(divide='ignore'):
        energy = DSSP_FACTOR * (1 / r_on + 1 / r_ch - 1 / r_oh - 1 / r_cn)
    close = np.linalg.norm(pos['CA'][:, None] - pos['CA'][None], axis=2) < 9.0
    has_h = np.array([b['H'] is not None or linked[k] for k, (_, b) in enumerate(backbone)])
    bond = (energy < DSSP_CUTOFF) & close & has_h[None, :]
    np.fill_diagonal(bond, False)
    for k in range(n):  # no bond to the residue next to it
        if k + 1 < n:
            bond[k, k + 1] = False
            bond[k + 1, k] = False

    def hb(i, j):
        return 0 <= i < n and 0 <= j < n and bool(bond[i, j])

    def chained(i, j):
        """Residues i … j consecutive in one chain."""
        return 0 <= i <= j < n and all(linked[i + 1:j + 1])

    letters = ['-'] * n
    turn = {m: [hb(i, i + m) and chained(i, i + m) for i in range(n)] for m in (3, 4, 5)}
    for i in range(1, n):  # α-helix
        if turn[4][i - 1] and turn[4][i]:
            for k in range(i, min(n, i + 4)):
                letters[k] = 'H'
    for i in range(1, n):  # 3₁₀ helix where no α
        if turn[3][i - 1] and turn[3][i] and all(letters[k] == '-' for k in range(i, min(n, i + 3))):
            for k in range(i, min(n, i + 3)):
                letters[k] = 'G'
    bridged = np.zeros(n, dtype=bool)
    for i in range(1, n - 1):
        for j in range(1, n - 1):
            if abs(i - j) < 3:
                continue
            parallel = (hb(i - 1, j) and hb(j, i + 1)) or (hb(j - 1, i) and hb(i, j + 1))
            anti = (hb(i, j) and hb(j, i)) or (hb(i - 1, j + 1) and hb(j - 1, i + 1))
            if parallel or anti:
                bridged[i] = bridged[j] = True
    for i in range(n):
        if bridged[i] and letters[i] == '-':
            letters[i] = 'E' if (i > 0 and bridged[i - 1]) or (i + 1 < n and bridged[i + 1]) else 'B'
    for m in (3, 4, 5):
        for i in range(n):
            if turn[m][i]:
                for k in range(i + 1, min(n, i + m)):
                    if letters[k] == '-':
                        letters[k] = 'T'
    return {key: letter for (key, _), letter in zip(backbone, letters)}


def secondary(xyz, residues):
    """(the residue keys, one string of letters per frame)."""
    backbone = _backbone(residues)
    keys = [key for key, _ in backbone]
    strings = []
    for frame in xyz:
        found = dssp(frame, residues, backbone)
        strings.append(''.join(found[k] for k in keys))
    return keys, strings


def shares(strings):
    """[(helix share (H, G), strand share (E, B))] per residue over the frames."""
    if not strings:
        return []
    n = len(strings[0])
    return [(sum(s[k] in 'HG' for s in strings) / len(strings), sum(s[k] in 'EB' for s in strings) / len(strings))
            for k in range(n)]


def pair_rmsd(xyz, fit):
    """The RMSD of every pair of frames after their superposition on the atoms fit (F × F)."""
    pts = xyz[:, list(fit), :]
    pts = pts - pts.mean(axis=1, keepdims=True)
    count = pts.shape[1]
    norms = (pts ** 2).sum(axis=(1, 2))
    out = np.zeros((len(pts), len(pts)))
    for i in range(len(pts)):
        h = np.einsum('mk,fml->fkl', pts[i], pts[i + 1:])  # covariance of i with every later frame
        s = np.linalg.svd(h, compute_uv=False)
        d = np.sign(np.linalg.det(h))
        s[:, -1] *= d
        value = np.maximum(norms[i] + norms[i + 1:] - 2 * s.sum(axis=1), 0.0) / count
        out[i, i + 1:] = out[i + 1:, i] = np.sqrt(value)
    return out


def clusters(xyz, fit, cutoff=1.5, limit=2000):
    """[(the central frame, [its frames])] by the algorithm of GROMOS, the largest first; at most limit frames (a
    longer trajectory is taken every k-th frame — the frame numbers are those of the trajectory)."""
    step = max(1, int(np.ceil(len(xyz) / limit)))
    frames = list(range(0, len(xyz), step))
    rmsd = pair_rmsd(xyz[frames], fit)
    left = set(range(len(frames)))
    out = []
    while left:
        order = sorted(left)
        near = rmsd[np.ix_(order, order)] <= cutoff
        centre = order[int(np.argmax(near.sum(axis=1)))]
        members = [k for k in order if rmsd[centre, k] <= cutoff]
        out.append((frames[centre], [frames[k] for k in members]))
        left -= set(members)
    return out
