"""GROMACS trajectories XTC and TRR (modules/compass/chemistry/formats_xdr.py).

Oracle: GROMACS 2026.3 itself (tests/data/gromacs/NOTICE.md) — the same 6 frames of 216 SPC waters written as TRR
(full precision) and as XTC (precision 1000): every XTC coordinate within 0.0005 nm (+ float rounding) of the TRR
one; steps 0, 10 … 50, times 0 … 0.1 ps; the box a cube of 1.86206 nm (spc216.gro); the first oxygen of the TRR
(0.230027, 0.628016, 0.113026) — 0.230, 0.628, 0.113 in the XTC. The XTC of GROMACS repeats the run length of the
atom before when its flag bit is 0 — a reader that does not loses the order of the atoms from the 13th on.
"""

import shutil
from pathlib import Path

import pytest

from modules.compass.chemistry import formats_xdr

DATA = Path(__file__).resolve().parents[1] / 'data' / 'gromacs'


def test_xtc_against_trr_of_the_same_run():
    xtc = formats_xdr.read_xtc((DATA / 'md.xtc').read_bytes())
    trr = formats_xdr.read_trr((DATA / 'md.trr').read_bytes())
    assert [f.step for f in xtc] == [f.step for f in trr] == [0, 10, 20, 30, 40, 50]
    assert [round(f.time, 6) for f in xtc] == [0.0, 0.02, 0.04, 0.06, 0.08, 0.1]
    assert all(len(f.coordinates) == 648 for f in xtc + trr)
    worst = max(abs(u - v) for a, b in zip(xtc, trr) for p, q in zip(a.coordinates, b.coordinates)
                for u, v in zip(p, q))
    assert worst <= 0.0005 + 1e-6
    assert xtc[0].box[0][0] == pytest.approx(1.86206, abs=1e-5) and xtc[0].box[0][1] == 0.0
    assert trr[0].coordinates[0] == pytest.approx((0.230027, 0.628016, 0.113026), abs=1e-6)
    assert xtc[0].coordinates[0] == pytest.approx((0.230, 0.628, 0.113), abs=1e-7)


def test_damaged_and_cut_files():
    data = (DATA / 'md.xtc').read_bytes()
    with pytest.raises(ValueError, match='XTC'):
        formats_xdr.read_xtc(b'\x00' * 64)
    assert len(formats_xdr.read_xtc(data[:-100])) == 5  # the last frame cut — the five before it kept
    with pytest.raises(ValueError, match='TRR'):
        formats_xdr.read_trr(data)  # an XTC is not a TRR
    trr = (DATA / 'md.trr').read_bytes()
    assert len(formats_xdr.read_trr(trr[:-10])) == 5


def test_a_trajectory_for_compass(tmp_path):
    for name in ('md.xtc', 'md.trr', 'md.gro'):
        shutil.copy(DATA / name, tmp_path / name)
    made = formats_xdr.xdr_trajectory(tmp_path / 'md.xtc')
    assert len(made.steps) == 6 and made.times == pytest.approx((0.0, 0.02, 0.04, 0.06, 0.08, 0.1))
    first = made.steps[0].geometry.atoms
    assert [a.symbol for a in first[:3]] == ['O', 'H', 'H'] and len(first) == 648
    assert (first[0].x, first[0].y, first[0].z) == pytest.approx((2.30, 6.28, 1.13))  # Å
    assert made.boxes[0] == pytest.approx((18.6206, 18.6206, 18.6206), abs=1e-4)
    assert 'XTC: 6 кадров, 648 атомов' in made.notes[0]
    assert len(formats_xdr.xdr_trajectory(tmp_path / 'md.trr').steps) == 6
    (tmp_path / 'md.gro').rename(tmp_path / 'other.txt')
    with pytest.raises(ValueError, match='GRO или PDB'):
        formats_xdr.xdr_trajectory(tmp_path / 'md.xtc')
