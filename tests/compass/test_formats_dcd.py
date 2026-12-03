"""DCD trajectories (formats_dcd.py). The oracle: files written here record by record as CHARMM and NAMD write them
(the layout of the DCD plugin of VMD, molfile/dcdplugin.c): the frames, cells, times and elements read back."""

import struct

import pytest

from modules.compass.chemistry import formats_dcd as fd

WATER = """ATOM      1  OW  SOL     1       0.000   0.000   0.000  1.00  0.00           O
ATOM      2  HW1 SOL     1       0.957   0.000   0.000  1.00  0.00           H
ATOM      3  HW2 SOL     1      -0.240   0.927   0.000  1.00  0.00           H
END
"""


def record(order, body):
    return struct.pack(order + 'i', len(body)) + body + struct.pack(order + 'i', len(body))


def dcd(frames, cells=None, order='<', dt=0.5 / fd.AKMA_FS * 1000 / 1000, every=10, first=0, cut=False, nset=None,
        cosines=False):
    n = len(frames[0])
    control = [0] * 20
    control[0] = len(frames) if nset is None else nset
    control[1], control[2] = first, every
    control[10] = 1 if cells else 0
    control[19] = 24  # CHARMM version: a CHARMM file
    head = b'CORD' + struct.pack(order + '9i', *control[:9]) + struct.pack(order + 'f', dt) + \
        struct.pack(order + '10i', *control[10:])
    out = record(order, head)
    out += record(order, struct.pack(order + 'i', 1) + b'written by a test'.ljust(80))
    out += record(order, struct.pack(order + 'i', n))
    for k, frame in enumerate(frames):
        if cells:
            a, b, c, al, be, g = cells[k]
            if cosines:
                from math import cos, radians

                al, be, g = (cos(radians(x)) for x in (al, be, g))
            out += record(order, struct.pack(order + '6d', a, g, b, be, al, c))
        for axis in range(3):
            out += record(order, struct.pack(order + f'{n}f', *(p[axis] for p in frame)))
    if cut:
        out = out[:-10]
    return out


FRAMES = [((0.0, 0.0, 0.0), (0.957, 0.0, 0.0), (-0.24, 0.927, 0.0)),
          ((0.1, 0.0, 0.0), (1.05, 0.0, 0.0), (-0.1, 0.95, 0.0))]


def test_frames_cells_and_time_of_a_charmm_file():
    data = dcd(FRAMES, [(20.0, 21.0, 22.0, 90.0, 90.0, 90.0)] * 2, dt=1.0)
    read = fd.read_dcd(data)
    assert read.natoms == 3 and len(read.frames) == 2 and read.every == 10 and read.title == 'written by a test'
    assert read.frames[1][1] == pytest.approx((1.05, 0.0, 0.0), abs=1e-6)
    assert read.cells[0] == pytest.approx((20.0, 21.0, 22.0, 90.0, 90.0, 90.0))
    assert read.dt_fs == pytest.approx(fd.AKMA_FS)


@pytest.mark.parametrize('order', ['<', '>'])
def test_byte_order_cosines_and_a_cut_last_frame(order):
    data = dcd(FRAMES + [FRAMES[0]], [(20.0, 20.0, 20.0, 90.0, 90.0, 120.0)] * 3, order=order, cut=True, nset=0,
               cosines=True)
    read = fd.read_dcd(data)
    assert len(read.frames) == 2  # the header said 0, the cut third is left out
    assert read.cells[1] == pytest.approx((20.0, 20.0, 20.0, 90.0, 90.0, 120.0), abs=1e-6)


def test_the_trajectory_with_its_atoms_from_a_pdb(tmp_path):
    path = tmp_path / 'water.dcd'
    path.write_bytes(dcd(FRAMES, [(20.0, 20.0, 20.0, 90.0, 90.0, 90.0)] * 2, dt=1.0, every=10, first=10))
    (tmp_path / 'water.pdb').write_text(WATER, encoding='utf-8')
    made = fd.dcd_trajectory(path)
    assert [a.symbol for a in made.geometry.atoms] == ['O', 'H', 'H'] and len(made.steps) == 2
    assert made.boxes == ((20.0, 20.0, 20.0),) * 2
    assert made.times == pytest.approx((10 * fd.AKMA_FS / 1000, 20 * fd.AKMA_FS / 1000))
    assert 'water.pdb' in made.notes[0]


def test_the_only_file_of_the_atoms_with_the_same_number_of_atoms(tmp_path):
    path = tmp_path / 'run.dcd'
    path.write_bytes(dcd(FRAMES))
    (tmp_path / 'start.pdb').write_text(WATER, encoding='utf-8')
    assert fd.topology_for(path, 3).name == 'start.pdb'
    assert fd.topology_for(path, 4) is None
    (tmp_path / 'start.pdb').unlink()
    with pytest.raises(ValueError, match='PSF, PDB или GRO'):
        fd.dcd_trajectory(path)


@pytest.mark.parametrize('data, why', [
    (b'not a dcd file at all' * 10, 'CORD'),
    (b'', 'CORD'),
])
def test_not_a_dcd(data, why):
    with pytest.raises(ValueError, match=why):
        fd.read_dcd(data)


PSF = """PSF

       1 !NTITLE
 REMARKS a water and a united-atom methylene

       4 !NATOM
       1 W    1    TIP3 OH2  OT    -0.834000       15.9994           0
       2 W    1    TIP3 H1   HT     0.417000        1.0080           0
       3 W    1    TIP3 H2   HT     0.417000        1.0080           0
       4 P    2    UNK  C2   CH2E   0.000000       14.0270           0

       0 !NBOND: bonds
"""


def test_the_atoms_from_a_psf(tmp_path):
    # the elements by the names and masses: O 15.999, H 1.008; 14.027 of a united CH₂ named C2 — C, not N (14.007 is
    # nearer by weight); a sodium ion SOD of 22.99 — Na by its weight, not S
    assert fd.read_psf(PSF) == ['O', 'H', 'H', 'C']
    assert fd._by_mass(22.98977, 'SOD') == 'Na' and fd._by_mass(35.45, 'CLA') == 'Cl'
    path = tmp_path / 'box.dcd'
    path.write_bytes(dcd([FRAMES[0] + ((2.0, 0.0, 0.0),)]))
    (tmp_path / 'box.psf').write_text(PSF, encoding='utf-8')
    assert [a.symbol for a in fd.dcd_trajectory(path).geometry.atoms] == ['O', 'H', 'H', 'C']
    with pytest.raises(ValueError, match='NATOM'):
        fd.read_psf('PSF\n\n 0 !NTITLE\n')
