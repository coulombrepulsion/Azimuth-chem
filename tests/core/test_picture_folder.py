"""The folder of the pictures of Azimuth (azimuth/picture_folder.py, 0.309.0) — the owner, 2026-12-04: «отдельную папку
в программе, куда автоматически будут сохраняться скриншоты программы или картинки» → «Сразу в папку», «Одна общая»."""

from datetime import datetime
from pathlib import Path

from azimuth import defaults, file_dialogs, picture_folder


def test_the_default_folder_beside_the_projects(tmp_path):
    assert picture_folder.default_folder(tmp_path, windows=False) == tmp_path / 'Documents' / 'Azimuth' / 'Картинки'
    assert picture_folder.default_folder(tmp_path, windows=True) == tmp_path / 'Documents' / 'Azimuth' / 'Pictures'


def test_a_picture_never_overwrites_another(tmp_path, monkeypatch):
    monkeypatch.setenv(picture_folder.ENV, str(tmp_path / 'pictures'))
    defaults.put('pictures_folder', '')
    first = picture_folder.target('ir.png', '.svg')  # the suffix asked for, the name kept
    assert first == tmp_path / 'pictures' / 'ir.svg' and first.parent.is_dir()
    first.write_text('<svg/>')
    now = datetime(2026, 12, 4, 9, 30, 15)
    second = picture_folder.target('ir', '.svg', now=now)
    assert second.name == 'ir-20261204-093015.svg'
    second.write_text('<svg/>')
    assert picture_folder.target('ir', '.svg', now=now).name == 'ir-20261204-093015-2.svg'
    assert picture_folder.target('a/b: c?', '.png').name == 'b_ c_.png'  # no folder, no forbidden letters


def test_the_folder_chosen_and_the_format_of_the_plots(tmp_path):
    try:
        defaults.put('pictures_folder', str(tmp_path / 'mine'))
        assert picture_folder.folder() == tmp_path / 'mine'
        assert picture_folder.plot_suffix() == '.svg'  # vectors by default
        defaults.put('pictures_plot_format', 'png')
        assert picture_folder.plot_suffix() == '.png'
        defaults.put('pictures_plot_format', 'bmp')  # not offered: the default
        assert picture_folder.plot_suffix() == '.svg'
    finally:
        defaults.put('pictures_folder', '')
        defaults.put('pictures_plot_format', 'svg')


def test_a_save_window_of_a_picture_starts_in_the_folder(tmp_path, monkeypatch):
    # the exports that offer a table too keep their window: it starts among the pictures
    monkeypatch.setenv(picture_folder.ENV, str(tmp_path / 'pictures'))
    home = Path.home()
    assert file_dialogs.start(str(home / 'Azimuth-IR.svg'), None, 'save') == str(tmp_path / 'pictures' / 'Azimuth-IR.svg')
    assert file_dialogs.start('nmr.png', None, 'save') == str(tmp_path / 'pictures' / 'nmr.png')
    elsewhere = str(tmp_path / 'other' / 'map.svg')
    assert file_dialogs.start(elsewhere, None, 'save') == elsewhere  # a folder given on purpose stays
    assert file_dialogs.start('table.csv', None, 'save') != str(tmp_path / 'pictures' / 'table.csv')
