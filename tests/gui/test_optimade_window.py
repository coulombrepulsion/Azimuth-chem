"""«Файл → Найти кристалл в Materials Project или OQMD…» (optimade_window.py) with a fake server: the table sorted by
the distance to the hull, «только устойчивые», the CIF saved and opened in «Компас · Кристалл». The record of TiO₂
mp-655656 is the one Materials Project gave on 2026-12-04 (tests/compass/test_optimade.py)."""

import time

from tests.gui_support import *  # noqa: F401,F403
from tests.compass.test_optimade import MP_TIO2


def test_a_crystal_from_materials_project(window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from modules.compass.actions import optimade_window
    from modules.compass.chemistry import optimade

    def settled(seconds=5):  # the worker thread answers through a queued signal
        deadline = time.monotonic() + seconds
        while shown.busy and time.monotonic() < deadline:
            QApplication.processEvents()
            time.sleep(0.01)
        return not shown.busy

    rutile = optimade.Entry('mp', 'mp-2657', 'O2Ti', 'P4_2/mnm', 6, -3.51, 0.0, None, '',
                            'https://next-gen.materialsproject.org/materials/mp-2657')
    other = optimade.Entry('mp', 'mp-655656', 'O2Ti', 'C2/m', 12, -3.197, 0.305, None, '',
                           'https://next-gen.materialsproject.org/materials/mp-655656')
    cif = optimade.cif('mp-655656', MP_TIO2['attributes']['lattice_vectors'], MP_TIO2['attributes']['species_at_sites'],
                       MP_TIO2['attributes']['cartesian_site_positions'])
    shown = optimade_window.show(window)
    monkeypatch.setattr(shown, 'folder', lambda: tmp_path / 'Materials')
    asked = []
    shown.search_function = lambda *criteria: asked.append(criteria) or ([rutile, other], 2)
    shown.fetch_function = lambda provider, ident: asked.append((provider, ident)) or cif
    assert not shown.find() and 'формулу или элементы' in shown.status.text()
    shown.formula.setText('TiO2')
    assert shown.find() and settled()
    assert asked[0] == ('mp', 'TiO2', [], False) and shown.table.rowCount() == 2
    assert [shown.table.item(0, c).text() for c in (0, 2, 4, 5)] == ['mp-2657', 'P4_2/mnm', '−3.510', '0.000']
    shown.stable.setChecked(True)
    assert shown.table.rowCount() == 1 and [e.id for e in shown.shown()] == ['mp-2657']
    shown.stable.setChecked(False)
    window.dirty = False
    assert shown.open_entry(1) and settled()
    assert asked[-1] == ('mp', 'mp-655656')
    assert (tmp_path / 'Materials' / 'mp-655656.cif').read_text(encoding='utf-8') == cif
    assert window.crystal is not None and window.compass_mode == 'crystal'
    # OQMD chosen: its key goes to the search
    shown.source.setCurrentIndex(shown.source.findData('oqmd'))
    shown.elements.setText('Ti, O')
    shown.exact.setChecked(True)
    assert shown.find() and settled()
    assert asked[-1] == ('oqmd', 'TiO2', ['Ti', 'O'], True)
    # a busy server: said, not raised
    from urllib.error import HTTPError

    shown.search_function = lambda *criteria: (_ for _ in ()).throw(HTTPError('u', 502, 'Bad Gateway', {}, None))
    assert shown.find() and settled()
    assert '502' in shown.status.text()
    shown.close()
