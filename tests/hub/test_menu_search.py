# ruff: noqa: F811 — the fixtures app and hub are imported from test_hub
"""Hub/menu_search.py — the search of «Справка» (the magnifier of the side panel removed in 0.368.0), its results, the item
shown."""

from tests.hub.test_hub import app, hub  # noqa: F401 — the fixtures


def _helps(hub):
    """«Справка» of the header: the field of the search at its top (0.365.0) — the only search since 0.368.0."""
    from azimuth.i18n import to_source

    helps = next(b.menu() for b in hub.header.menu_buttons if to_source(b.text()) == 'Справка')
    assert hasattr(helps, 'search_field') and not hasattr(hub.header, 'search_button')
    return helps


def _results(helps):
    return [a for a in helps.actions() if a.property('menuSearchResult')]


def test_the_search_of_the_help_finds_a_menu_item_and_shows_it(hub):
    from hub import menu_search

    hub.show_section('crystal', animate=False)
    found = menu_search.find(menu_search.entries(hub.header, hub.studio), 'хиршфельд')
    labels = [e.label() for e in found]
    assert any(label.endswith('Межмолекулярные взаимодействия ▸ Поверхность Хиршфельда…') for label in labels)
    assert menu_search.find(menu_search.entries(hub.header), 'КОНТАКТЫ водородные')  # case ignored, the words in any order
    assert menu_search.find(menu_search.entries(hub.header), '') == []
    helps = _helps(hub)
    field = helps.search_field
    field.setText('vc-relax')  # the words of the tooltips and of the paths count too
    field.setText('поверхность хиршфельда')
    assert _results(helps) and 'Поверхность Хиршфельда' in _results(helps)[0].text()
    entry = next(e for e in found if e.title.startswith('Поверхность Хиршфельда'))
    last = menu_search.reveal(hub.header, entry, step=0)
    assert last is not None and entry.action in last.actions()
    for _ in range(20):
        from PySide6.QtWidgets import QApplication

        QApplication.processEvents()
    assert last.activeAction() is entry.action or last.isVisible()
    for button in hub.header.menu_buttons:
        button.menu().close()
    field.setText('такого пункта нет нигде')
    assert _results(helps) == []
    field.clear()


def test_a_result_shows_the_icon_of_its_button(hub, app):
    # 0.248.5 (the owner: «чтобы в поиске помимо текста если это кнопка какая-то, то была иконка рядом»); in the
    # results of «Справка» since 0.368.0
    from hub import menu_search

    hub.show_section('compass', animate=False)
    hub.show()
    app.processEvents()
    helps = _helps(hub)
    helps.search_field.setText('приблизить')  # the button «Приблизить» with its magnifier
    shown = list(zip(helps.search_found, _results(helps)))
    with_icon = [(entry, action) for entry, action in shown if menu_search.picture_of(entry) is not None]
    assert with_icon and all(not action.icon().isNull() for _, action in with_icon)
    assert all(action.icon().isNull() for entry, action in shown if menu_search.picture_of(entry) is None)
    helps.search_field.clear()


def test_the_search_finds_the_buttons_of_the_window(hub):
    from hub import menu_search

    hub.show_section('crystal', animate=False)
    hub.studio.show()
    found = menu_search.find(menu_search.entries(hub.header, hub.studio), 'Результаты расчётов')
    assert any(e.widget is hub.studio.crystal_results_button or e.action is not None for e in found)


def test_no_magnifier_in_the_side_panel_and_ctrl_question_opens_help(hub, app):
    # 0.368.0, the owner: «поиск из левой панели можно убрать, раз он теперь в справке»
    hub.show_section('compass', animate=False)
    hub.show()
    app.processEvents()
    assert not hasattr(hub, 'search')
    from hub import menu_search

    assert not hasattr(menu_search, 'SidebarSearch') and menu_search.picture_of
    helps = _helps(hub)
    hub.help_search_shortcut.activated.emit()  # Ctrl+Shift+/ (⌘? on the Mac)
    for _ in range(10):
        app.processEvents()
    assert helps.isVisible()
    helps.close()
