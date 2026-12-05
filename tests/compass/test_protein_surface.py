"""Surfaces of a protein: SAS and SES, the areas by residue, the colours (protein_surface.py)."""

from math import pi
from pathlib import Path

import numpy as np
import pytest

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import protein_surface as ps
from modules.compass.chemistry.formats import read_pdb

DATA = Path(__file__).resolve().parents[1] / 'data' / 'protein'


def ubiquitin():
    return read_pdb((DATA / '1ubq.pdb').read_text())


def test_one_atom_and_two_touching():
    assert ps.sasa([[0, 0, 0]], [1.7])[0] == pytest.approx(4 * pi * 3.1 ** 2)
    r, d = 3.1, 4.0  # each sphere loses a cap of height r − d/2
    two = ps.sasa([[0, 0, 0], [d, 0, 0]], [1.7, 1.7], points=4000)
    assert two == pytest.approx([4 * pi * r * r - 2 * pi * r * (r - d / 2)] * 2, rel=2e-3)


def test_ubiquitin_areas():
    # Bio.PDB.SASA.ShrakeRupley on the same atoms gives the same areas (artifacts/surface/biocheck.txt)
    areas = ps.residue_areas(ubiquitin())
    assert len(areas.rows) == 76 and areas.total == pytest.approx(4893.0, abs=1.0)
    by = {key[1]: (area, rel) for key, _, area, rel in areas.rows}
    assert by[8][1] > 0.6 and by[27][1] < 0.1  # Leu8 of the loop out, Lys27 of the helix buried
    assert areas.apolar + areas.polar == pytest.approx(areas.total)
    text = ps.report(areas, '1UBQ')
    assert '4893 Å²' in text and 'LEU 8' in text
    assert ps.csv_text(areas).splitlines()[1].startswith('A,1,,MET,M,')


def test_the_charges_of_ubiquitin():
    where, q = ps.charges(ubiquitin())
    assert len(q) == 44 and abs(q.sum()) < 1e-9  # 7 Lys + 4 Arg + the N end; 5 Asp + 6 Glu + the C end
    m = ubiquitin()
    centre = np.mean([a.position for a in m.atoms], axis=0)
    for number, name, sign in ((48, 'NZ', 1), (52, 'OD1', -1)):
        k = next(k for k, a in enumerate(m.residues) if a and a.number == number and a.name == name)
        p = np.array(m.atoms[k].position)
        assert sign * ps.potential([p + 3 * (p - centre) / np.linalg.norm(p - centre)], m)[0] > 5


def test_ses_lies_between_the_atoms_and_the_sas():
    m = ubiquitin()
    sas, ses = ps.surface(m, 'sas'), ps.surface(m, 'ses')
    volume = {s.kind: float((s.cube.values[..., 0] > s.level).sum()) * 0.125 for s in (sas, ses)}
    assert 9000 < volume['ses'] < 10500 < volume['sas']  # ubiquitin: about 9.7 nm³ inside its SES


def test_the_colours():
    from modules.compass.view import surfaces

    m = ubiquitin()
    grid = ps.surface(m, 'ses')
    mesh = surfaces.isosurface(grid.cube, grid.level, target=4000)
    owner = ps.owners(grid, mesh.vertices)
    assert all(m.residues[k].residue != 'HOH' for k in owner)
    for mode in ps.MODES:
        colours, legend = ps.colors(grid, mesh, m, mode)
        assert colours.shape == (len(mesh.vertices), 3) and colours.min() >= 0 and colours.max() <= 1
        assert (legend is not None) == (mode in ('hydrophobic', 'coulomb'))
    colours, _ = ps.colors(grid, mesh, m, 'hydrophobic')
    leucine = [v for v, k in enumerate(owner) if m.residues[k].residue == 'LEU']
    assert np.allclose(colours[leucine[0]], np.array(ps.GOLDENROD) * 0.8444 + 0.1556, atol=1e-3)  # +3.8 of 4.5


def test_no_protein_is_said():
    water = Molecule('w', (Atom('O', 0, 0, 0), Atom('H', 0.96, 0, 0), Atom('H', -0.24, 0.93, 0)))
    with pytest.raises(ValueError, match='остатков'):
        ps.residue_areas(water)
