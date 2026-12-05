"""The menus of a section that do not fit into the header go into «⋯» (hub/header.py, 0.344.0)."""

import time

from PySide6.QtWidgets import QApplication


def _settle(app, seconds=0.3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()


def test_the_menus_that_do_not_fit_go_into_more():
    from hub.window import HubWindow

    app = QApplication.instance() or QApplication([])
    window = HubWindow()
    window.show()
    try:
        window.show_section('compass', animate=False)
        _settle(app)
        header = window.header
        titles = [b.text() for b in header.menu_buttons]
        assert len(titles) == 10 and header.fit_menus(10_000) == [] and not header.more_button.isVisibleTo(header)
        moved = header.fit_menus(400)  # a narrow row: the last menus into «⋯», in their order, none lost
        assert moved and moved == titles[len(titles) - len(moved):]
        assert [a.text() for a in header.more_menu.actions()] == moved
        assert header.more_button.isVisibleTo(header)
        assert all(b.isVisibleTo(header) for b in header.menu_buttons[:len(titles) - len(moved)])
        assert header.fit_menus(10_000) == [] and not header.more_menu.actions()
        window.show_section('spectrum', animate=False)  # another section: its own buttons, «⋯» after them
        _settle(app)
        row = header.menu_row
        widgets = [row.itemAt(k).widget() for k in range(row.count())]
        assert widgets[:len(header.menu_buttons)] == header.menu_buttons
        assert widgets[len(header.menu_buttons)] is header.more_button
    finally:
        window.close()
