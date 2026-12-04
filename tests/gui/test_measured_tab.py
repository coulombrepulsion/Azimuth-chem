"""«Опыт» of Spectrum, 0.310.0 — the owner, 2026-12-04: «при открытии вкладки Опыт чтоб автоматически запускался поиск
по соответствующей молекуле. И чтобы надпись об отсутствии данных была в центре… картинку добавить, и анимацию поиска
опытных данных» (in the style of the pictures of states, not Quill)."""

import threading
import time
from pathlib import Path

from tests.gui_support import *  # noqa: F401,F403

DVB = Path(__file__).parents[1] / 'data' / 'psi4' / 'dvb_ir_rhf_psi4-1.7.out'


def _wait(panel, app, seconds=5):
    deadline = time.monotonic() + seconds
    while panel.busy and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()


def test_the_tab_opened_searches_by_itself_and_says_what_it_found(window, app):
    tabs, panel = window.result_tabs, window.measured_panel
    panel.cached_function = lambda molecule: None
    asked, gate = [], threading.Event()

    def slow(molecule):
        asked.append(molecule.formula)
        gate.wait(5)
        return None

    panel.search_function = slow
    window.display_output(DVB.read_text(encoding='utf-8'), DVB.name, False, str(DVB))
    window.navigate(2)
    window.resize(1200, 800)
    window.show()
    app.processEvents()
    assert not asked and panel.empty.kind == 'ready'  # not opened: no network yet
    tabs.setCurrentIndex(window.measured_tab)
    deadline = time.monotonic() + 3
    while not asked and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert asked and panel.busy and panel.empty.kind == 'searching' and panel.empty.picture.moving()
    first = panel.empty.picture.lens_x()
    deadline = time.monotonic() + 0.6
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.02)
    assert panel.empty.picture.lens_x() != first  # the lens glides over the spectrum
    gate.set()
    _wait(panel, app)
    assert panel.empty.kind == 'none' and not panel.empty.picture.moving()
    assert panel.empty.headline.text() == 'Опытных данных нет' and panel.search_button.text() == 'Искать снова'
    middle = panel.empty.headline.mapTo(panel, panel.empty.headline.rect().center())
    assert abs(middle.x() - panel.width() / 2) < 40  # the line in the middle, not at the side
    tabs.setCurrentIndex(0)
    tabs.setCurrentIndex(window.measured_tab)
    app.processEvents()
    assert len(asked) == 1  # once per result; «Искать снова» asks again
    panel.search_button.click()
    _wait(panel, app)
    assert len(asked) == 2


def test_a_page_without_values_and_a_failed_network(window, app):
    panel = window.measured_panel
    panel.cached_function = lambda molecule: None
    window.display_output(DVB.read_text(encoding='utf-8'), DVB.name, False, str(DVB))
    # ferrocene: a page of CCCBDB with its connectivity only
    panel.search_function = lambda molecule: {'key': 'cccbdb-102545', 'cas': '102-54-5', 'formula': 'C10H10Fe',
                                              'name': {}, 'fundamentals': [], 'harmonic': [], 'bonds': [],
                                              'dipole_debye': None, 'ie_ev': None, 'hf298_kj': None, 'online': True}
    assert panel.search()
    _wait(panel, app)
    assert panel.empty.kind == 'empty' and 'измерений на ней нет' in panel.empty.text.text()
    assert panel.cards.isHidden() and 'casno=102545' in panel.source.text()

    def fail(molecule):
        raise ValueError('Поиск в CCCBDB не удался: нет связи. Проверьте интернет и попробуйте ещё раз.')

    panel.search_function = fail
    assert panel.search()
    _wait(panel, app)
    assert panel.empty.kind == 'error' and 'нет связи' in panel.empty.text.text()
    assert panel.search_button.text() == 'Повторить' and panel.empty.headline.text() == 'Нет связи с CCCBDB'


def test_the_pictures_of_the_tab(app):
    from azimuth import state_icons

    for name in ('measured', 'measured-none'):
        assert not state_icons.pixmap(name, 48).isNull()
