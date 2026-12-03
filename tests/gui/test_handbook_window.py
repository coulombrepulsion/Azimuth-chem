"""«Справка → Справочник» (azimuth/handbook_window.py): the tabs, the search, the factor put into the IR spectrum of
Spectrum, «?» at the solvent of Sextant."""

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def test_the_tabs_the_search_and_the_conversion(app):
    from azimuth.handbook_window import TABS, HandbookDialog

    dialog = HandbookDialog(None, 'units')
    assert [dialog.tabs.tabText(i) for i in range(dialog.tabs.count())] == [
        'Единицы и константы', 'Растворители', 'Множители частот', 'Опытные данные', 'Ошибки расчётов',
        'Таблицы характеров', 'Частоты групп (ИК)', 'Сдвиги ЯМР']
    dialog.value.setText('1')
    rows = {dialog.converted.item(r, 0).text(): dialog.converted.item(r, 1).text()
            for r in range(dialog.converted.rowCount())}
    assert rows['эВ'] == '27,21138625' and rows['нм'] == '45,56335253'  # 1 Eh, the decimal comma
    dialog.value.setText('abc')
    assert dialog.converted.rowCount() == 0  # nothing to convert, nothing shown
    dialog.show_tab('solvents')
    dialog.search.setText('вода')
    shown = [r for r in range(dialog.solvents.rowCount()) if not dialog.solvents.isRowHidden(r)]
    assert [dialog.solvents.item(r, 0).text() for r in shown] == ['Вода']
    dialog.search.clear()
    assert not any(dialog.solvents.isRowHidden(r) for r in range(dialog.solvents.rowCount()))
    assert len(TABS) == 8
    # «Ошибки расчётов» (0.249.40): the problems the window of a calculation knows, the repeat of its doctor
    dialog.show_tab('errors')
    rows = [[dialog.errors.item(r, c).text() for c in range(4)] for r in range(dialog.errors.rowCount())]
    scf = next(r for r in rows if r[0].startswith('Самосогласованное поле'))
    assert 'ORCA' in scf[1] and 'Gaussian' in scf[1] and 'SlowConv' in scf[3]
    assert any(r[0].startswith('Есть мнимая частота') and '0,15 Å' in r[3] for r in rows)
    assert any(r[0] == 'Два атома слишком близко друг к другу.' and r[1] == 'Gaussian' for r in rows)
    dialog.search.setText('MPI')
    assert [r for r in range(dialog.errors.rowCount()) if not dialog.errors.isRowHidden(r)]
    dialog.close()


def test_a_factor_chosen_in_the_handbook_goes_into_the_spectrum(window, app):
    chosen = []
    from azimuth.handbook_window import HandbookDialog

    dialog = HandbookDialog(None, 'factors', apply_factor=chosen.append, level=('B3LYP', '6-31G*'))
    assert dialog.apply_button.isVisibleTo(dialog)
    assert dialog.apply_chosen() == 0.960 and chosen == [0.960]
    dialog.close()
    vibrations = window.vibrations
    opened = vibrations.open_factor_table()
    assert opened is window.handbook_dialog and opened.tabs.currentIndex() == 2
    opened.choose_level('HF', 'cc-pVDZ')
    opened.apply_chosen()
    assert abs(vibrations.ir_scale.value() - 0.908) < 1e-9 and vibrations.ir_scale_on.isChecked()
    opened.close()
    without = HandbookDialog(None, 'factors')
    assert not without.apply_button.isVisibleTo(without) and without.apply_chosen() is None  # from the menu: no target
    without.close()


def test_the_solvent_of_sextant_and_the_measured_data(window, app):
    window.navigate(1)
    window.solvent_help.click()
    assert window.handbook_dialog.tabs.currentIndex() == 1  # the solvents
    window.handbook_dialog.close()
    from azimuth.handbook_window import open_handbook

    dialog = open_handbook(window, 'experiment', formula='CH2O')
    assert dialog.formula_url('NIST Chemistry WebBook').endswith('Formula=CH2O&NoIon=on&Units=SI')
    dialog.close()


def test_the_character_tables(app):
    from azimuth.handbook_window import HandbookDialog

    dialog = HandbookDialog(None, 'characters')
    assert dialog.tabs.tabText(dialog.tabs.currentIndex()) == 'Таблицы характеров'
    dialog.group.setCurrentText('C2v')
    headers = [dialog.characters.horizontalHeaderItem(c).text() for c in range(dialog.characters.columnCount())]
    assert headers == ['C2v', 'E', 'C₂', 'σv(xz)', "σv'(yz)", 'Функции']
    assert [dialog.characters.item(3, c).text() for c in range(6)] == ['B2', '1', '−1', '−1', '1', 'y, Rx']
    assert 'h = 4' in dialog.reduced.text() and 'A1 + B1 + B2' in dialog.reduced.text()
    dialog.chi.setText('9 -1 3 1')  # the coordinates of the atoms of water in the plane xz
    dialog.reduce_characters()
    assert dialog.reduced.text() == 'Γ = 3A1 + A2 + 3B1 + 2B2'
    dialog.chi.setText('1 1')
    dialog.reduce_characters()
    assert 'по одному на класс' in dialog.reduced.text()
    dialog.chi.setText('a b c d')
    dialog.reduce_characters()
    assert dialog.reduced.text() == 'Характеры — числа через пробел.'
    dialog.group.setCurrentText('Oh')
    assert dialog.characters.rowCount() == 10 and dialog.characters.columnCount() == 12
    dialog.search.setText('T1u')
    shown = [r for r in range(dialog.characters.rowCount()) if not dialog.characters.isRowHidden(r)]
    assert [dialog.characters.item(r, 0).text() for r in shown] == ['T1u']
    dialog.search.setText('')
    # a complex pair as Cotton prints it: two rows with ε; reduced as one real E
    dialog.group.setCurrentText('C3')
    rows = [[dialog.characters.item(r, c).text() for c in range(5)] for r in range(dialog.characters.rowCount())]
    assert rows == [['A', '1', '1', '1', 'z, Rz'], ['E', '1', 'ε', 'ε*', '(x, y), (Rx, Ry)'], [' ', '1', 'ε*', 'ε', ' ']]
    assert 'ε = exp(2πi/3)' in dialog.reduced.text() and 'A + E' in dialog.reduced.text()
    dialog.chi.setText('3 0 0')  # x, y, z
    dialog.reduce_characters()
    assert dialog.reduced.text() == 'Γ = A + E'
    dialog.group.setCurrentText('Ih')
    assert dialog.characters.item(1, 2).text() == '½(1+√5)' and dialog.characters.rowCount() == 10
    dialog.group.setCurrentText('D∞h')  # infinitely many classes: no reduction
    assert not dialog.chi.isEnabled() and dialog.characters.item(0, 0).text() == 'Σg⁺'
    dialog.group.setCurrentText('C2v')
    assert dialog.chi.isEnabled()
    assert dialog.group.count() == 49


def test_the_group_frequencies_and_the_nmr_shifts(app):
    from azimuth.handbook_window import HandbookDialog

    dialog = HandbookDialog(None, 'ir')
    shown = lambda t: [t.item(r, 0).text() for r in range(t.rowCount()) if not t.isRowHidden(r)]  # noqa: E731
    shown_rows = lambda t, name: next(r for r in range(t.rowCount()) if t.item(r, 0).text() == name)  # noqa: E731
    dialog.search.setText('2230')  # a number: the groups whose range holds it
    assert shown(dialog.ir) == ['Si–H', 'C≡N', 'C≡C внутренняя']
    dialog.search.setText('C=O кетонов')  # a text: as in the other tabs
    assert shown(dialog.ir) == ['C=O кетонов']
    dialog.search.setText('3290')  # «≈3300»: within 20 cm⁻¹
    assert '≡C–H' in shown(dialog.ir)
    assert dialog.ir.item(shown_rows(dialog.ir, '≡C–H'), 2).text() == '≈3300'
    dialog.search.clear()
    dialog.show_tab('nmr')
    dialog.search.setText('217,5')  # the decimal comma read too
    assert [dialog.nmr.item(r, 1).text() for r in range(dialog.nmr.rowCount())
            if not dialog.nmr.isRowHidden(r)] == ['C=O кетонов']
    assert [dialog.nmr_solvents.item(0, c).text() for c in range(4)] == ['CDCl₃', '7,26', '77,16', '1,56']
    assert dialog.nmr_solvents.item(6, 2).text() == '29,84; 206,26'  # acetone-d₆: two signals, the comma decimal
