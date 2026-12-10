"""«Инструменты → Скрипты Python» of Compass: the user's own scripts in Python run on the structure of the tab.

§1 PURPOSE
    The roadmap, «Чего нет по сравнению с Chemcraft и Avogadro», 6: extensions of the user in Python — what Chemcraft
    does with its macros and Avogadro with its Python commands: a builder, a change of the structure, a number counted
    from it, a file written next to it, in a few lines and without changing the program.
§2 ALGORITHM
    The scripts are the *.py files of FOLDER (the folder «Скрипты» next to the folder of the calculations; made, with
    EXAMPLE in it, the first time the menu is opened). The submenu lists them by name (the first line of the docstring
    as the tip) each time it opens, then «Открыть папку скриптов». A script is a Python module with run(azimuth); it is
    loaded anew on every run (importlib, under its own module name) and runs in the program itself — its own code of
    the user, like a macro of Chemcraft, with the modules of the program at hand (from azimuth.core import Atom,
    Molecule). azimuth is a Context: molecule (the structure of the tab, azimuth.core.Molecule), selected (the indices
    of the atoms selected on the model), show(molecule) — the structure into the tab (one step of «Правка →
    Отменить»), message(text), open(path) — a file opened as by «Файл → Открыть», folder; in «Компас · Кристалл»
    (0.375.1, «Кристалл → Скрипты Python») crystal — the crystal of the tab (crystal.Crystal: cell, sites, operations)
    and show_crystal(crystal or CIF text, name) — a crystal opened in a tab (show(molecule) refuses there). What run returns: a text — said
    in the message; a Molecule — shown. An exception of the script is said with the last lines of its traceback; the
    structure stays as it was unless the script showed one before it failed.
§4 SPECIFICATION
    ScriptTool (window.script_tool): folder() -> Path; scripts() -> [Path]; menu() -> QMenu (filled when shown);
    run(path) -> (True | False, text); open_folder(). Context(window port, folder). EXAMPLE_NAME, EXAMPLE.
§7 TESTS tests/gui/test_scripts.py.
§8' ROBUSTNESS
    A script without run, a syntax error, an exception inside run, a return value of another kind: said, nothing breaks.
    A script runs in the thread of the window: a long loop keeps the window busy until it ends.
"""

import importlib.util
import itertools
import traceback
from pathlib import Path

from azimuth.i18n import tr

EXAMPLE_NAME = 'Центр масс в начало координат.py'
EXAMPLE = '''"""Центр масс — в начало координат: сдвигает всю структуру вкладки (пример скрипта Азимута)."""

from dataclasses import replace

from modules.compass.chemistry.structure_tools import AVERAGE


def run(azimuth):
    molecule = azimuth.molecule
    if not molecule.atoms:
        return 'Структуры нет.'
    total = sum(AVERAGE[a.symbol] for a in molecule.atoms)
    centre = [sum(AVERAGE[a.symbol] * getattr(a, k) for a in molecule.atoms) / total for k in 'xyz']
    moved = tuple(replace(a, x=a.x - centre[0], y=a.y - centre[1], z=a.z - centre[2]) for a in molecule.atoms)
    azimuth.show(replace(molecule, atoms=moved))
    return 'Центр масс был в ({:.3f}, {:.3f}, {:.3f}) Å — теперь в начале координат.'.format(*centre)
'''
_NUMBER = itertools.count(1)


class Context:
    """What a script is given (§2)."""

    def __init__(self, window, folder):
        self._window = window  # the port of ScriptTool (WindowPort)
        self.folder = Path(folder)
        self.messages = []

    @property
    def molecule(self):
        return self._window.molecule

    @property
    def selected(self):
        viewer = self._window.viewer
        return tuple(sorted(getattr(viewer, 'selected', ()) or ()))

    def _in_crystal(self):
        return self._window.has('compass_mode') and getattr(self._window, 'compass_mode', 'molecule') == 'crystal'

    @property
    def crystal(self):
        """The crystal of the tab of «Компас · Кристалл» (modules.compass.chemistry.crystal.Crystal: cell, sites,
        operations, space_group), or None in «Компас · Молекула» (0.375.1)."""
        held = getattr(self._window, 'crystal', None) if self._in_crystal() and self._window.has('crystal') else None
        return held[0] if held else None  # the window keeps (crystal, block, faces …)

    def show(self, molecule):
        from azimuth.core import Molecule

        if not isinstance(molecule, Molecule):
            raise TypeError(tr('show() ждёт azimuth.core.Molecule'))
        if self._in_crystal():
            raise ValueError(tr('В «Компас · Кристалл» скрипт показывает кристалл: azimuth.show_crystal(…).'))
        self._window.load_molecule(molecule)

    def show_crystal(self, crystal, name=None):
        """A crystal opened in a tab of its own, as a CIF file (0.375.1): the text of a CIF or a Crystal."""
        if not isinstance(crystal, str):
            from modules.compass.chemistry import crystal_export

            name = name or getattr(crystal, 'title', '') or tr('Кристалл')
            crystal = crystal_export.block_cif(crystal, (1, 1, 1))
        self._window.crystal_tool.open_crystal_text(crystal, name or tr('Кристалл'))

    def message(self, text):
        self.messages.append(str(text))
        self._window.notify(str(text), 10000)

    def open(self, path):
        self._window.opening_tool.open_path(str(path))


class ScriptTool:
    """A part of the window of its own: it reaches the window only through the names of PORT
    (azimuth/window_port.WindowPort)."""

    PORT = ('error', 'load_molecule', 'molecule', 'notify', 'opening_tool', 'viewer', 'crystal', 'crystal_tool',
            'compass_mode')

    def __init__(self, window):
        from azimuth.window_port import WindowPort

        self.w = WindowPort(window, self.PORT)
        self._menu = None

    def folder(self):
        from azimuth import project_folders

        return project_folders.default_projects_root().parent / 'Scripts'

    def scripts(self):
        folder = self.folder()
        if not folder.is_dir():
            folder.mkdir(parents=True, exist_ok=True)
            (folder / EXAMPLE_NAME).write_text(EXAMPLE, encoding='utf-8')
        return sorted((p for p in folder.glob('*.py') if not p.name.startswith(('_', '.'))), key=lambda p: p.name.lower())

    @staticmethod
    def tip(path):
        import ast

        try:
            doc = ast.get_docstring(ast.parse(Path(path).read_text(encoding='utf-8')))
        except (OSError, SyntaxError, ValueError):
            return ''
        return doc.strip().splitlines()[0] if doc else ''

    def menu(self):
        from PySide6.QtWidgets import QMenu

        if self._menu is None:
            self._menu = QMenu(tr('Скрипты Python'))
            self._menu.aboutToShow.connect(self.fill)  # filled when opened: no folder is made at the start
        return self._menu

    def fill(self):
        menu = self._menu
        menu.clear()
        try:
            found = self.scripts()
        except OSError as exc:
            found = []
            menu.addAction(tr('Папка скриптов недоступна: ') + str(exc)).setEnabled(False)
        for path in found:
            action = menu.addAction(path.stem)
            action.setToolTip(self.tip(path))
            action.triggered.connect(lambda _on=False, p=path: self.run_and_say(p))
        if not found:
            menu.addAction(tr('Скриптов нет — положите файл .py в папку')).setEnabled(False)
        menu.setToolTipsVisible(True)
        menu.addSeparator()
        menu.addAction(tr('Открыть папку скриптов'), self.open_folder)
        return [a.text() for a in menu.actions()]

    def run(self, path):
        """(done, what to say): the module of path loaded anew and its run(Context) called (§2)."""
        from azimuth.core import Molecule

        path = Path(path)
        context = Context(self.w, self.folder())
        try:
            spec = importlib.util.spec_from_file_location(f'azimuth_script_{next(_NUMBER)}', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            function = getattr(module, 'run', None)
            if not callable(function):
                return False, tr('В скрипте {} нет функции run(azimuth).').format(path.name)
            result = function(context)
        except Exception as exc:  # noqa: BLE001 — the user's code: any error is said, not raised
            lines = traceback.format_exception(type(exc), exc, exc.__traceback__)
            return False, tr('Скрипт {} остановился с ошибкой: {}').format(path.name, ''.join(lines[-3:]).strip())
        if isinstance(result, Molecule):
            context.show(result)
            result = None
        said = '\n'.join(context.messages + ([str(result)] if result is not None else []))
        return True, said or tr('Скрипт {} выполнен.').format(path.name)

    def run_and_say(self, path):
        done, text = self.run(path)
        if done:
            self.w.notify(text.splitlines()[-1] if text else '', 10000)
        else:
            self.w.error(ValueError(text))
        return done

    def open_folder(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        self.scripts()  # made with its example the first time
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder())))
