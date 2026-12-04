"""The folder of the pictures of Azimuth: snapshots of the model and pictures of plots go there at once, no window.

§1 PURPOSE
    The owner, 2026-12-04: «предлагаю сделать отдельную папку в программе, куда автоматически будут сохраняться
    скриншоты программы или картинки, которые пользователь сохраняет» → «Сразу в папку», «Одна общая». A snapshot
    (PNG, GIF, SVG, PDF of the model), a picture of a plot (IR, UV-Vis, maps, the fingerprint…) is written into
    «Документы/Azimuth/Картинки» (Windows: «Documents\\Azimuth\\Pictures») under its name and the time, and the window
    says where; «Настройки → Снимки» has the folder («Выбрать…», «Открыть»), «Спрашивать, куда сохранять» (the window of
    saving as before) and the format of the plots (SVG, PDF or PNG). An export that offers a table too (CSV) keeps its
    window — it starts in this folder (azimuth/file_dialogs.py).
§2 ALGORITHM
    folder(): the folder chosen (defaults 'pictures_folder') when it is set, else AZIMUTH_PICTURES_DIR (the tests),
    else the default one — made when it can be,
    else a folder that can be written to (project_folders.writable_root, as the projects). target(name, suffix): the
    folder made, the name cleaned of the characters a system forbids; a file that exists is never overwritten — the time
    is added, then a number. ask_each_time() — defaults 'pictures_ask'. plot_suffix() — '.svg' | '.pdf' | '.png' of
    defaults 'pictures_plot_format'. is_picture(path) — a suffix of a picture. announce(parent, path) — where it went,
    once it is written. open_folder() — the folder in Finder / Explorer.
§4 SPECIFICATION
    ENV = 'AZIMUTH_PICTURES_DIR'; NAMES = ('Картинки', 'Pictures'); SUFFIXES; default_folder(home=None, windows=None)
    -> Path; folder() -> Path; target(name, suffix, now=None) -> Path; announce(parent, path); ask_each_time() -> bool;
    plot_suffix() -> str; is_picture(path) -> bool; open_folder() -> Path.
§7 TESTS
    tests/core/test_picture_folder.py; tests/gui/test_vector_pictures.py.
"""

import re
from datetime import datetime
from pathlib import Path

ENV = 'AZIMUTH_PICTURES_DIR'  # the folder for the tests (tests/conftest.py), a deployment
NAMES = ('Картинки', 'Pictures')  # macOS, Linux; Windows (Latin names there, as the projects)
SUFFIXES = ('.png', '.svg', '.pdf', '.gif', '.jpg', '.jpeg', '.mp4', '.pov')
FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def default_folder(home=None, windows=None):
    from azimuth import project_folders

    windows = project_folders._windows(windows)
    root = project_folders.documents_folder(home, windows) / 'Azimuth' / NAMES[int(windows)]
    if home is not None:  # a folder asked for a given home (tests): as it is
        return root
    return project_folders.writable_root(root, project_folders.fallback_roots(NAMES[1], windows))


def folder():
    from azimuth import defaults

    import os

    chosen = defaults.get('pictures_folder')
    if chosen:
        return Path(chosen)
    return Path(os.environ[ENV]) if os.environ.get(ENV) else default_folder()


def ask_each_time():
    from azimuth import defaults

    return bool(defaults.get('pictures_ask'))


def plot_suffix():
    from azimuth import defaults

    return '.' + defaults.get('pictures_plot_format')


def is_picture(path):
    return Path(str(path)).suffix.lower() in SUFFIXES


def target(name, suffix, now=None):
    """A new file of the folder: name (without its folder and suffix) + suffix; the time added when such a file
    exists, then a number."""
    place = folder()
    place.mkdir(parents=True, exist_ok=True)
    stem = Path(str(name)).name
    if Path(stem).suffix.lower() in SUFFIXES or Path(stem).suffix.lower() == suffix.lower():
        stem = Path(stem).stem
    stem = FORBIDDEN.sub('_', stem).strip(' .') or 'Azimuth'
    path = place / (stem + suffix)
    if not path.exists():
        return path
    stamp = (now or datetime.now()).strftime('%Y%m%d-%H%M%S')
    path = place / f'{stem}-{stamp}{suffix}'
    number = 2
    while path.exists():
        path = place / f'{stem}-{stamp}-{number}{suffix}'
        number += 1
    return path


def announce(parent, path):
    """After the picture is written (the next turn of the event loop — the caller saves it right after target): «Сохранено
    в папку картинок: name» on the pill of the window when it has one (Compass), else as a tip over the window
    (Spectrum, the windows of plots). Nothing when the file did not appear (the saving failed and said so)."""
    from PySide6.QtCore import QTimer

    def tell():
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QToolTip

        from azimuth.i18n import tr

        if not Path(str(path)).exists():
            return
        text = tr('Сохранено в папку картинок: ') + Path(str(path)).name
        try:
            top = parent.window() if parent is not None else None
        except RuntimeError:  # the window closed meanwhile
            return
        for owner in (parent, top):
            notify = getattr(owner, 'notify', None)
            if callable(notify):
                notify(text, 8000)
                return
        if top is not None and top.isVisible():
            QToolTip.showText(top.mapToGlobal(QPoint(top.width() // 2 - 120, top.height() - 48)), text, top)

    QTimer.singleShot(0, tell)


def open_folder():
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    place = folder()
    place.mkdir(parents=True, exist_ok=True)
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(place)))
    return place
