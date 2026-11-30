"""Trajectories of GROMACS (.gro) and LAMMPS (dump) — formats_md.py.

Oracles, written by hand in the formats of the manuals: a .gro of two frames (t = 0 and 2 ps) of one water (OW, HW1,
HW2 of SOL) and a sodium ion (NA of NA), coordinates in nm — the first O at (0.126, 1.624, 1.679) nm is
(1.26, 16.24, 16.79) Å, the elements O H H Na; a third frame cut in the middle is left out. A LAMMPS dump of two steps
with «id type element xs ys zs» in a box 0…10 Å, the atoms written out of order: ordered by id, xs 0.5 → 5.0 Å; the same
dump without «element» gives X and says so.
"""

import pytest

from modules.compass.chemistry import formats_md as md

GRO = '''Water and ion t= 0.00000
    4
    1SOL     OW    1   0.126   1.624   1.679
    1SOL    HW1    2   0.190   1.661   1.747
    1SOL    HW2    3   0.177   1.568   1.613
    2NA      NA    4   1.000   1.000   1.000
   3.00000   3.00000   3.00000
Water and ion t= 2.00000
    4
    1SOL     OW    1   0.130   1.620   1.680
    1SOL    HW1    2   0.192   1.660   1.750
    1SOL    HW2    3   0.178   1.570   1.610
    2NA      NA    4   1.010   0.990   1.000
   3.00000   3.00000   3.00000
Water and ion t= 4.00000
    4
    1SOL     OW    1   0.131   1.621   1.681
'''

DUMP = '''ITEM: TIMESTEP
0
ITEM: NUMBER OF ATOMS
3
ITEM: BOX BOUNDS pp pp pp
0.0 10.0
0.0 10.0
0.0 10.0
ITEM: ATOMS id type element xs ys zs
2 2 H 0.596 0.5 0.5
1 1 O 0.5 0.5 0.5
3 2 H 0.47 0.591 0.5
ITEM: TIMESTEP
100
ITEM: NUMBER OF ATOMS
3
ITEM: BOX BOUNDS pp pp pp
0.0 10.0
0.0 10.0
0.0 10.0
ITEM: ATOMS id type element xs ys zs
1 1 O 0.51 0.5 0.5
2 2 H 0.606 0.5 0.5
3 2 H 0.48 0.591 0.5
'''


def test_gromacs_frames():
    assert md.is_gro(GRO) and not md.is_lammps(GRO)
    frames = md.read_gro_frames(GRO)
    assert len(frames) == 2 and [t for _, t, _ in frames] == [0.0, 2.0]
    assert all(abs(x - 30.0) < 1e-9 for x in frames[0][2])  # the box 3 nm
    first = frames[0][0]
    assert [a.symbol for a in first.atoms] == ['O', 'H', 'H', 'Na']
    assert all(abs(p - q) < 1e-9 for p, q in zip(first.atoms[0].position, (1.26, 16.24, 16.79)))
    traj = md.md_trajectory(GRO, 'gro')
    assert len(traj.steps) == 2 and 'время 0–2 пс' in traj.notes[0] and traj.times == (0.0, 2.0)


def test_lammps_frames():
    assert md.is_lammps(DUMP)
    frames, typed = md.read_lammps_frames(DUMP)
    assert typed and [s for _, s, _ in frames] == [0, 100] and frames[0][2] == (10.0, 10.0, 10.0)
    first = frames[0][0]
    assert [a.symbol for a in first.atoms] == ['O', 'H', 'H'] and all(abs(p - 5) < 1e-9 for p in first.atoms[0].position)
    assert abs(frames[1][0].atoms[1].x - 6.06) < 1e-9
    plain = DUMP.replace('id type element xs ys zs', 'id type xs ys zs').replace(' O ', ' ').replace(' H ', ' ')
    traj = md.md_trajectory(plain, 'lammps')
    assert {a.symbol for a in traj.steps[0].geometry.atoms} == {'X'} and 'element' in traj.notes[0]
    with pytest.raises(ValueError):
        md.read_lammps_frames(DUMP.replace('pp pp pp', 'xy xz yz pp pp pp'))  # scaled and triclinic
