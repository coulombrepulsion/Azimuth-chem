"""NBO in the list «Орбитали» of Compass (0.309.1) — the owner, 2026-12-04: «почему при нажатии на модели у NBO
происходит переход сначала во вкладку орбитали, и только потом обратно… может NBO просто перенести в орбитали? Там же
есть выпадающее меню с выбором типа орбитали». The page «NBO» of 0.309.0 is gone; the NBOs are a kind of orbitals."""

from pathlib import Path

from tests.gui_support import *  # noqa: F401,F403

DATA = Path(__file__).parents[1] / 'data' / 'nbo'


def _without_nbo(name, tmp_path):
    """An ORCA output with its orbitals printed, its own NBO analysis made unreadable (the banner changed)."""
    text = (DATA / name).read_text(encoding='utf-8')
    path = tmp_path / name
    path.write_text(text.replace('N A T U R A L', 'N.A.T.U.R.A.L'), encoding='utf-8')
    return path


def test_nbo_is_a_kind_of_orbitals(window, app, tmp_path):
    path = _without_nbo('dvb_sp.out', tmp_path)
    window.display_output(path.read_text(encoding='utf-8'), path.name, False, str(path))
    drawer = window.density_tool.open_density_drawer(tab=0)
    kind = drawer.orbital_kind
    index = kind.findData('nbo')
    assert index > 0 and kind.isEnabled() and kind.model().item(index).isEnabled()  # no Multiwfn needed
    assert window.nbo_panel.analysis is None
    kind.setCurrentIndex(index)  # chosen: computed here, as «Посчитать NBO по орбиталям» of Spectrum
    assert window.nbo_panel.analysis is not None and getattr(drawer.table_set, 'source', '') == 'NBO'
    assert drawer.table_set is not drawer.orbital_set
    row = next(r for r in range(drawer.orbitals_table.rowCount()) if drawer.orbitals_table.item(r, 0).text() == '12')
    assert drawer.orbitals_table.item(row, 3).text() == 'BD(2) C1–C3'
    pages = []
    window.drawer.tab_bar.currentChanged.connect(pages.append)  # never another page on the way (it flickered)
    drawer.orbitals_table.selectRow(row)
    assert drawer.show_orbital() and 'BD(2) C1–C3' in window.surface_source['title']
    assert window.drawer.page() == 'orbitals' and not pages
    kind.setCurrentIndex(kind.findData('canonical'))  # back: the orbitals of the result
    assert drawer.table_set is drawer.orbital_set


def test_the_nbos_of_each_spin(window, app, tmp_path):
    path = _without_nbo('dvb_sp_un.out', tmp_path)
    window.display_output(path.read_text(encoding='utf-8'), path.name, False, str(path))
    drawer = window.density_tool.open_density_drawer(tab=0)
    kind = drawer.orbital_kind
    kind.setCurrentIndex(kind.findData('nbo'))
    keys = [kind.itemData(i) for i in range(kind.count())]
    assert 'nbo:alpha' in keys and 'nbo:beta' in keys and 'nbo' not in keys  # «NBO · α», «NBO · β» once computed
    assert kind.currentData() == 'nbo:alpha' and drawer.table_set.orbitals[0].spin == 'alpha'
    kind.setCurrentIndex(kind.findData('nbo:beta'))
    assert drawer.table_set.orbitals[0].spin == 'beta'


def test_no_nbo_without_coefficients(window, app):
    path = DATA / 'water_mp2.out'  # NBO 7 read from the output: no coefficients — nothing to draw
    window.display_output(path.read_text(encoding='utf-8'), path.name, False, str(path))
    assert window.nbo_spins() == []
