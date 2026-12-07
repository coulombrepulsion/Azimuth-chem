"""Long tooltips in a column (azimuth/tooltips.py, 0.365.0).

Oracle: the owner's screenshot (2026-12-07) — the tooltip of «Длины связей по CSD…» one line across the screen.
"""

from PySide6.QtCore import QEvent, QPoint
from PySide6.QtGui import QHelpEvent
from PySide6.QtWidgets import QApplication, QMenu, QPushButton, QToolTip

from azimuth import tooltips

LONG_TIP = ('Каждая связь против средней длины связи того же типа в кристаллах (CSD): органические — по Аллену '
            '(1987), металл–лиганд — по Орпену (1989); z = (r − d)/σ, необычные выделяются на модели')


def test_a_long_plain_tooltip_becomes_a_column_and_a_short_one_stays():
    assert tooltips.column('Коротко') is None
    assert tooltips.column('<b>' + 'x' * 200 + '</b>') is None  # rich text lays itself out
    wrapped = tooltips.column(LONG_TIP + '\n\nВторой абзац')
    assert f'width="{tooltips.WIDTH}"' in wrapped and wrapped.count('<p ') == 2 and 'Аллену' in wrapped


def test_the_filter_shows_the_column_for_a_widget_and_a_menu_item(monkeypatch):
    app = QApplication.instance()
    tooltips.install(app)
    shown = []
    monkeypatch.setattr(QToolTip, 'showText', lambda *args: shown.append(args[1]))
    button = QPushButton('CSD')
    button.setToolTip(LONG_TIP)
    button.show()
    event = QHelpEvent(QEvent.Type.ToolTip, QPoint(2, 2), button.mapToGlobal(QPoint(2, 2)))
    assert app._azimuth_tooltips.eventFilter(button, event) and 'table' in shown[-1]
    button.setToolTip('Коротко')
    assert not app._azimuth_tooltips.eventFilter(button, event)
    menu = QMenu()
    menu.setToolTipsVisible(True)
    item = menu.addAction('Длины связей по CSD…')
    item.setToolTip(LONG_TIP)
    plain = menu.addAction('Без подсказки')
    menu.popup(QPoint(100, 100))
    QApplication.processEvents()
    at = menu.actionGeometry(item).center()
    assert app._azimuth_tooltips.eventFilter(menu, QHelpEvent(QEvent.Type.ToolTip, at, menu.mapToGlobal(at)))
    assert 'Орпену' in shown[-1]
    at = menu.actionGeometry(plain).center()
    assert not app._azimuth_tooltips.eventFilter(menu, QHelpEvent(QEvent.Type.ToolTip, at, menu.mapToGlobal(at)))
    menu.close()
    button.close()
