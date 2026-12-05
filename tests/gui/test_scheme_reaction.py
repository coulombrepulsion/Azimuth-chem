"""Schemes of reactions (modules/compass/actions/scheme_reaction.py)."""

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def test_a_scheme_of_two_structures_with_an_arrow(window, app, tmp_path):
    from modules.compass.actions import scheme_reaction as sr
    from modules.compass.chemistry.formats_smiles import from_smiles

    window.load_molecule(from_smiles('CC(=O)O'))  # acetic acid
    window.new_document('этанол', from_smiles('CCO'))
    window.new_document('этилацетат', from_smiles('CC(=O)OCC'))
    shown = window.scheme_reaction_tool.open_window()
    assert [shown.which.itemText(k) for k in range(shown.which.count())][1:] == ['этанол', 'этилацетат']
    scheme = shown.from_tabs()
    formulas = [p for p in scheme.pieces if isinstance(p, sr.Formula)]
    arrows = [p for p in scheme.pieces if isinstance(p, sr.Arrow)]
    assert len(formulas) == 3 and len(arrows) == 2  # three tabs in a row, an arrow between each pair
    assert [f.caption for f in formulas][1:] == ['этанол', 'этилацетат']
    assert all(f.bounds()[0] > 0 or f.bounds()[2] > 0 for f in formulas)
    left = sorted(f.bounds()[0] for f in formulas)
    assert left == sorted(left) and len(set(left)) == 3  # not on one another
    # the conditions over and under the first arrow
    shown.canvas.chosen = arrows[0]
    shown.refresh()
    shown.over.setText('H₂SO₄')
    shown.under.setText('80 °C')
    assert (arrows[0].over, arrows[0].under) == ('H₂SO₄', '80 °C')
    # a mechanism arrow and a «+» between the reagents, then both drawn
    pair = shown.add_arrow('pair')
    plus = shown.add_text('+')
    assert pair.kind == 'pair' and plus.words == '+'
    shown.canvas.fit()
    shown.canvas.grab()  # drawn without an error
    assert 'Формул: 3, стрелок: 3, подписей: 1.' == shown.note.text()
    # the piece under the mouse is found and moved, and «Удалить» takes it away
    middle = ((pair.x1 + pair.x2) / 2, (pair.y1 + pair.y2) / 2)
    assert shown.canvas.piece_at(*middle) is pair
    scheme.move(pair, 1.0, 2.0)
    assert (round(pair.x1 - middle[0] + (pair.x2 - pair.x1) / 2, 3), round(pair.y1, 3)) == (1.0, 2.0)
    shown.canvas.chosen = plus
    assert shown.remove_chosen() and plus not in scheme.pieces
    path = shown.save_picture(tmp_path / 'scheme.svg')
    assert path and (tmp_path / 'scheme.svg').read_text().startswith('<?xml')
    shown.close()


def test_an_empty_scheme_says_what_it_has(window, app):
    shown = window.scheme_reaction_tool.open_window()
    shown.canvas.scheme.pieces.clear()
    shown.refresh()
    assert shown.note.text() == 'Формул: 0, стрелок: 0, подписей: 0.'
    piece = shown.add_formula()
    assert not piece.sketch.atoms and shown.canvas.chosen is piece  # a place to draw in
    shown.close()
