"""The finite-field method (modules/sextant/finite_field.py) on water B3LYP/def2-SVPD, ORCA 6.0.1
(tests/data/orca_finite_field: F = 0 with %elprop Polar 1, ±0.002 a.u. along x and z, VeryTightSCF). The oracle is
ORCA itself: its analytic tensor (coupled-perturbed SCF) and its printed dipole, not the formulas under test."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from azimuth.core import Calculation, read_xyz
from modules.sextant import finite_field as ff
from modules.spectrum.readers import orca

DATA = Path(__file__).resolve().parents[1] / 'data' / 'orca_finite_field'
WATER = read_xyz('3\nwater\nO 0 0 0.117\nH 0 0.757 -0.468\nH 0 -0.757 -0.468\n')


def energy(name):
    import re

    text = (DATA / f'ff_water_{name}.out').read_text(encoding='utf-8')
    return float(re.findall(r'FINAL SINGLE POINT ENERGY\s+(-?\d+\.\d+)', text)[-1])


def queue_of_the_runs():
    item = lambda role, output=None, **props: SimpleNamespace(  # noqa: E731
        state='done', energy=energy(output), output=str(DATA / f'ff_water_{output}.out'), props={'role': role, **props})
    items = [item('zero', '0')]
    for axis in ('x', 'z'):
        items.append(item('field', f'p{axis}2', step=0.002, axis=axis, sign=1))
        items.append(item('field', f'm{axis}2', step=0.002, axis=axis, sign=-1))
    return SimpleNamespace(items=items)


def test_the_polarizability_and_the_dipole_by_the_field():
    queue = queue_of_the_runs()
    tensor, mean, dipole = ff.analytic(queue)
    assert tensor[0][0] == pytest.approx(9.230602756) and tensor[2][2] == pytest.approx(9.543910253)
    assert mean == pytest.approx(9.61023) and dipole[2] == pytest.approx(-0.742557792)
    row = ff.rows(ff.energies(queue), (0.002,))[0]
    # central differences at 0.002 a.u.: within 0.01 a.u. of the analytic diagonal (0.1 %), μz within 2·10⁻⁴ a.u.
    assert abs(row['alpha'][0] - tensor[0][0]) < 0.01 and abs(row['alpha'][2] - tensor[2][2]) < 0.01
    assert abs(row['mu'][2] - dipole[2]) < 2e-4 and abs(row['mu'][0]) < 1e-6
    assert row['alpha'][1] is None and row['mean'] is None  # no runs along y: no ᾱ
    header, rows = ff.table(queue)
    assert header[0] == 'F, а. е.' and rows[0][0] == '0.002' and rows[-1][0] == 'аналитически'
    assert rows[-1][8] == '9.610' and rows[0][5] == f'{row["alpha"][0]:.3f}'


def test_the_plan_and_the_field_block():
    calc = Calculation(method='B3LYP', basis='def2-SVPD', charge=0, multiplicity=1)
    items = ff.plan(WATER, calc, (0.001, 0.002))
    assert len(items) == 1 + 2 * 6 and items[0].props == {'task': 'Энергия', 'role': 'zero', 'polar': True}
    fields = [tuple(i.props['field']) for i in items[1:]]
    assert fields[:2] == [(0.001, 0.0, 0.0), (-0.001, 0.0, 0.0)] and fields[-1] == (0.0, 0.0, -0.002)
    assert ff.block((0.0, 0.0, 0.002)) == '%scf\n  EField 0.000000, 0.000000, 0.002000\nend'
    with pytest.raises(ValueError):
        ff.block((0.0, 0.0, 0.5))
    with pytest.raises(ValueError):
        ff.plan(WATER, calc, ())
    best = ff.best([{'mean': 9.7}, {'mean': 9.615}, {'mean': None}], 9.61023)
    assert best == {'mean': 9.615}
