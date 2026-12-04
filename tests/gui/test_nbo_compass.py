"""The page «NBO» of the drawer of Compass (modules/compass/panels/nbo_page.py, 0.309.0) — the owner, 2026-12-04: «А как
NBO в компасе посмотреть?» → «Сделай»; «все, что можно наложить на модель — должно быть в Компасе»."""

from pathlib import Path

from tests.gui_support import *  # noqa: F401,F403

DATA = Path(__file__).parents[1] / 'data'


def test_the_nbo_of_the_output_on_the_page_of_compass(window, app):
    path = DATA / 'nbo' / 'water_mp2.out'
    window.display_output(path.read_text(encoding='utf-8'), path.name, False, str(path))
    drawer, page = window.drawer, window.nbo_page
    assert drawer.nbo_on and drawer.set_page('nbo') == 'nbo'
    assert page.table.rowCount() == 5 and page.table.item(0, 0).text().startswith('1. ')  # the Lewis ones
    page.kind.setCurrentIndex(1)
    assert page.table.rowCount() == 2 and page.table.item(0, 0).text().startswith('BD(1) O1–H2 → ')
    assert page.table.item(0, 1).text() == '1.20'
    assert 'NBO 7.0' in page.summary.text() and page.threshold.isVisibleTo(page)
    page.table.selectRow(0)
    assert page.model_button.isVisibleTo(page) and not page.model_button.isEnabled()  # no coefficients in the output
    assert 'без коэффициентов' in page.hint.text()
    other = DATA / 'psi4' / 'dvb_ir_rhf_psi4-1.7.out'
    window.display_output(other.read_text(encoding='utf-8'), other.name, False, str(other))
    assert not drawer.nbo_on and drawer.page() != 'nbo'  # a result without NBO: the page goes


def test_nbo_computed_and_drawn_from_compass(window, app, tmp_path):
    text = (DATA / 'nbo' / 'dvb_sp.out').read_text(encoding='utf-8')
    path = tmp_path / 'dvb_sp.out'
    path.write_text(text.replace('N A T U R A L', 'N.A.T.U.R.A.L'), encoding='utf-8')  # its own NBO unreadable
    window.display_output(path.read_text(encoding='utf-8'), path.name, False, str(path))
    drawer, page = window.drawer, window.nbo_page
    assert drawer.nbo_on and page.compute_button.isVisibleTo(page) and not page.table.isVisibleTo(page)
    drawer.set_page('nbo')
    analysis = page.compute()
    assert analysis is not None and analysis.version == 'Азимут' and not page.compute_button.isVisibleTo(page)
    assert window.nbo_panel.analysis is analysis  # one analysis: the tables of Spectrum are the same
    # the natural charges at the atoms, and off again
    assert page.charges_button.isEnabled()
    page.charges_button.setChecked(True)
    assert window.overlay_choice['atom'] == 'npa'
    page.charges_button.setChecked(False)
    assert window.overlay_choice['atom'] is None
    # the π bond C1=C3 (number 12) on the model; the drawer stays on «NBO»
    row = next(r for r in range(page.table.rowCount()) if page.table.item(r, 0).text().startswith('12. '))
    page.table.selectRow(row)
    assert page.model_button.isEnabled() and not page.acceptor_button.isVisibleTo(page)
    assert page.show_on_model() and window.surface_source['kind'] == 'orbital'
    assert 'BD(2) C1–C3' in window.surface_source['title'] and drawer.page() == 'nbo'
    page.kind.setCurrentIndex(1)  # the strongest E(2): its acceptor
    page.table.selectRow(0)
    assert page.table.item(0, 1).text() == '23.46' and page.chosen('acceptor') == 37
    assert page.show_on_model('acceptor') and 'BD*(2) C1–C3' in window.surface_source['title']
