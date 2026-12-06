"""The two-dimensional editor of formulas (modules/compass/actions/sketch_window.py)."""

from pathlib import Path

import pytest

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def test_a_formula_drawn_and_sent_to_compass(window, app, tmp_path):
    from modules.compass.actions import sketch_window as sw

    tool = window.sketch_tool
    shown = tool.open_window()
    shown.clear()
    canvas = shown.canvas
    # benzene from the template, then a chain: C–C(=O)–O of benzoic acid
    canvas.tool = 'benzene'
    ring = canvas._template('benzene', None, 0.0, 0.0)
    assert len(ring) == 6 and len(shown.sketch.bonds) == 6
    assert all(o == 1.5 for _i, _j, o, _w in shown.sketch.bonds)
    canvas.tool, canvas.order = 'bond', 1
    carbon = canvas.draw_bond(ring[0], 9.0, 0.0)  # away from the ring: a new atom at a grid angle
    canvas.order = 2
    oxygen = canvas.draw_bond(carbon, 9.0, 9.0)
    canvas.tool = 'O'
    shown.sketch.atoms[oxygen] = ('O',) + shown.sketch.atoms[oxygen][1:]
    canvas.order = 1
    hydroxyl = canvas.draw_bond(carbon, 11.0, -2.0)
    shown.sketch.atoms[hydroxyl] = ('O',) + shown.sketch.atoms[hydroxyl][1:]
    molecule, formal = shown.molecule_of()
    assert molecule.formula == 'C7H6O2' and not any(formal)
    assert shown.sketch.hydrogens(hydroxyl) == 1 and shown.sketch.hydrogens(ring[1]) == 1
    assert canvas.label_of(ring[1]) == '' and canvas.label_of(hydroxyl) == 'OH'  # skeletal: no CH on the ring
    canvas.grab()  # drawn without an error
    before = len(window.documents)
    shown.to_compass()
    assert len(window.documents) == before + 1
    assert window.molecule.formula == 'C7H6O2' and all(abs(a.z) < 1e-9 for a in window.molecule.atoms)
    path = shown.save_picture(tmp_path / 'formula.svg')
    assert path and (tmp_path / 'formula.svg').read_text().startswith('<?xml')
    shown.close()


def test_the_structure_of_the_tab_flattened_and_a_charge(window, app):
    from modules.compass.chemistry.formats_smiles import from_smiles

    window.load_molecule(from_smiles('c1ccc2ccccc2c1'))  # naphthalene
    shown = window.sketch_tool.open_window()
    assert shown.from_tab(window.molecule)
    assert len(shown.sketch.atoms) == 10 and len(shown.sketch.bonds) == 11
    canvas = shown.canvas
    canvas.tool = 'N'
    canvas.sketch.atoms[0] = ('N',) + canvas.sketch.atoms[0][1:]
    canvas.tool = 'charge+'
    symbol, x, y, charge = canvas.sketch.atoms[0]
    canvas.sketch.atoms[0] = (symbol, x, y, charge + 1)
    assert canvas.label_of(0) == 'NH⁺'  # the valence of N⁺ is 4: one H left
    molecule, formal = shown.molecule_of()
    assert formal[0] == 1
    assert canvas.undo() is True  # the drawing before «Сделать плоским» of the tab comes back
    # 0.343.0: «Из вкладки» takes the structure of the tab shown now, not the one the window was opened with
    window.load_molecule(from_smiles('c1ccccc1'))
    assert shown.take_tab() and len(shown.sketch.atoms) == 6
    from PySide6.QtWidgets import QPushButton

    names = [b.text() for b in shown.findChildren(QPushButton)]
    assert 'Из вкладки' in names and 'В новую вкладку' in names and 'В Компас' not in names
    shown.close()


def alanine(wedge):
    """L- or D-alanine drawn: the centre 1 with N, the carboxyl carbon and the methyl in the plane, the methyl on a
    wedge ('up') or a dash ('down')."""
    from modules.compass.actions import sketch_window as sw

    sketch = sw.Sketch()
    centre = sketch.add_atom('C', 0.0, 0.0)
    nitrogen = sketch.add_atom('N', -1.26, 0.72)
    carbon = sketch.add_atom('C', 1.26, 0.72)
    sketch.add_atom('O', 1.26, 2.17)
    sketch.add_atom('O', 2.51, 0.0)
    methyl = sketch.add_atom('C', 0.0, -1.45)
    sketch.add_bond(centre, nitrogen)
    sketch.add_bond(centre, carbon)
    sketch.add_bond(carbon, 3, 2)
    sketch.add_bond(carbon, 4)
    sketch.add_bond(centre, methyl, 1, wedge)
    return sketch


def test_wedges_reach_3d_and_come_back(app):
    # 0.345.0: the atom on a wedge stands over the plane, on a dash — under it; R/S follow, and a 3D structure drawn
    # gets wedges that give its R/S back
    from modules.compass.actions import sketch_window as sw
    from modules.compass.chemistry import stereo

    labels = {}
    for wedge in ('up', 'down'):
        molecule, _formal = sw.molecule_of(alanine(wedge))
        assert molecule.formula == 'C3H7NO2'
        assert (molecule.atoms[5].z > 0.5) == (wedge == 'up')
        labels[wedge] = stereo.assign(molecule).centres
    assert set(labels['up']) == set(labels['down']) == {0} and {labels['up'][0], labels['down'][0]} == {'R', 'S'}
    assert labels['up'][0] == 'R'  # the methyl to the viewer, H behind: N → COOH → CH₃ clockwise (D-alanine)
    from modules.compass.chemistry import layout2d
    from modules.compass.chemistry.formats import read_sdf_records

    text = (Path(__file__).resolve().parents[1] / 'data' / 'stereo' / 'cip_rdkit.sdf').read_text(encoding='utf-8')
    checked = 0
    for molecule in read_sdf_records(text)[:12]:
        real = stereo.assign(molecule).centres
        if not real:
            continue
        sketch = sw.sketch_of(molecule)
        assert any(w for *_r, w in sketch.bonds)
        _places, drawn = layout2d.layout(molecule, sw.LENGTH)
        got = stereo.assign(sw.molecule_of(sketch)[0]).centres
        assert {n: got.get(n) for n, k in enumerate(drawn) if k in real} == {
            n: real[k] for n, k in enumerate(drawn) if k in real}, molecule.title
        checked += 1
    assert checked >= 5


def test_cdxml_out_and_in_with_its_wedges(window, app, tmp_path):
    from modules.compass.actions import sketch_window as sw
    from modules.compass.chemistry import formats

    sketch = alanine('down')
    text = sw.cdxml_of(sketch)
    assert text.startswith('<?xml') and 'WedgedHashBegin' in text and 'Element="7"' in text
    assert '>NH2<' in text and 'Order="2"' in text
    back = sw.sketch_of_cdxml(text)
    assert [a[0] for a in back.atoms] == [a[0] for a in sketch.atoms]
    assert sorted((min(i, j), max(i, j), o, w) for i, j, o, w in back.bonds) == sorted(
        (min(i, j), max(i, j), o, w) for i, j, o, w in sketch.bonds)
    assert back.bonds[-1][:2] == (0, 5)  # the narrow end of the dash stays at the centre
    molecule = formats.read_cdxml(text)  # the reader of Compass: the atoms, not a label taken for the title
    assert len(molecule.atoms) == 6 and molecule.title == 'ChemDraw'
    shown = window.sketch_tool.open_window()
    shown.clear()
    assert shown.save_cdxml(tmp_path / 'x.cdxml') is None  # an empty drawing is not saved
    shown.canvas.sketch = sketch
    path = shown.save_cdxml(tmp_path / 'alanine')
    assert path.suffix == '.cdxml' and path.read_text(encoding='utf-8') == text
    shown.clear()
    assert shown.open_cdxml(path) is not None and len(shown.sketch.atoms) == 6
    assert shown.canvas.undo() is True
    (tmp_path / 'bad.cdxml').write_text('<CDXML><page/></CDXML>', encoding='utf-8')
    assert shown.open_cdxml(tmp_path / 'bad.cdxml') is None and 'CDXML' in shown.note.text()
    shown.close()


def test_rdkit_keeps_the_configuration_drawn(tmp_path):
    from modules.compass.actions import sketch_window as sw
    from modules.compass.chemistry import embed3d, stereo

    python = embed3d.find_python(None)
    if python is None:
        pytest.skip('no Python with RDKit here')
    drawn = {w: sw.molecule_of(alanine(w))[0] for w in ('up', 'down')}
    made = embed3d.run(python, list(drawn.values()), count=4)
    for (wedge, molecule), (raised, ok, status) in zip(drawn.items(), made):
        assert ok, status
        assert max(abs(a.z) for a in raised.atoms) > 0.5
        assert stereo.assign(raised).centres == stereo.assign(molecule).centres, wedge
