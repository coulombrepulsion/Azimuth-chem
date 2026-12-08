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


def test_a_scheme_saved_and_opened_again(window, app, tmp_path):
    # 0.345.0: «Сохранить схему…» / «Открыть схему…» — the file .azscheme keeps every piece and its words
    from modules.compass.actions import scheme_reaction as sr
    from pathlib import Path

    from modules.compass.chemistry import stereo
    from modules.compass.chemistry.formats import read_sdf_records

    text = (Path(__file__).resolve().parents[1] / 'data' / 'stereo' / 'cip_rdkit.sdf').read_text(encoding='utf-8')
    chiral = next(m for m in read_sdf_records(text) if stereo.assign(m).centres)
    window.load_molecule(chiral)
    shown = window.scheme_reaction_tool.open_window()
    shown.canvas.scheme.pieces.clear()
    formula = shown.add_from_tab()
    formula.caption = 'хиральная'
    arrow = shown.add_arrow('equilibrium')
    arrow.over, arrow.under = 'H⁺', '25 °C'
    shown.add_text('+')
    text = sr.scheme_json(shown.scheme)
    again = sr.scheme_of_json(text)
    assert sr.scheme_json(again) == text
    kept = [p for p in again.pieces if isinstance(p, sr.Formula)][0]
    assert kept.caption == 'хиральная' and kept.sketch.atoms == formula.sketch.atoms
    assert any(w for *_r, w in kept.sketch.bonds)  # the wedge of the stereocentre is in the file too
    path = shown.save_scheme(tmp_path / 'esterification')
    assert path.suffix == sr.SUFFIX and 'Схема сохранена' in shown.note.text()
    shown.canvas.scheme.pieces.clear()
    assert shown.open_scheme(path) is not None
    assert shown.note.text() == 'Формул: 1, стрелок: 1, подписей: 1.'
    assert [p.kind for p in shown.scheme.pieces if isinstance(p, sr.Arrow)] == ['equilibrium']
    (tmp_path / 'other.json').write_text('{"format": "something"}', encoding='utf-8')
    assert shown.open_scheme(tmp_path / 'other.json') is None
    assert shown.note.text() == 'Это не схема реакции Азимута (или файл повреждён).'
    assert len(shown.scheme.pieces) == 3  # the scheme drawn stays
    shown.close()


def test_a_text_piece_is_drawn_inside_its_frame(app):
    # 0.368.0, the owner: «как-то криво выделяется +» — the «+» was drawn 120 px left of the frame of its choice
    from PySide6.QtGui import QColor, QImage

    from modules.compass.actions.scheme_reaction import Formula, Scheme, SchemeCanvas, Sketch, Text

    scheme = Scheme()
    scheme.place(Formula(Sketch([('C', 0.0, 0.0, 0)], []), 0.0, 0.0, ''))
    plus = Text('+', 3.0, 0.0)
    scheme.place(plus)
    canvas = SchemeCanvas(scheme)
    canvas.resize(600, 320)
    image = QImage(canvas.size(), QImage.Format.Format_ARGB32)
    canvas.render(image)
    background = canvas.palette().window().color()
    left, bottom, right, top = plus.bounds()
    a, b = canvas.to_screen(left, top), canvas.to_screen(right, bottom)
    found = [(x, y) for x in range(int(a.x()) - 30, int(b.x()) + 30) for y in range(int(a.y()) - 10, int(b.y()) + 10)
             if 0 <= x < image.width() and 0 <= y < image.height() and QColor(image.pixel(x, y)) != background]
    assert found  # the «+» is drawn near its anchor (its frame and 30 px about it, the C of the formula 120 px away) …
    assert all(a.x() - 2 <= x <= b.x() + 2 for x, _ in found)  # … and inside the frame of its choice


def test_the_window_of_a_scheme_fits_its_screen(window, app):
    # 0.368.0, the owner: «Окно диаграммы реакции у меня открывается по ширине больше, чем мой экран»
    from modules.compass.chemistry.formats_smiles import from_smiles

    window.new_document('очень длинное название вкладки проекта ' * 4, from_smiles('CCO'))
    shown = window.scheme_reaction_tool.open_window()
    try:
        shown.refresh_tabs()
        assert shown.minimumSizeHint().width() <= 900, shown.minimumSizeHint()
        shown.resize(5000, 4000)
        shown.show()
        app.processEvents()
        shown.fit_screen()
        room = shown.screen().availableGeometry()
        assert room.contains(shown.frameGeometry()), (room, shown.frameGeometry())
    finally:
        shown.close()
