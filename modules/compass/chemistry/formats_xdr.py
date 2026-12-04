"""Trajectories of GROMACS in XTC (compressed) and TRR (full precision) for the steps drawer of Compass, the atoms named
by a GRO or PDB file of the same system.

§1 PURPOSE
    The roadmap, «Чего нет по сравнению с Chemcraft и Avogadro», 3: «XTC и TRR GROMACS — нет». GROMACS writes its
    trajectories as XTC (coordinates rounded to a precision, 0.001 nm by default, packed — the usual output) and TRR
    (coordinates, velocities and forces as they are); both hold no elements — those come from the .gro or .pdb the run
    started from, as for DCD (formats_dcd.topology_for).
§2 ALGORITHM
    XDR: big-endian integers and floats of 4 bytes (doubles of 8 in a TRR of double precision).
    XTC frame (the xdrfile library of GROMACS, xdr3dfcoord): magic 1995, number of atoms, step, time (ps), the box
    (3×3, nm), the number of atoms again; with nine atoms or fewer — the coordinates as floats; else the precision p,
    the smallest and the largest integer coordinate (3 + 3 integers), the index of the small size, the length of the
    packed bytes and the bytes (padded to 4). The bit stream is read from the high bit of each byte. Each atom: its
    integer coordinates in one number of ∏(max − min + 1) (sizeofints bits; or each in its own bits when a range is
    above 2²⁴), plus min; a flag; with it 5 bits — a run of following atoms and a change of the small size (without it
    the run of the atom before is repeated, the size kept); the atoms
    of the run as small differences from the previous atom (sizes magicints[small], centred on magicints[small]/2);
    the first atom of a run is written after the second (waters: O after H — interchanged back here). Coordinates are
    the integers / p (nm).
    TRR frame (trnio): magic 1993, the version string «GMX_trn_file», the sizes of the input record, energies, box,
    virial, pressure, topology, symmetry, coordinates, velocities, forces (bytes), the number of atoms, step, number
    of energies, time and λ (floats or doubles: the box of 9 values in 36 or 72 bytes, or the coordinates in natoms·12
    or ·24), then the box, virial, pressure, x, v, f that are present.
§4 SPECIFICATION
    Frame(step, time (ps), box ((3×3) nm) | None, coordinates ((x, y, z) … nm)); read_xtc(data: bytes) -> [Frame];
    read_trr(data: bytes) -> [Frame]; xdr_trajectory(path) -> Trajectory (Å; boxes (a, b, c) of a rectangular box, else
    None; times in ps). MAGICINTS — the sizes of the small differences of xdrfile.
§7 TESTS tests/compass/test_formats_xdr.py — a water box of GROMACS 2024 (its own spc216.gro, ten MD steps written as
    XTC and TRR by gmx mdrun, tests/data/gromacs).
§8' ROBUSTNESS / ERRORS
    ValueError: not an XTC or TRR (magic), a cut frame (the frames before it are kept), no GRO/PDB of the atoms beside,
    another number of atoms.
"""

import struct
from dataclasses import dataclass
from pathlib import Path

from azimuth.i18n import tr

MAGICINTS = (0, 0, 0, 0, 0, 0, 0, 0, 0, 8, 10, 12, 16, 20, 25, 32, 40, 50, 64, 80, 101, 128, 161, 203, 256, 322, 406,
             512, 645, 812, 1024, 1290, 1625, 2048, 2580, 3250, 4096, 5060, 6501, 8192, 10321, 13003, 16384, 20642,
             26007, 32768, 41285, 52015, 65536, 82570, 104031, 131072, 165140, 208063, 262144, 330280, 416127, 524287,
             660561, 832255, 1048576, 1321122, 1664510, 2097152, 2642245, 3329021, 4194304, 5284491, 6658042, 8388607,
             10568983, 13316085, 16777216)
FIRSTIDX = 9
XTC_MAGIC = 1995
TRR_MAGIC = 1993


@dataclass(frozen=True)
class Frame:
    step: int
    time: float
    box: tuple
    coordinates: tuple


class _Bits:
    """The packed bytes of an XTC frame read as a stream of bits, the high bit of each byte first."""

    def __init__(self, data):
        self.data = data
        self.position = 0

    def take(self, count):
        if count <= 0:
            return 0
        start, end = self.position, self.position + count
        first, last = start >> 3, (end + 7) >> 3
        if last > len(self.data):
            raise ValueError(tr('Кадр XTC обрезан.'))
        chunk = int.from_bytes(self.data[first:last], 'big')
        self.position = end
        return (chunk >> ((last << 3) - end)) & ((1 << count) - 1)

    def ints(self, bits, sizes):
        """Three integers packed in one number of `bits` bits (receiveints): its bytes come lowest first."""
        value, shift = 0, 0
        while bits > 8:
            value |= self.take(8) << shift
            shift += 8
            bits -= 8
        if bits > 0:
            value |= self.take(bits) << shift
        third = value % sizes[2]
        value //= sizes[2]
        second = value % sizes[1]
        return [value // sizes[1], second, third]


def _sizeofint(size):
    return size.bit_length()


class _Reader:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def left(self):
        return len(self.data) - self.offset

    def raw(self, count):
        if self.offset + count > len(self.data):
            raise EOFError
        chunk = self.data[self.offset:self.offset + count]
        self.offset += count
        return chunk

    def int(self):
        return struct.unpack('>i', self.raw(4))[0]

    def uint(self):
        return struct.unpack('>I', self.raw(4))[0]

    def floats(self, count, double=False):
        return struct.unpack(f'>{count}{"d" if double else "f"}', self.raw(count * (8 if double else 4)))


def _box(values):
    return tuple(tuple(values[3 * k:3 * k + 3]) for k in range(3))


def _xtc_coordinates(reader, natoms):
    if natoms <= 9:
        values = reader.floats(3 * natoms)
        return tuple(tuple(values[3 * k:3 * k + 3]) for k in range(natoms))
    precision = reader.floats(1)[0]
    if precision <= 0:
        raise ValueError(tr('Точность кадра XTC не положительна.'))
    low = [reader.int() for _ in range(3)]
    high = [reader.int() for _ in range(3)]
    sizes = [h - lo + 1 for h, lo in zip(high, low)]
    if any(s > 0xFFFFFF for s in sizes):
        widths, bitsize = [_sizeofint(s) for s in sizes], 0
    else:
        widths, bitsize = None, _sizeofint(sizes[0] * sizes[1] * sizes[2])
    small = reader.int()
    if not FIRSTIDX <= small < len(MAGICINTS):
        raise ValueError(tr('Повреждён кадр XTC.'))
    smaller = MAGICINTS[max(FIRSTIDX, small - 1)] // 2
    smallnum = MAGICINTS[small] // 2
    sizesmall = [MAGICINTS[small]] * 3
    count = reader.int()
    bits = _Bits(reader.raw(count))
    reader.raw((4 - count % 4) % 4)
    inverse = 1.0 / precision
    out = []
    i = 0
    run = 0  # kept from atom to atom: a flag of 0 repeats the last run length (xdrfile; GROMACS 2026.3 writes it so)
    while i < natoms:
        if widths is None:
            this = bits.ints(bitsize, sizes)
        else:
            this = [bits.take(w) for w in widths]
        i += 1
        this = [this[k] + low[k] for k in range(3)]
        previous = list(this)
        is_smaller = 0
        if bits.take(1):
            run = bits.take(5)
            is_smaller = run % 3
            run -= is_smaller
            is_smaller -= 1
        if run > 0:
            for k in range(0, run, 3):
                this = bits.ints(small, sizesmall)
                i += 1
                this = [this[m] + previous[m] - smallnum for m in range(3)]
                if k == 0:  # the first two atoms of a run were interchanged (a water: H before O compresses better)
                    this, previous = previous, this
                    out.append(tuple(v * inverse for v in previous))
                else:
                    previous = list(this)
                out.append(tuple(v * inverse for v in this))
        else:
            out.append(tuple(v * inverse for v in this))
        small += is_smaller
        if is_smaller < 0:
            smallnum = smaller
            smaller = MAGICINTS[small - 1] // 2 if small > FIRSTIDX else 0
        elif is_smaller > 0:
            smaller = smallnum
            smallnum = MAGICINTS[small] // 2
        sizesmall = [MAGICINTS[small]] * 3
    if len(out) != natoms:
        raise ValueError(tr('Повреждён кадр XTC.'))
    return tuple(out)


def read_xtc(data):
    reader = _Reader(data)
    frames = []
    while reader.left() >= 4:
        start = reader.offset
        try:
            magic = reader.int()
            if magic != XTC_MAGIC:
                if not frames:
                    raise ValueError(tr('Это не файл XTC (нет числа 1995 в начале кадра).'))
                break
            natoms, step = reader.int(), reader.int()
            time = reader.floats(1)[0]
            box = _box(reader.floats(9))
            if reader.int() != natoms:
                raise ValueError(tr('Повреждён кадр XTC.'))
            coordinates = _xtc_coordinates(reader, natoms)
        except (EOFError, ValueError) as exc:
            if not frames:
                raise ValueError(str(exc) if isinstance(exc, ValueError) else tr('Кадр XTC обрезан.')) from None
            reader.offset = start
            break
        frames.append(Frame(step, time, box, coordinates))
    if not frames:
        raise ValueError(tr('В файле XTC нет кадров.'))
    return frames


TRR_SIZES = ('ir', 'e', 'box', 'vir', 'pres', 'top', 'sym', 'x', 'v', 'f')


def read_trr(data):
    reader = _Reader(data)
    frames = []
    while reader.left() >= 4:
        start = reader.offset
        try:
            if reader.int() != TRR_MAGIC:
                if not frames:
                    raise ValueError(tr('Это не файл TRR (нет числа 1993 в начале кадра).'))
                break
            reader.int()  # the length of the version string + 1
            length = reader.int()
            reader.raw(length + (4 - length % 4) % 4)  # «GMX_trn_file»
            sizes = dict(zip(TRR_SIZES, (reader.int() for _ in TRR_SIZES)))
            natoms, step, _nre = reader.int(), reader.int(), reader.int()
            if sizes['box']:
                double = sizes['box'] == 72
            elif natoms and (sizes['x'] or sizes['v'] or sizes['f']):
                double = (sizes['x'] or sizes['v'] or sizes['f']) == natoms * 24
            else:
                double = False
            time = reader.floats(1, double)[0]
            reader.floats(1, double)  # λ
            box = _box(reader.floats(9, double)) if sizes['box'] else None
            for name in ('vir', 'pres'):
                if sizes[name]:
                    reader.raw(sizes[name])
            coordinates = None
            if sizes['x']:
                values = reader.floats(3 * natoms, double)
                coordinates = tuple(tuple(values[3 * k:3 * k + 3]) for k in range(natoms))
            for name in ('v', 'f'):
                if sizes[name]:
                    reader.raw(sizes[name])
        except EOFError:
            if not frames:
                raise ValueError(tr('Кадр TRR обрезан.')) from None
            reader.offset = start
            break
        if coordinates is not None:  # a frame of velocities or forces only is not a geometry
            frames.append(Frame(step, time, box, coordinates))
    if not frames:
        raise ValueError(tr('В файле TRR нет кадров с координатами.'))
    return frames


def xdr_trajectory(path):
    from azimuth.core import Atom, Molecule
    from modules.compass.chemistry import formats_dcd
    from modules.compass.chemistry.formats_outputs import Step, Trajectory

    path = Path(path)
    kind = path.suffix.lower().lstrip('.')
    frames = (read_trr if kind == 'trr' else read_xtc)(path.read_bytes())
    natoms = len(frames[0].coordinates)
    named = formats_dcd.topology_for(path, natoms)
    if named is None:
        raise ValueError(tr('В {} нет элементов: положите рядом GRO или PDB той же системы (с тем же именем) — из '
                            'него берутся атомы.').format(kind.upper()))
    symbols = formats_dcd._atoms(named)
    if len(symbols) != natoms:
        raise ValueError(tr('В {} {} атомов, в {} — {}.').format(named.name, len(symbols), kind.upper(), natoms))
    molecules = [Molecule(path.stem, tuple(Atom(s, 10 * x, 10 * y, 10 * z) for s, (x, y, z) in
                                           zip(symbols, f.coordinates)), None) for f in frames]
    steps = tuple(Step(k + 1, None, m) for k, m in enumerate(molecules))
    note = tr('{}: {} кадров, {} атомов, атомы — из {}, время {}–{} пс').format(
        kind.upper(), len(frames), natoms, named.name, f'{frames[0].time:g}', f'{frames[-1].time:g}')
    made = Trajectory(steps, molecules[0], molecules[-1], kind.upper(), [note + '.'])

    def rectangular(box):
        if box is None or any(abs(box[i][j]) > 1e-6 for i in range(3) for j in range(3) if i != j):
            return None
        return tuple(10 * box[k][k] for k in range(3))

    made.boxes = tuple(rectangular(f.box) for f in frames)
    made.times = tuple(f.time for f in frames)
    made.time_unit = tr('пс')
    return made
