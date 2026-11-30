"""RDF, coordination number, MSD and diffusion (md_analysis.py).

Oracles, by construction:
  * a simple cubic lattice of argon, spacing 4 Å, 5 × 5 × 5 in a periodic box of 20 Å: no pair closer than 4 Å, the
    first shell at 4 Å with 6 neighbours, the second at 4√2 = 5.66 Å with 12 more (18 within 6 Å);
  * an atom moving 0.5 Å per frame along x through the walls of a box of 10 Å for 30 frames (the coordinates wrapped):
    unwrapped, MSD(τ) = (0.5 τ)² exactly;
  * random walks of 400 atoms, steps of ±1 Å along each axis (seed 5), 60 frames: MSD(τ) = 3 τ within 5 %, D = 0.5;
  * a molecule without a box and an element not present are refused.
"""

import numpy as np
import pytest

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import md_analysis as ma


def _frame(points, symbol='Ar'):
    return Molecule('f', tuple(Atom(symbol, *map(float, p)) for p in points), None)


def test_the_shells_of_a_cubic_lattice():
    grid = [(4.0 * i, 4.0 * j, 4.0 * k) for i in range(5) for j in range(5) for k in range(5)]
    r, g, n = ma.rdf([_frame(grid)], [(20.0, 20.0, 20.0)], 'Ar', 'Ar', bins=200)
    step = r[1] - r[0]
    assert n[r < 4.0 - step].max() == 0
    assert abs(np.interp(4.2, r, n) - 6) < 1e-9 and abs(np.interp(6.0, r, n) - 18) < 1e-9
    assert abs(r[g > 0][0] - 4.0) <= step  # the first peak — the nearest neighbours


def test_mean_square_displacement():
    frames = [_frame([((0.5 * t) % 10.0, 1.0, 1.0)]) for t in range(30)]
    taus, values = ma.msd(frames, [(10.0, 10.0, 10.0)] * 30, 'Ar')
    assert all(abs(v - (0.5 * t) ** 2) < 1e-9 for t, v in zip(taus, values))
    rng = np.random.default_rng(5)
    walk = np.cumsum(rng.choice([-1.0, 1.0], size=(60, 400, 3)), axis=0) % 50.0
    frames = [_frame(points) for points in walk]
    taus, values = ma.msd(frames, [(50.0, 50.0, 50.0)] * 60, 'Ar', times=list(range(60)))
    assert all(abs(v / (3 * t) - 1) < 0.05 for t, v in zip(taus[:20], values[:20]))
    assert abs(ma.diffusion(taus[:20], values[:20]) - 0.5) < 0.05


def test_what_is_refused():
    with pytest.raises(ValueError):
        ma.rdf([_frame([(0, 0, 0), (1, 0, 0)])], [None], 'Ar', 'Ar')
    with pytest.raises(ValueError):
        ma.msd([_frame([(0, 0, 0)])] * 3, [(5.0, 5.0, 5.0)] * 3, 'O')
