"""«Что это?» of the input file and the cards of the method and the basis set in Sextant (azimuth/text_editor.py
CodeEdit.help_at, modules/sextant/job_dialogs.py FamilyPicker.cards, modules/sextant/keyword_help.py). Offscreen:
what the menus and the popups hold, not how they look."""

from PySide6.QtGui import QContextMenuEvent
from PySide6.QtWidgets import QApplication, QLabel

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def _at(edit, position):
    cursor = edit.textCursor()
    cursor.setPosition(position)
    edit.setTextCursor(cursor)
    return edit.cursorRect().center()


def test_what_is_it_in_the_editor_of_the_input(window, app):
    from azimuth.ui_windows import _HelpPopup

    edit = window.preview
    assert edit.help_at is not None
    edit.setPlainText('! B3LYP D3BJ def2-SVP Opt TightSCF\n* xyz 0 1\n')
    point = _at(edit, len('! B3LYP D3BJ def2-SVP Opt Tig'))
    word, text = edit.word_help(point)
    assert word == 'TightSCF' and '10⁻⁸' in text and 'faccts.de' in text
    edit.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Reason.Mouse, point, edit.viewport().mapToGlobal(point)))
    menu = edit._context_menu
    first = menu.actions()[0]
    assert first.objectName() == 'whatIsIt' and 'TightSCF' in first.text()
    first.trigger()
    QApplication.processEvents()
    popup = _HelpPopup.shown[0]
    assert 'TightSCF' in popup.findChildren(QLabel)[0].text()
    popup.close()
    menu.close()
    assert edit.word_help(_at(edit, len('! B3LYP D3BJ def2-SVP Opt TightSCF\n* x'))) is None  # «xyz»: no card
    point = _at(edit, 3)
    assert edit.word_help(point)[0] == 'B3LYP'  # the method — its card


def test_the_cards_of_the_method_and_the_basis(window):
    for picker in (window.method_picker, window.basis_picker):
        assert picker.cards is not None
        card = picker.card_of(picker.combo.currentData())
        assert picker.combo.currentText() and '<b>' in card and 'Тип:' in card
    menu = window.method_picker.build_menu()
    menus = [menu] + [a.menu() for a in menu.actions() if a.menu()]
    tips = [a.toolTip() for m in menus for a in m.actions() if not a.menu() and 'Тип:' in a.toolTip()]
    assert len(tips) >= 10  # every method of the program has its card in the menu
    menu.close()
