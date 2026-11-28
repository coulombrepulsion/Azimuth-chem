"""The panels side by side whose widths the user sets (azimuth.ui.side_split, 0.249.33): the shares kept in the
settings and given back at the next start, never a panel narrower than it can be drawn; «Колебания и ИК» — its rows
wrap in a narrow column instead of being cut (the owner's Mac, 2026-11-28)."""

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QLabel, QWidget

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def test_the_shares_are_kept_for_the_next_start(app, tmp_path):
    from azimuth.ui import SPLIT_KEY, side_split

    settings = QSettings(str(tmp_path / 's.ini'), QSettings.Format.IniFormat)
    split = side_split('test.pair', QLabel('слева'), QLabel('справа'), (1, 3), settings=settings)
    split.resize(812, 200)
    split.show()
    app.processEvents()
    left, right = split.sizes()
    assert abs(left / (left + right) - 0.25) < 0.01 and not split.childrenCollapsible()
    split.setSizes([500, 300])  # as a drag of the handle
    assert split.save_shares()
    assert settings.value(SPLIT_KEY.format('test.pair')).startswith('0.62')
    again = side_split('test.pair', QLabel('слева'), QLabel('справа'), (1, 3), settings=settings)
    again.resize(1212, 300)  # another window: the same shares
    again.show()
    app.processEvents()
    left, right = again.sizes()
    assert abs(left / (left + right) - 500 / 800) < 0.01
    split.close()
    again.close()


def test_the_columns_of_the_vibrations_are_not_cut(app):
    from modules.spectrum.views.vibrations import VibrationPanel

    panel = VibrationPanel()
    panel.resize(1100, 800)
    panel.show()
    app.processEvents()
    split = panel.split
    assert split.objectName() == 'sideSplit' and not split.childrenCollapsible()
    for sizes in ([900, 188], [200, 888]):  # the handle pulled far to either side
        split.setSizes(sizes)
        app.processEvents()
        for k in range(2):
            child = split.widget(k)
            assert child.width() >= child.minimumSizeHint().width() - 1
        right = split.widget(1)
        for button in (panel.minus_button, panel.plus_button):  # the last buttons of the row are inside the column
            corner = button.mapTo(right, button.rect().bottomRight())
            assert corner.x() <= right.width() and corner.y() <= right.height()
    panel.close()
