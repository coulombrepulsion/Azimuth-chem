"""The two-dimensional editor of formulas (modules/compass/actions/sketch_window.py)."""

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
