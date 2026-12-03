"""Channels for a moving ion (crystal_channels.py).

Oracles, by geometry: argon atoms (r_vdW 1.88 Å, Bondi) at the corners of a cube of a = 6 Å — the largest sphere at the
body centre, Di/2 = a√3/2 − 1.88; the largest sphere passing along each edge has its bottleneck at the centre of a face,
Df/2 = a/√2 − 1.88; a tetragonal cell (a = 6, c = 3 Å) — along c the bottleneck is at the centre of the cell
(a/√2 − 1.88 = 2.363 Å) while along a the chain of atoms 3 Å apart blocks… at the face centre of the a-c face,
√(a² + c²)/2 − 1.88 = 1.474 Å. Rock salt without Na: the Cl⁻ (Shannon 1.81 Å) of an fcc lattice — the Na site is the
largest cavity, Di/2 = a/2 − 1.81, and a Na⁺ (1.02 Å) does not pass (the bottleneck — the centre of a Cl triangle,
a/√6 − 1.81 = 0.493 Å).
"""

import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import crystal_channels as ch
from tests.compass.test_crystal_symmetry import rock_salt

P1 = (cr.operation('x, y, z'),)


def argon(a=6.0, c=6.0):
    return cr.Crystal('Ar', cr.Cell(a, a, c), (cr.Site('Ar1', 'Ar', 0, 0, 0),), P1, 'P 1', (), 1, 'Ar', 1)


def test_cube():
    a = 6.0
    found = ch.channels(argon(), step=0.2)
    assert found.di / 2 == pytest.approx(a * 3 ** 0.5 / 2 - 1.88, abs=1e-9)
    assert all(found.df[x] / 2 == pytest.approx(a / 2 ** 0.5 - 1.88, abs=1e-9) for x in 'abc')
    assert found.at == pytest.approx((0.5, 0.5, 0.5))
    assert ch.passes(found, 2.3) == 'abc' and ch.passes(found, 2.4) == ''


def test_tetragonal():
    found = ch.channels(argon(6.0, 3.0), step=0.2)
    assert found.df['c'] / 2 == pytest.approx(6 / 2 ** 0.5 - 1.88, abs=1e-9)
    assert found.df['a'] / 2 == pytest.approx((36 + 9) ** 0.5 / 2 - 1.88, abs=1e-9)
    assert ch.passes(found, 2.0) == 'c'


def test_rock_salt_without_sodium():
    a = 5.6402
    found = ch.channels(rock_salt(), mobile=['Na'], ionic=True, step=0.15)
    assert found.radii == {'Cl': 1.81}
    assert found.di / 2 == pytest.approx(a / 2 - 1.81, abs=1e-6)
    assert ch.ion_radius(rock_salt(), 'Na') == pytest.approx(1.02)
    assert ch.passes(found, 1.02) == ''
    assert all(d / 2 <= a / 6 ** 0.5 - 1.81 + 1e-9 for d in found.df.values())


def test_reachable_places():
    cube = ch.channels(argon(), step=0.2)
    assert ch.reachable(cube, 2.3).sum() > 0 and ch.reachable(cube, 2.4).sum() == 0
    salt = ch.channels(rock_salt(), mobile=['Na'], ionic=True, step=0.15)
    assert salt.di / 2 > 0.9 and ch.reachable(salt, 0.9).sum() == 0  # the Na site is a cavity, not a path
    assert ch.reachable(salt, 0.3).sum() > 0
