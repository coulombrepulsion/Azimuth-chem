"""docs/manual/places.json — the items of the menus of every section in every language, for the links of the manual.

§1 PURPOSE
    tools/manual_pdf.py turns a path quoted in the manual («Расчёт → Цепочка расчётов») into a link azimuth://menu/…
    only when the program has that item (hub/places.py §2.3). The book is made where the window of the program may not
    be built, so the items are written down here, from the program itself.
§2 ALGORITHM
    For every language a process of its own (the language of the texts is chosen once, before the window is built):
    the window of the program without a screen, with settings and projects of its own in a temporary folder; every
    section of hub.places.SECTIONS shown in turn and the items of its menus read (hub.places.menu_keys).
§4 SPECIFICATION
    python tools/menu_places.py [--check]   — writes docs/manual/places.json; --check: exit 1 when it would change.
    collect(lang) -> {section: {Russian path: shown path}} (in the process that calls it).
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'docs' / 'manual' / 'places.json'
LANGUAGES = ('ru', 'en', 'zh')


def collect(lang):
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    scratch = Path(tempfile.mkdtemp(prefix='azimuth-places-'))
    os.environ['AZIMUTH_SETTINGS_FILE'] = str(scratch / 'settings.ini')
    os.environ['AZIMUTH_LOG_DIR'] = str(scratch / 'logs')
    os.environ['AZIMUTH_PROJECTS_DIR'] = str(scratch / 'projects')
    os.environ.setdefault('AZIMUTH_NO_VTK', '1')
    (scratch / 'logs').mkdir()
    (scratch / 'projects').mkdir()
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QDialog, QMenu, QMessageBox

    QDialog.exec = lambda self, *a, **k: 0
    QMenu.exec = lambda self, *a, **k: None
    for name in ('information', 'warning', 'critical', 'question', 'about'):
        setattr(QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.StandardButton.No))
    from azimuth import i18n
    from azimuth.app import STYLE
    from hub import places
    from hub.window import HubWindow

    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    i18n.set_language(lang)
    preferences = QSettings(str(scratch / 'hub.ini'), QSettings.Format.IniFormat)
    preferences.setValue('hub_language', lang)
    hub = HubWindow('compass', preferences=preferences)
    if lang != 'ru':
        hub.set_language(lang)
    hub.resize(1440, 900)
    hub.show()
    found = {}
    for section in places.SECTIONS:
        hub.show_section(section, animate=False)
        for _ in range(20):
            app.processEvents()
        found[section] = dict(sorted(places.menu_keys(hub.header).items()))
    return found


def gather():
    data = {}
    for lang in LANGUAGES:
        # the child prints the menus in UTF-8 on every system: on Windows its stdout was cp1252 and the Russian paths
        # could not be printed (GitHub, windows-latest: «menu_places ru» failed)
        env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
        # a second try, and the trace of a crash: on GitHub (windows-latest) «menu_places en» once ended with an error
        # code and not a word on stderr — the window of Qt fell in its own code, which a second process does not repeat
        for attempt in (1, 2):
            done = subprocess.run([sys.executable, '-X', 'faulthandler', str(Path(__file__).resolve()), '--one', lang],
                                  cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace',
                                  timeout=600, env=env)
            found = _printed(done.stdout)
            # the menus printed whole count even when the process fell after them: on GitHub (windows-latest, 0.309.0)
            # «menu_places en» printed all its places and then ended with an access violation in an event filter of
            # the window as Windows took the process down (os._exit) — nothing of the result was lost
            if found is not None:
                break
        else:
            raise RuntimeError(f'menu_places {lang}: code {done.returncode:#x}\n{done.stdout[-500:]}\n{done.stderr[-2000:]}')
        data[lang] = found
    return data


def _printed(stdout):
    """The places printed by a child (its last line, a whole JSON object), or None."""
    lines = (stdout or '').strip().splitlines()
    if not lines:
        return None
    try:
        found = json.loads(lines[-1])
    except ValueError:
        return None
    return found if isinstance(found, dict) and found else None


def text_of(data):
    return json.dumps(data, ensure_ascii=False, indent=1) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--one', choices=LANGUAGES, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.one:
        print(json.dumps(collect(args.one), ensure_ascii=False), flush=True)
        os._exit(0)  # the window is not closed the long way: nothing here is to be saved
    text = text_of(gather())
    if args.check:
        old = OUT.read_text(encoding='utf-8') if OUT.is_file() else ''
        print('places.json is current' if old == text else 'places.json is older than the menus')
        return 0 if old == text else 1
    OUT.write_text(text, encoding='utf-8')
    print(f'{OUT}: written')
    return 0


if __name__ == '__main__':
    sys.exit(main())
