"""Pictures saved at once into the folder of the pictures of Azimuth (0.309.0) and the lines of the tree of the
surfaces of Compass (TreeLines, 0.309.0)."""

from pathlib import Path

from tests.gui_support import *  # noqa: F401,F403


def test_a_snapshot_goes_into_the_folder_without_a_window(window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    from azimuth import defaults, picture_folder, picture_export
    from azimuth.ui import ask_picture_path

    monkeypatch.setenv(picture_folder.ENV, str(tmp_path / 'pictures'))
    asked = []
    monkeypatch.setattr(QFileDialog, 'getSaveFileName', staticmethod(lambda *a, **k: asked.append(a) or ('', '')))
    path = ask_picture_path(None, 'Снимок', 'Azimuth-1', '.png')
    assert path == tmp_path / 'pictures' / 'Azimuth-1.png' and not asked
    assert picture_export.ask(None, 'brillouin.png') == str(tmp_path / 'pictures' / 'brillouin.svg') and not asked
    window.opening_tool.load_smiles('O')
    saved = window.view_tool.save_document('.svg')  # «Рисунок SVG (векторный)» of the camera: no window either
    assert saved.parent == tmp_path / 'pictures' and saved.read_text(encoding='utf-8').startswith('<?xml') and not asked
    try:
        defaults.put('pictures_ask', True)  # «Спрашивать, куда сохранять»: the window, as before
        assert ask_picture_path(None, 'Снимок', 'Azimuth-2', '.png') is None and len(asked) == 1
        assert picture_export.ask(None, 'brillouin.png') is None and len(asked) == 2
    finally:
        defaults.put('pictures_ask', False)
        window.dirty = False
        for d in window.all_documents():
            d.dirty = False


def test_the_settings_and_the_menu_of_the_folder(window, tmp_path, monkeypatch):
    from azimuth import defaults, picture_folder
    from azimuth.settings_dialog import SettingsDialog

    opened = []
    monkeypatch.setattr(picture_folder, 'open_folder', lambda: opened.append(1) or tmp_path)
    dialog = SettingsDialog(window, focus='pictures')
    try:
        assert dialog.choose_pictures_folder(str(tmp_path / 'mine')) == str(tmp_path / 'mine')
        assert defaults.get('pictures_folder') == str(tmp_path / 'mine') and dialog.pictures_folder.text() == str(
            tmp_path / 'mine')
        dialog.pictures_open.click()
        assert opened
        dialog.reset('pictures')
        assert defaults.get('pictures_folder') == '' and not defaults.get('pictures_ask')
    finally:
        defaults.put('pictures_folder', '')
        dialog.close()
    menu = window.picture_tool.snapshot_menu()  # the camera of the model
    assert any(a.text() == 'Открыть папку картинок' for a in menu.actions())


def test_the_leaves_hang_on_the_lines_of_their_branch(app):
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QTreeWidgetItem

    from modules.compass.panels.widgets import TreeLines

    tree = TreeLines()
    tree.setHeaderHidden(True)
    tree.setIndentation(16)
    head = QTreeWidgetItem(['Плотность'])
    for name in ('rho', 'gradient', 'laplacian'):
        head.addChild(QTreeWidgetItem([name]))
    tree.addTopLevelItem(head)
    head.setExpanded(True)
    tree.resize(220, 160)
    tree.show()
    app.processEvents()
    image = tree.viewport().grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    rect = tree.visualItemRect(head.child(1))
    line = QColor(TreeLines.LINE[tree._dark()])
    x = 16 // 2  # the column of the branch: the line of its leaves
    column = [QColor(image.pixel(x, y)) for y in range(rect.top(), rect.bottom())]
    assert sum(1 for c in column if abs(c.red() - line.red()) < 12 and abs(c.blue() - line.blue()) < 12) >= rect.height() - 2
    last = tree.visualItemRect(head.child(2))  # └ — the line stops at the middle of the last leaf
    below = QColor(image.pixel(x, last.bottom() - 1))
    assert abs(below.red() - line.red()) > 12 or abs(below.blue() - line.blue()) > 12
    tree.close()
