"""Where the projects live: «Документы/Azimuth/Проекты», a folder per project (stage B of
docs/architecture/PROJECT_RUNTIME_GUIDE.md, §1).

§1 PURPOSE
    A project made by opening molecules (a draft — its name not confirmed yet) lived in a folder of the recovery data
    of the system, named by a random hex, and «Сохранить» copied it elsewhere: two folders with the same project id.
    The guide: «Автоматический проект сразу получает постоянную папку, а не каталог ОС для временных файлов»; the
    default root is ~/Documents/Azimuth/Проекты, another one is chosen in the settings; a project has a subfolder with
    a readable name, a clash gets « (2)», « (3)»; the id inside the project, not the name or the path, is its identity.
§2 RULES
    The root: AZIMUTH_PROJECTS_DIR (tests, a deployment), else the folder chosen (setting «projects_folder»), else the
    default. Windows: the calculations of a project are made in its folder, and ORCA, xtb, Gaussian there do not open
    files on a path with letters outside Latin (modules/sextant/runner.latin_path) — the default is
    «Documents\\Azimuth\\Projects», or «%PUBLIC%\\Documents\\Azimuth\\Projects» / «C:\\Azimuth\\Projects» when the home
    folder has such letters, and the name of a project folder is transliterated (Russian letters → Latin, others →
    «_»). macOS, Linux: «Documents/Azimuth/Проекты», names as they are. A name: without the characters forbidden on
    Windows or macOS, without spaces and dots at the ends, at most 60 characters, «Project» when nothing is left; never
    a reserved name of Windows (CON, NUL, COM1 …). The folder is made at once (mkdir exclusive: two projects of one
    name at the same moment never share it).
§4 SPECIFICATION
    default_projects_root(home=None, windows=None, environ=None) -> Path; projects_root(chosen='', environ=None,
    windows=None) -> Path; folder_name(name, windows=None) -> str; new_project_folder(root, name, windows=None) -> Path
    (made, empty).
§7 TESTS tests/projects/test_project_folders.py.
"""

import os
import re
from pathlib import Path

ENV = 'AZIMUTH_PROJECTS_DIR'
MAX_NAME = 60
RESERVED = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{k}' for k in range(1, 10)), *(f'LPT{k}' for k in range(1, 10))}
# GOST 7.79-2000 system B (the usual Latin spelling of Russian), lower case; upper case is derived
_LATIN = dict(zip('абвгдеёжзийклмнопрстуфхцчшщъыьэюя',
                  ['a', 'b', 'v', 'g', 'd', 'e', 'yo', 'zh', 'z', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'r', 's',
                   't', 'u', 'f', 'kh', 'c', 'ch', 'sh', 'shh', '', 'y', '', 'e', 'yu', 'ya']))


def _windows(windows):
    return os.name == 'nt' if windows is None else windows


def known_documents():
    """The folder «Документы» as Windows has it (SHGetKnownFolderPath, FOLDERID_Documents) — it may be moved to
    OneDrive or another disk, and then «C:\\Users\\<name>\\Documents» does not exist (a calculation on a student's
    laptop: «папка не найдена», 2026-12-03); None when it cannot be asked."""
    if os.name != 'nt':
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [('Data1', wintypes.DWORD), ('Data2', wintypes.WORD), ('Data3', wintypes.WORD),
                        ('Data4', ctypes.c_ubyte * 8)]

        # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}
        guid = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
        found = ctypes.c_wchar_p()
        shell = ctypes.windll.shell32
        if shell.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(found)) != 0:
            return None
        try:
            return Path(found.value) if found.value else None
        finally:
            ctypes.windll.ole32.CoTaskMemFree(found)
    except (OSError, AttributeError, ValueError):
        return None


def documents_folder(home=None, windows=None):
    """«Documents» of the user: on Windows (no home given) the real one of the system, else home/Documents."""
    if home is None and _windows(windows):
        found = known_documents()
        if found is not None:
            return found
    return Path(home or Path.home()) / 'Documents'


def default_projects_root(home=None, windows=None, environ=None):
    environ = os.environ if environ is None else environ
    if not _windows(windows):
        return documents_folder(home, False) / 'Azimuth' / 'Проекты'
    first = documents_folder(home, True) / 'Azimuth' / 'Projects'
    if str(first).isascii():
        return first
    public = environ.get('PUBLIC', '')
    if public and public.isascii():
        return Path(public) / 'Documents' / 'Azimuth' / 'Projects'
    return Path(environ.get('SystemDrive', 'C:') + '\\') / 'Azimuth' / 'Projects'


# the new projects of each kind in a folder
# of their own in the folder of projects; Latin names on Windows (the programs of the calculations there and Cyrillic)
KIND_FOLDERS = {'molecule': ('Молекулы', 'Molecules'), 'crystal': ('Кристаллы', 'Crystals')}


def kind_root(root, kind, windows=None):
    names = KIND_FOLDERS['crystal' if kind == 'crystal' else 'molecule']
    return Path(root) / (names[1] if _windows(windows) else names[0])


def projects_root(chosen='', environ=None, windows=None):
    environ = os.environ if environ is None else environ
    if environ.get(ENV):
        return Path(environ[ENV])
    if chosen and (not _windows(windows) or str(chosen).isascii()):
        return Path(chosen)
    root = default_projects_root(windows=windows, environ=environ)
    return writable_root(root, fallback_roots('Projects', windows, environ))


# -- a folder Windows does not let the program write to ---------------------------------------------------------
# 2026-12-03, a student's laptop (Windows 11): «Документы» closed by «Контролируемый доступ к папкам» of Defender —
# every folder made in it «не найдена» ([WinError 2] for a folder just made), the project database «unable to open»,
# a calculation not started. The default folders of the projects and of the calculations are tried by making them and
# writing a file in them; when that fails the first folder of fallback_roots that can be written to is used for the
# rest of the session, and the user is told once (take_notice).
replaced = {}  # {str(asked root): (used root, the error)}
_told = set()


def fallback_roots(leaf, windows=None, environ=None):
    """Where the folders «Azimuth/<leaf>» go when the documents cannot be written to: the root of the system drive,
    the local application data (Windows; Latin paths only), the temporary folder."""
    import tempfile

    environ = os.environ if environ is None else environ
    windows = _windows(windows)
    found = []
    if windows:  # not the public «Документы» (C:\\Users\\Public\\Documents): Controlled folder access guards them as well
        found.append(Path(environ.get('SystemDrive', 'C:') + '\\') / 'Azimuth' / leaf)
        if environ.get('LOCALAPPDATA'):
            found.append(Path(environ['LOCALAPPDATA']) / 'Azimuth' / leaf)
    found.append(Path(tempfile.gettempdir()) / 'Azimuth' / leaf)
    latin = [p for p in found if str(p).isascii()]
    return latin if windows and latin else found


def can_write(folder):
    """The folder made (with its parents) and a file written and removed in it."""
    try:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / '.azimuth-write-test'
        probe.write_text('ok', encoding='utf-8')
        probe.unlink()
        return None
    except OSError as exc:
        return exc


def writable_root(root, fallbacks):
    """root when it can be made and written to, else the first of fallbacks that can (remembered in replaced for the
    session); root itself when none can — the error then comes where it is used."""
    root = Path(root)
    key = str(root)
    if key in replaced:
        return replaced[key][0]
    problem = can_write(root)
    if problem is None:
        return root
    for other in fallbacks:
        if can_write(other) is None:
            replaced[key] = (Path(other), problem)
            return Path(other)
    return root


def take_notice():
    """Once per replaced folder: the sentence for the user, or ''."""
    from azimuth.i18n import tr

    lines = []
    for asked, (used, problem) in replaced.items():
        if asked in _told:
            continue
        _told.add(asked)
        lines.append(tr('Windows не даёт «Азимуту» писать в {} ({}) — скорее всего, «Контролируемый доступ к папкам» '
                        'Защитника. Папка заменена на {}. Можно разрешить Azimuth.exe в «Безопасность Windows → '
                        'Защита от программ-шантажистов» или выбрать папку в «Настройках».').format(asked, problem, used))
    return ' '.join(lines)


def _latin(text):
    out = []
    for ch in text:
        low = ch.lower()
        if low in _LATIN:
            latin = _LATIN[low]
            out.append(latin.capitalize() if ch != low else latin)
        elif ch.isascii():
            out.append(ch)
        else:
            out.append('_')
    return ''.join(out)


def folder_name(name, windows=None):
    text = _latin(name or '') if _windows(windows) else (name or '')
    text = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', '_', text)
    text = re.sub(r'\s+', ' ', text).strip(' .')[:MAX_NAME].strip(' .')
    if not text or text.split('.')[0].upper() in RESERVED:
        text = 'Project' if not text else text + '_'
    return text


def new_project_folder(root, name, windows=None):
    """A new empty folder for the project in root: «name», else «name (2)», «name (3)» …"""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    base = folder_name(name, windows)
    for k in range(1, 10000):
        folder = root / (base if k == 1 else f'{base} ({k})')
        try:
            folder.mkdir()
        except FileExistsError:
            continue
        return folder
    raise OSError(f'No free folder name for {base!r} in {root}')
