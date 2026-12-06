"""Trajectories of molecular dynamics programs: GROMACS .gro and LAMMPS dump — frames for the steps drawer of Compass.

§1 PURPOSE
    A trajectory of GROMACS or LAMMPS (a liquid, a solvated molecule, a melt) opened as the steps of a result: played,
    measured, a frame taken out — as an optimization or the dynamics of xtb and ORCA (dynamics.py).
§2 ALGORITHM
    .gro (GROMACS manual, «File formats»): frames of a title line («t= 10.0» is the time, ps), the number of atoms, the
    atoms in fixed columns — residue number (5), residue name (5), atom name (5), atom number (5), x, y, z in nm (8.3)
    — and the box line. Residues from the columns; chains, which a .gro does not write, from the backbone (gro_chains,
    0.346.0: a peptide C–N or an O3′–P shorter than 2 Å joins two residues). The element from the atom name: an ion whose atom name is its residue name (NA, CL, K, CA,
    MG, ZN …) is that ion; otherwise the first letter of the name (OW → O, HW1 → H, CA of a residue → C, as the
    force-field names of proteins and water have them). Coordinates × 10 → Å.
    LAMMPS dump (the «atom» and «custom» styles, text): «ITEM: TIMESTEP», «ITEM: NUMBER OF ATOMS», «ITEM: BOX BOUNDS»
    (three lines; with «xy xz yz» a triclinic box), «ITEM: ATOMS» and its columns. The coordinates: x y z, xu yu zu
    (unwrapped) or xs ys zs (scaled: x = lo + s · (hi − lo), an orthogonal box); the atoms ordered by id in every frame.
    The element: the column «element» when the dump has it (dump_modify element); otherwise X (a dummy atom) and a
    note that the types are not elements.
§4 SPECIFICATION
    is_gro(text) -> bool; is_lammps(text) -> bool; read_gro_frames(text) -> [(Molecule, time ps | None, box)];
    gro_chains(residues, atoms) -> residues with chains A, B, …;
    read_lammps_frames(text) -> ([(Molecule, timestep, box)], typed: bool); box — (a, b, c) Å of an orthogonal box,
    None for a triclinic one; md_trajectory(text, kind='gro' | 'lammps') -> Trajectory (notes: frames, time, what the
    elements are; boxes — the box of every frame).
§7 TESTS tests/compass/test_formats_md.py.
§8' ROBUSTNESS
    A cut last frame (a running or stopped simulation) is left out, the frames before it are read; ValueError: no
    frame, a frame with another number of atoms than the first, scaled coordinates of a triclinic box.
"""

import re

from azimuth.core import Atom, AtomInfo, Molecule
from azimuth.i18n import tr
from modules.compass.chemistry.formats_common import _symbol
from modules.compass.chemistry.formats_outputs import Step, Trajectory

IONS = {'NA': 'Na', 'CL': 'Cl', 'K': 'K', 'CA': 'Ca', 'MG': 'Mg', 'ZN': 'Zn', 'LI': 'Li', 'CS': 'Cs', 'RB': 'Rb',
        'BR': 'Br', 'F': 'F', 'I': 'I', 'SOD': 'Na', 'CLA': 'Cl', 'POT': 'K', 'CAL': 'Ca'}
GRO_LINE = re.compile(r'^\s*\d+\s*\S+\s+\S+\s*\d+\s+-?\d')


def is_gro(text):
    lines = text.replace('\r', '').split('\n')
    try:
        n = int(lines[1].strip())
    except (IndexError, ValueError):
        return False
    return n > 0 and len(lines) >= n + 3 and len(lines[2]) >= 44


def is_lammps(text):
    return 'ITEM: TIMESTEP' in text[:2000] and 'ITEM: ATOMS' in text


def _gro_element(residue, name):
    if residue.upper() in IONS and name.upper() in (residue.upper(), IONS[residue.upper()].upper()):
        return IONS[residue.upper()]
    letters = re.sub(r'[^A-Za-z]', '', name)
    return _symbol(letters[:1] or 'X')


def _gro_residues(body):
    """The residues of the atom lines of a .gro frame (0.332.0): number (columns 1–5), name (6–10), atom (11–15); no
    chains in GROMACS; HETATM — a residue not of a protein or a nucleic acid."""
    from modules.compass.chemistry.formats import AMINO, NUCLEIC

    out = []
    for line in body:
        residue = line[5:10].strip()
        try:
            number = int(line[0:5])
        except ValueError:
            number = 0
        out.append(AtomInfo(line[10:15].strip(), residue, '', number, '',
                            residue.upper() not in AMINO and residue.upper() not in NUCLEIC))
    return tuple(out)


CHAIN_NAMES = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
LINK = 2.0  # Å: a peptide C–N or a phosphodiester O3′–P of one chain is shorter


def gro_chains(residues, atoms):
    """The chains a .gro file does not write (0.346.0): a chain is a run of residues of a protein (atoms N, CA, C) or
    a nucleic acid (P or C4′ with O3′ or C1′; ′ or * in the names) whose backbone joins the one before — C of the last
    to N of this one, or O3′ of the last to P of this one, shorter than LINK Å; A, B, … in the order of the file. Such
    residues are not HETATM whatever their names (NALA, CALA of AMBER); water, ions and ligands keep chain ''."""
    from dataclasses import replace

    groups = []
    for k, info in enumerate(residues):
        if info is None:
            groups.append((None, [k]))
            continue
        key = (info.number, info.residue)
        if groups and groups[-1][0] == key:
            groups[-1][1].append(k)
        else:
            groups.append((key, [k]))
    out = list(residues)
    chain, before = -1, None  # before: (kind, {name: atom}) of the last residue of a chain

    def near(i, j):
        a, b = atoms[i], atoms[j]
        return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2) ** 0.5 < LINK

    for key, members in groups:
        names = {residues[k].name.upper().replace('*', "'"): k for k in members if residues[k] is not None}
        kind = ('amino' if {'N', 'CA', 'C'} <= set(names) else
                'nucleic' if 'P' in names or ("C4'" in names and ("O3'" in names or "C1'" in names)) else None)
        if key is None or kind is None:
            before = None
            continue
        joined = (before is not None and before[0] == kind and (
            (kind == 'amino' and 'C' in before[1] and near(before[1]['C'], names['N'])) or
            (kind == 'nucleic' and "O3'" in before[1] and 'P' in names and near(before[1]["O3'"], names['P']))))
        if not joined:
            chain += 1
        name = CHAIN_NAMES[chain % len(CHAIN_NAMES)]
        for k in members:
            out[k] = replace(residues[k], chain=name, hetero=False)
        before = (kind, names)
    return tuple(out)


def read_gro_frames(text):
    lines = text.replace('\r', '').split('\n')
    frames, k = [], 0
    residues = None
    while k + 1 < len(lines) and lines[k].strip():
        title = lines[k].strip()
        try:
            n = int(lines[k + 1].strip())
            body = lines[k + 2:k + 2 + n]
            if len(body) < n or k + 2 + n >= len(lines) or not lines[k + 2 + n].strip():
                raise ValueError('cut')
            atoms = tuple(Atom(_gro_element(line[5:10].strip(), line[10:15].strip()),
                               *(10 * float(line[20 + 8 * c:28 + 8 * c]) for c in range(3))) for line in body)
        except (ValueError, IndexError):
            if frames:  # a cut last frame
                break
            raise ValueError(tr('Файл .gro не читается: строки атомов не в столбцах GROMACS.')) from None
        if frames and len(atoms) != len(frames[0][0].atoms):
            raise ValueError(tr('Кадры траектории с разным числом атомов: {} и {}.').format(
                len(frames[0][0].atoms), len(atoms)))
        time = re.search(r't=\s*(-?[\d.]+(?:[eE][-+]?\d+)?)', title)
        sides = [float(x) for x in lines[k + 2 + n].split()]
        box = tuple(10 * x for x in sides[:3]) if len(sides) == 3 or (len(sides) == 9 and not any(sides[3:])) else None
        if residues is None:
            residues = gro_chains(_gro_residues(body), atoms)  # the same atoms in every frame; 0.346.0: chains
        frames.append((Molecule(title, atoms, None, residues), float(time.group(1)) if time else None, box))
        k += n + 3
    if not frames:
        raise ValueError(tr('В файле нет атомов.'))
    return frames


def read_lammps_frames(text):
    blocks = re.split(r'^ITEM: TIMESTEP\s*$', text.replace('\r', ''), flags=re.M)[1:]
    frames, typed = [], True
    for block in blocks:
        try:
            lines = block.strip('\n').split('\n')
            step = int(lines[0].split()[0])
            n = int(lines[lines.index('ITEM: NUMBER OF ATOMS') + 1].split()[0])
            b = next(i for i, line in enumerate(lines) if line.startswith('ITEM: BOX BOUNDS'))
            triclinic = 'xy' in lines[b]
            bounds = [[float(x) for x in lines[b + 1 + c].split()[:2]] for c in range(3)]
            a = next(i for i, line in enumerate(lines) if line.startswith('ITEM: ATOMS'))
            columns = lines[a].split()[2:]
            rows = [line.split() for line in lines[a + 1:a + 1 + n]]
            if len(rows) < n or any(len(r) < len(columns) for r in rows):
                raise ValueError('cut')
        except (ValueError, IndexError, StopIteration):
            if frames:
                break
            raise ValueError(tr('Дамп LAMMPS не читается: нет строк ITEM или атомов меньше, чем сказано.')) from None
        for names, scaled in ((('x', 'y', 'z'), False), (('xu', 'yu', 'zu'), False), (('xs', 'ys', 'zs'), True)):
            if all(c in columns for c in names):
                break
        else:
            raise ValueError(tr('В дампе LAMMPS нет координат x y z (или xu, xs).'))
        if scaled and triclinic:
            raise ValueError(tr('Масштабированные координаты наклонной ячейки LAMMPS не поддерживаются — запишите '
                                'дамп с x y z.'))
        at = [columns.index(c) for c in names]
        ident = columns.index('id') if 'id' in columns else None
        element = columns.index('element') if 'element' in columns else None
        typed = typed and element is not None
        rows.sort(key=lambda r: int(r[ident]) if ident is not None else 0)
        atoms = []
        for r in rows:
            xyz = [float(r[i]) for i in at]
            if scaled:
                xyz = [lo + s * (hi - lo) for s, (lo, hi) in zip(xyz, bounds)]
            atoms.append(Atom(_symbol(r[element]) if element is not None else 'X', *xyz))
        if frames and len(atoms) != len(frames[0][0].atoms):
            raise ValueError(tr('Кадры траектории с разным числом атомов: {} и {}.').format(
                len(frames[0][0].atoms), len(atoms)))
        box = None if triclinic else tuple(hi - lo for lo, hi in bounds)
        frames.append((Molecule(f'LAMMPS step {step}', tuple(atoms), None), step, box))
    if not frames:
        raise ValueError(tr('В файле нет атомов.'))
    return frames, typed


def md_trajectory(text, kind):
    if kind == 'gro':
        frames = read_gro_frames(text)
        times = [t for _, t, _ in frames if t is not None]
        note = tr('GROMACS: {} кадров, {} атомов').format(len(frames), len(frames[0][0].atoms))
        if len(times) > 1:
            note += tr(', время {}–{} пс').format(f'{times[0]:g}', f'{times[-1]:g}')
        name = 'GROMACS'
    else:
        frames, typed = read_lammps_frames(text)
        note = tr('LAMMPS: {} кадров, {} атомов, шаги {}–{}').format(
            len(frames), len(frames[0][0].atoms), frames[0][1], frames[-1][1])
        if not typed:
            note += '. ' + tr('В дампе нет столбца element — атомы показаны как X (типы LAMMPS не элементы); '
                              'добавьте в скрипт «dump_modify … element …».')
        name = 'LAMMPS'
    steps = tuple(Step(k + 1, None, m) for k, (m, _, _) in enumerate(frames))
    made = Trajectory(steps, frames[0][0], frames[-1][0], name, [note + '.'])
    made.boxes = tuple(box for _, _, box in frames)
    made.times = tuple(t for _, t, _ in frames)  # ps of GROMACS, the timestep number of LAMMPS
    made.time_unit = tr('пс') if kind == 'gro' else tr('шаг')
    return made
