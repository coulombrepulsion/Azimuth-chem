"""Docking of a ligand into a protein by AutoDock Vina: the PDBQT files of both, the box, the run, the poses back.

§1 THEORY
    AutoDock Vina (Trott & Olson, J. Comput. Chem. 31, 455 (2010); Eberhardt et al., J. Chem. Inf. Model. 61, 3891
    (2021), Vina 1.2) searches the position, orientation and torsions of the ligand in a box of the rigid receptor
    (Monte Carlo with local BFGS steps) to the lowest of its empirical score — steric terms, hydrophobic contacts and
    hydrogen bonds between atoms typed by element, aromaticity, donor and acceptor (X-Score types); the score is told
    as an affinity, kcal/mol. The charges of the PDBQT file are not used by the scoring function of Vina (they are by
    AutoDock 4), so they are written as zero. Non-polar hydrogens are merged into their carbons (united atoms); polar
    ones stay as HD — they make their N and O donors. A pose is not a free energy of binding: the error of the score
    is about 2 kcal/mol, and the best pose agrees with the crystal (RMSD < 2 Å) for some three of four complexes in
    the published tests.
§2 ALGORITHM
    The types (ad_type): C, A (aromatic carbon: in an aromatic ring of 5 or 6, nmr_predict._Graph), N, NA (an
    acceptor nitrogen: without H, not of an amide or an aniline, or an amine), OA, SA, HD, F, Cl, Br, I, P, and the
    metal ions Mg, Ca, Mn, Fe, Zn. Receptor: the amino acids and the metal ions (water, ligands left out), one ATOM
    line each. Ligand: the rotatable bonds — single, not in a ring, with two heavy neighbours at least on each side,
    not the C–N of an amide; the rigid parts left between them; the largest is the ROOT, the others BRANCH … ENDBRANCH
    in a tree; TORSDOF. The box: the centre of the atoms chosen (a ligand of the PDB, a selection) and their extent +
    2·margin (≥ 12 Å a side … ≤ 40). run(): vina_dock.py with the Python of the Vina installed (install_tools.
    vina_python), the poses PDBQT read back: the heavy atoms and polar H from the file, the non-polar H brought along
    by the turn and shift of the heavy atoms around their carbon (Kabsch on the carbon and its neighbours).
§4 SPECIFICATION
    ad_type(graph, atom) -> str; receptor_pdbqt(molecule) -> (text, [atom]); ligand_pdbqt(molecule) -> (text, [atom],
    torsions); box(points, margin=5.0) -> (centre, size); parse_poses(text) -> [(affinity, [[x, y, z]])];
    poses(molecule, kept, text) -> [(affinity, Molecule)]; run(python, receptor, ligand, centre, size, exhaustiveness=8,
    poses=9, seed=1, cpu=4, timeout=3600) -> [(affinity, Molecule)]. ValueError with the reason.
§7 TESTS tests/compass/test_docking.py — the types of a protein and a ligand, the torsion tree of ibuprofen-like
    chains, the PDBQT columns, the poses read back (a fake Vina).
"""

import json
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np

from azimuth.i18n import tr

SCRIPT = Path(__file__).with_name('vina_dock.py')
METALS = {'Mg', 'Ca', 'Mn', 'Fe', 'Zn'}
PLAIN = {'F', 'Cl', 'Br', 'I', 'P'}
MAX_TORSIONS = 32  # Vina handles more, but the search gets poor


def _graph(molecule):
    from modules.compass.chemistry.editing import perceived_orders
    from modules.compass.chemistry.nmr_predict import _Graph

    bonds = perceived_orders(molecule)
    return _Graph([a.symbol for a in molecule.atoms], [(i, j) for i, j, _ in bonds], [o for _, _, o in bonds])


def _amide_like(g, n):
    """N bound to a C=O, C=S, C=N or to an aromatic ring (its lone pair in conjugation)."""
    for j in g.heavy(n):
        if g.s[j] == 'C' and (any(o >= 1.5 for _, o in g.multiple(j, 'O')) or g.multiple(j, 'S') or g.multiple(j, 'N')):
            return True
        if g.aromatic(j) and not g.aromatic(n):
            return True
    return False


def ad_type(g, k):
    s = g.s[k]
    if s == 'C':
        return 'A' if g.aromatic(k) else 'C'
    if s == 'N':
        if len(g.near[k]) > 3 and not g.multiple(k):
            return 'N'  # an ammonium: no lone pair
        if g.aromatic(k):
            return 'N' if g.hydrogens(k) or len(g.heavy(k)) == 3 else 'NA'  # pyrrole, N-substituted: no acceptor
        if _amide_like(g, k):
            return 'N'  # amides (their C–N read as 1.5 from the lengths too), anilines, guanidines
        if g.multiple(k):
            return 'N' if sum(1 for j in g.near[k] if g.s[j] == 'O') >= 2 else 'NA'  # nitro; imine, nitrile
        return 'NA'  # amines accept
    if s == 'O':
        return 'OA'
    if s == 'S':
        return 'SA'
    if s == 'H':
        return 'HD' if any(g.s[j] in ('N', 'O', 'S') for j in g.near[k]) else 'H'
    if s in PLAIN or s in METALS:
        return s
    raise ValueError(tr('Атом {} не знаком Vina — в докинге нельзя.').format(s))


def _line(serial, name, residue, chain, number, xyz, kind, hetero=False):
    record = 'HETATM' if hetero else 'ATOM  '
    name = name if len(name) == 4 else ' ' + name
    return (f'{record}{serial:5d} {name:<4s} {residue:>3s} {chain[:1] or "A"}{number:4d}    '
            f'{xyz[0]:8.3f}{xyz[1]:8.3f}{xyz[2]:8.3f}  1.00  0.00    {0.0:+6.3f} {kind:<2s}')


def receptor_pdbqt(molecule):
    """The rigid receptor: (text, [atoms written, in order]) — amino acids (polar H kept) and metal ions."""
    from modules.compass.chemistry.protein_align import ONE

    info = molecule.residues
    if not info:
        raise ValueError(tr('В белке нет остатков (он не из PDB) — приёмником для докинга он быть не может.'))
    g = _graph(molecule)
    rows, kept = [], []
    for k, a in enumerate(molecule.atoms):
        r = info[k]
        if r is None:
            continue
        protein = r.residue.upper() in ONE
        if not protein and not (a.symbol in METALS and len(g.heavy(k)) == 0):
            continue
        kind = ad_type(g, k)
        if kind == 'H':
            continue
        kept.append(k)
        rows.append(_line(len(kept), r.name[:4] or a.symbol, r.residue[:3], r.chain, r.number, a.position, kind,
                          hetero=not protein))
    if not any(molecule.atoms[k].symbol == 'C' for k in kept):
        raise ValueError(tr('В структуре нет аминокислот.'))
    return '\n'.join(rows) + '\n', kept


def rotatable(g):
    """The rotatable bonds (i, j) of the ligand."""
    rings = _ring_bonds(g)
    out = []
    for (i, j), o in g.order.items():
        if o > 1.01 or (i, j) in rings or 'H' in (g.s[i], g.s[j]):
            continue
        if len(g.heavy(i)) < 2 or len(g.heavy(j)) < 2:
            continue
        if any(g.s[a] == 'N' and g.s[b] == 'C' and any(x > 1.5 for _, x in g.multiple(b, 'O'))
               for a, b in ((i, j), (j, i))):
            continue  # an amide C–N stays planar
        out.append((i, j))
    return out


def _ring_bonds(g):
    """The bonds in rings: a bond is in a ring when its atoms stay joined without it."""
    out = set()
    for (i, j) in g.order:
        seen, stack = {i}, [i]
        while stack:
            x = stack.pop()
            for y in g.near[x]:
                if (min(x, y), max(x, y)) == (i, j) or y in seen:
                    continue
                seen.add(y)
                stack.append(y)
        if j in seen:
            out.add((i, j))
    return out


def ligand_pdbqt(molecule, name='LIG'):
    """(text, [atoms written, in order], number of torsions) — the torsion tree of §2."""
    g = _graph(molecule)
    kinds = {k: ad_type(g, k) for k in range(g.n)}
    keep = [k for k in range(g.n) if kinds[k] != 'H']
    cut = set(rotatable(g))
    if len(cut) > MAX_TORSIONS:
        raise ValueError(tr('У лиганда {} вращаемых связей — больше {}: Vina с ним не справится.').format(len(cut),
                                                                                                     MAX_TORSIONS))
    part = {}
    for k in keep:
        if k in part:
            continue
        stack, part[k] = [k], k
        while stack:
            x = stack.pop()
            for y in g.near[x]:
                if y in part or kinds[y] == 'H' or (min(x, y), max(x, y)) in cut:
                    continue
                part[y] = k
                stack.append(y)
    members = {}
    for k in keep:
        members.setdefault(part[k], []).append(k)
    root = max(members, key=lambda p: (len(members[p]), -p))
    rows, written, serial = ['ROOT'], [], {}

    def put(atoms):
        for k in atoms:
            written.append(k)
            serial[k] = len(written)
            a = molecule.atoms[k]
            rows.append(_line(len(written), (a.symbol + str(len(written)))[:4], name, 'A', 1, a.position, kinds[k],
                              hetero=True))

    put(members[root])
    rows.append('ENDROOT')
    done = {root}

    def branch(p):
        for i, j in sorted(cut):
            for a, b in ((i, j), (j, i)):
                if part[a] == p and part[b] not in done:
                    child = part[b]
                    done.add(child)
                    first = len(written) + 1
                    rows.append(f'BRANCH {serial[a]:3d} {first:3d}')
                    put([b] + [k for k in members[child] if k != b])
                    branch(child)
                    rows.append(f'ENDBRANCH {serial[a]:3d} {first:3d}')

    branch(root)
    if len(done) != len(members):
        raise ValueError(tr('Лиганд — несколько несвязанных частей: оставьте одну молекулу.'))
    rows.append(f'TORSDOF {len(cut)}')
    return '\n'.join(rows) + '\n', written, len(cut)


def box(points, margin=5.0):
    """(centre, size) of a box around the points: their extent + 2·margin, 12–40 Å a side."""
    p = np.asarray(points, float).reshape(-1, 3)
    if not len(p):
        raise ValueError(tr('Не задано, где искать: нет атомов для области докинга.'))
    low, high = p.min(0), p.max(0)
    size = np.clip(high - low + 2 * margin, 12.0, 40.0)
    return tuple(float(v) for v in (low + high) / 2), tuple(float(v) for v in size)


def parse_poses(text):
    """[(affinity kcal/mol, [[x, y, z] of the atoms in order])] of an output PDBQT of Vina."""
    out, current, energy = [], None, None
    for line in text.splitlines():
        if line.startswith('MODEL'):
            current, energy = [], None
        elif line.startswith('REMARK VINA RESULT:'):
            energy = float(line.split()[3])
        elif line.startswith(('ATOM', 'HETATM')) and current is not None:
            current.append([float(line[30:38]), float(line[38:46]), float(line[46:54])])
        elif line.startswith('ENDMDL') and current is not None:
            out.append((energy, current))
            current = None
    return out


def _kabsch(p, q):
    a, b = p.mean(0), q.mean(0)
    if len(p) < 3:
        return np.eye(3), b - a
    u, _, vt = np.linalg.svd((p - a).T @ (q - b))
    d = np.sign(np.linalg.det(vt.T @ u.T))
    r = vt.T @ np.diag([1.0, 1.0, d]) @ u.T
    return r, b - a @ r.T


def poses(molecule, kept, text):
    """[(affinity, the ligand in that pose)] — the atoms of the file back on their places; the non-polar H moved with
    the carbon they sit on and its neighbours."""
    g = _graph(molecule)
    old = np.array([a.position for a in molecule.atoms], float)
    out = []
    for energy, xyz in parse_poses(text):
        if len(xyz) != len(kept):
            raise ValueError(tr('Vina вернула позу из {} атомов, а лиганд — из {}.').format(len(xyz), len(kept)))
        new = old.copy()
        new[kept] = xyz
        placed = set(kept)
        for k in range(g.n):
            if k in placed:
                continue
            base = next((j for j in g.near[k] if j in placed), None)
            if base is None:
                continue
            frame = [base] + [j for j in g.near[base] if j in placed]
            rotation, shift = _kabsch(old[frame], new[frame])
            new[k] = old[k] @ rotation.T + shift
        atoms = tuple(replace(a, x=float(p[0]), y=float(p[1]), z=float(p[2])) for a, p in zip(molecule.atoms, new))
        out.append((energy, replace(molecule, atoms=atoms)))
    return out


def run(python, receptor, ligand, centre, size, exhaustiveness=8, count=9, seed=1, cpu=4, timeout=3600):
    """The docking of the ligand (Molecule) into the receptor (Molecule) -> ([(affinity, ligand pose)], receptor
    PDBQT text, ligand PDBQT text)."""
    if not SCRIPT.is_file():
        raise ValueError(tr('Нет файла vina_dock.py рядом с программой — переустановите Азимут.'))
    receptor_text, _ = receptor_pdbqt(receptor)
    ligand_text, kept, _ = ligand_pdbqt(ligand)
    with tempfile.TemporaryDirectory(prefix='azimuth-vina-') as folder:
        folder = Path(folder)
        (folder / 'receptor.pdbqt').write_text(receptor_text, encoding='utf-8')
        (folder / 'ligand.pdbqt').write_text(ligand_text, encoding='utf-8')
        task = {'receptor': str(folder / 'receptor.pdbqt'), 'ligand': str(folder / 'ligand.pdbqt'),
                'out': str(folder / 'poses.pdbqt'), 'centre': list(centre), 'size': list(size),
                'exhaustiveness': int(exhaustiveness), 'poses': int(count), 'seed': int(seed), 'cpu': int(cpu)}
        (folder / 'task.json').write_text(json.dumps(task), encoding='utf-8')
        try:
            done = subprocess.run([str(python), '-I', str(SCRIPT), str(folder / 'task.json')], capture_output=True,
                                  text=True, encoding='utf-8', errors='replace', timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ValueError(tr('Vina не закончила за {} с.').format(timeout)) from None
        except OSError as exc:
            raise ValueError(tr('Vina не запустилась: ') + str(exc)) from None
        said = [line[6:].strip() for line in done.stdout.splitlines() if line.startswith('error:')]
        target = folder / 'poses.pdbqt'
        if done.returncode != 0 or said or not target.is_file():
            why = said[0] if said else ((done.stderr.strip().splitlines() or [''])[-1])
            raise ValueError(tr('Докинг не удался: ') + (why or tr('код {}').format(done.returncode)))
        found = poses(ligand, kept, target.read_text(encoding='utf-8', errors='replace'))
    if not found:
        raise ValueError(tr('Vina не нашла ни одной позы в этой области.'))
    return found, receptor_text, ligand_text
