"""«К результату в Спектре» in the corner of the card of Sextant (0.309.0) — the owner, 2026-12-04: «в Секстанте после
расчета сейчас надпись перейти в Компас, но в спектр кнопки нет»."""

from pathlib import Path

from tests.gui_support import *  # noqa: F401,F403


def test_the_card_of_sextant_leads_to_the_result_in_spectrum(window, app):
    arrow = window.to_spectrum_button
    assert window.calc_card.isAncestorOf(arrow) and not arrow.isVisibleTo(window.calc_card)  # no result yet
    path = Path(__file__).parents[1] / 'data' / 'nbo' / 'water_mp2.out'
    window.display_output(path.read_text(encoding='utf-8'), path.name, False, str(path))
    assert arrow.isVisibleTo(window.calc_card)
    window.navigate(1)
    arrow.click()
    assert window.stack.currentIndex() == 2  # Spectrum, with the result of the tab
    window.clear_result()
    assert not arrow.isVisibleTo(window.calc_card)
