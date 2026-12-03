"""Trajectories in DCD — the binary frames of CHARMM, NAMD, OpenMM, LAMMPS (dump dcd) and VMD — for the steps drawer of
Compass, the atoms named by a PSF, PDB or GRO file of the same system.

§1 PURPOSE
    DCD is the trajectory most programs of classical dynamics write (Chemcraft and Avogadro open it); it holds only
    coordinates — the elements come from the structure file the simulation started from, as VMD asks for it.
§2 ALGORITHM
    Fortran records (a length before and after each; 4 bytes, either byte order, found by the first length — 84):
    the header «CORD» with twenty integers — the number of frames (0), the first step (1), the steps between frames (2),
    the fixed atoms (8; only 0 is read), the time step (9, a float of 4 bytes: AKMA units of 48.88821 fs), a unit cell
    in every frame (10, CHARMM format: the 20th integer is not 0), four dimensions (11); the title lines; the number of
    atoms. Each frame: the cell (six doubles a, γ, b, β, α, c — the angles as degrees or, in newer NAMD, cosines), then
    x, y, z (floats of 4 bytes, Å), then w with four dimensions (skipped). The frames written are counted by the size
    of the file (the header of a running simulation may say 0); a cut last frame is left out.
    The atoms: a PSF, PDB or GRO file next to the DCD — of the same name first, else the only one with the same number
    of atoms; its elements and the frames of the DCD as positions. A PSF (CHARMM, NAMD: «!NATOM» and a line per atom —
    number, segment, residue number, residue name, atom name, type, charge, mass) names no element: it is the element
    of the first letter of the name when the mass is its weight or up to three H more (a united atom CH₂, 14.03, is C,
    not N), else the element of the nearest standard atomic weight within 0.6 u (ions: SOD 22.99 is Na).
§4 SPECIFICATION
    read_dcd(data: bytes) -> Dcd(natoms, frames: [((x, y, z) …)], cells: [(a, b, c, α, β, γ) | None], first, every,
    dt_fs | None, title); topology_for(path, natoms=None) -> Path | None; read_psf(text) -> [element, …]; dcd_trajectory(path) -> Trajectory (the boxes and times
    as formats_md.md_trajectory: boxes (a, b, c) of a rectangular cell, else None; times in ps when the time step
    is known, else the step numbers).
§7 TESTS tests/compass/test_formats_dcd.py.
§8' ROBUSTNESS / ERRORS
    ValueError: not a DCD, fixed atoms, no frame, no file of the atoms next to it, a file of the atoms with another
    number of atoms, a PSF without its atoms.
"""

import struct
from dataclasses import dataclass
from math import acos, degrees
from pathlib import Path

from azimuth.i18n import tr

AKMA_FS = 48.88821  # fs in one AKMA unit of time (CHARMM, NAMD)


@dataclass(frozen=True)
class Dcd:
    natoms: int
    frames: tuple  # per frame: ((x, y, z), …) Å
    cells: tuple  # per frame: (a, b, c, α, β, γ) or None
    first: int
    every: int
    dt_fs: float  # None when not known
    title: str


def _records(data):
    """The byte order and the size of the length markers from the first record (84 bytes long)."""
    for order in ('<', '>'):
        if len(data) >= 92 and struct.unpack(order + 'i', data[:4])[0] == 84 and data[4:8] == b'CORD':
            return order
    raise ValueError(tr('Это не файл DCD (нет заголовка CORD).'))


def read_dcd(data):
    order = _records(data)
    at = 0

    def record():
        nonlocal at
        if at + 4 > len(data):
            raise EOFError
        size = struct.unpack(order + 'i', data[at:at + 4])[0]
        end = at + 4 + size
        if size < 0 or end + 4 > len(data) or struct.unpack(order + 'i', data[end:end + 4])[0] != size:
            raise EOFError
        body = data[at + 4:end]
        at = end + 4
        return body

    try:
        head = record()
    except EOFError:
        raise ValueError(tr('Это не файл DCD (нет заголовка CORD).')) from None
    control = struct.unpack(order + '20i', head[4:84])
    charmm = control[19] != 0
    has_cell = charmm and control[10] != 0
    four = charmm and control[11] != 0
    if control[8]:
        raise ValueError(tr('DCD с неподвижными атомами (NAMNF) не читается.'))
    dt = struct.unpack(order + 'f', head[40:44])[0] if charmm else struct.unpack(order + 'd', head[40:48])[0]
    try:
        titles = record()
        lines = struct.unpack(order + 'i', titles[:4])[0]
        title = ' '.join(titles[4 + 80 * k:4 + 80 * (k + 1)].decode('latin-1').strip() for k in range(max(0, lines)))
        natoms = struct.unpack(order + 'i', record()[:4])[0]
    except (EOFError, struct.error):
        raise ValueError(tr('Файл DCD обрезан в заголовке.')) from None
    if natoms <= 0:
        raise ValueError(tr('В DCD нет атомов.'))
    frames, cells = [], []
    while at < len(data):
        start = at
        try:
            cell = None
            if has_cell:
                a, g, b, be, al, c = struct.unpack(order + '6d', record())
                angles = (al, be, g)
                if all(-1.0 <= x <= 1.0 for x in angles):  # cosines (NAMD 2.5 and later)
                    angles = tuple(degrees(acos(x)) for x in angles)
                cell = (a, b, c) + tuple(angles)
            axes = [struct.unpack(order + f'{natoms}f', record()) for _ in range(3)]
            if four:
                record()
        except (EOFError, struct.error):
            at = start  # a cut last frame
            break
        frames.append(tuple(zip(*axes)))
        cells.append(cell)
    if not frames:
        raise ValueError(tr('В DCD нет ни одного кадра.'))
    dt_fs = dt * AKMA_FS if charmm and dt > 0 else None
    return Dcd(natoms, tuple(frames), tuple(cells), control[1], max(1, control[2]), dt_fs, title)


def topology_for(path, natoms=None):
    """The PDB or GRO next to the DCD that names its atoms: of the same name, else the only one with natoms atoms."""
    path = Path(path)
    for suffix in ('.psf', '.pdb', '.gro', '.PSF', '.PDB', '.GRO'):
        twin = path.with_suffix(suffix)
        if twin.is_file():
            return twin
    if natoms is None:
        return None
    fitting = []
    for other in sorted(path.parent.iterdir()):
        if other.suffix.lower() in ('.psf', '.pdb', '.gro') and other.is_file():
            try:
                if len(_atoms(other)) == natoms:
                    fitting.append(other)
            except (OSError, ValueError):
                continue
    return fitting[0] if len(fitting) == 1 else None


def _atoms(path):
    """The elements of the atoms of a PSF, PDB or GRO file, in order."""
    from modules.compass.chemistry import formats, formats_md

    text = formats.read_text(path)
    suffix = Path(path).suffix.lower()
    if suffix == '.psf':
        return read_psf(text)
    if suffix == '.gro':
        return [a.symbol for a in formats_md.read_gro_frames(text)[0][0].atoms]
    return [a.symbol for a in formats.read_pdb(text).atoms]


def _by_mass(mass, name):
    """The element of an atom of a PSF: that of the first letter of its name when the mass is its weight or a little
    more (a united atom: CH₂ is 14.03, C with two H; O of water 15.999), else the element of the nearest weight within
    0.6 u (ions named SOD, CLA, CAL…), else the letter of the name."""
    from modules.compass.chemistry.formats_common import _symbol
    from modules.compass.chemistry.structure_tools import AVERAGE

    try:
        named = _symbol(name[:1])
    except (ValueError, KeyError):
        named = None
    if named in AVERAGE and mass > 0 and -0.6 <= mass - AVERAGE[named] < 3.1:
        return named
    if mass > 0:
        best = min(AVERAGE, key=lambda e: abs(AVERAGE[e] - mass))
        if abs(AVERAGE[best] - mass) <= 0.6:
            return best
    return named or 'X'


def read_psf(text):
    """The elements of the atoms of a PSF (§2)."""
    lines = text.replace('\r', '').split('\n')
    start = next((k for k, line in enumerate(lines) if '!NATOM' in line), None)
    if start is None:
        raise ValueError(tr('В файле PSF нет раздела !NATOM.'))
    n = int(lines[start].split()[0])
    out = []
    for line in lines[start + 1:start + 1 + n]:
        parts = line.split()
        if len(parts) < 8:
            raise ValueError(tr('В файле PSF меньше атомов, чем в !NATOM.'))
        out.append(_by_mass(float(parts[7]), parts[4]))
    if len(out) != n:
        raise ValueError(tr('В файле PSF меньше атомов, чем в !NATOM.'))
    return out


def dcd_trajectory(path):
    from azimuth.core import Atom, Molecule
    from modules.compass.chemistry.formats_outputs import Step, Trajectory

    path = Path(path)
    dcd = read_dcd(path.read_bytes())
    named = topology_for(path, dcd.natoms)
    if named is None:
        raise ValueError(tr('В DCD нет элементов: положите рядом PSF, PDB или GRO той же системы (с тем же именем, '
                            'что у DCD) — из него берутся атомы.'))
    symbols = _atoms(named)
    if len(symbols) != dcd.natoms:
        raise ValueError(tr('В {} {} атомов, в DCD — {}.').format(named.name, len(symbols), dcd.natoms))
    molecules = [Molecule(path.stem, tuple(Atom(s, *xyz) for s, xyz in zip(symbols, frame)), None)
                 for frame in dcd.frames]
    steps = tuple(Step(k + 1, None, m) for k, m in enumerate(molecules))
    note = tr('DCD: {} кадров, {} атомов, атомы — из {}').format(len(molecules), dcd.natoms, named.name)
    numbers = [dcd.first + k * dcd.every for k in range(len(molecules))]
    if dcd.dt_fs:
        times = tuple(n * dcd.dt_fs / 1000.0 for n in numbers)
        note += tr(', время {}–{} пс').format(f'{times[0]:g}', f'{times[-1]:g}')
    else:
        times = tuple(numbers)
    made = Trajectory(steps, molecules[0], molecules[-1], 'DCD', [note + '.'])
    made.boxes = tuple((c[0], c[1], c[2]) if c is not None and all(abs(x - 90.0) < 1e-3 for x in c[3:]) else None
                       for c in dcd.cells)
    made.times = times
    made.time_unit = tr('пс') if dcd.dt_fs else tr('шаг')
    return made
