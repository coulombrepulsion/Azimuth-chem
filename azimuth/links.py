"""Links azimuth://: a page of the site asks the installed program to open a molecule in Compass; the user manual asks it
to open a section and show an item of its menus.

§1 PURPOSE
    «Открыть в Компасе» of an Atlas topic worked only inside the program (a console message read by
    modules/atlas/browser.py). The Atlas now also lives on the site, in a plain browser: its button opens the address
    azimuth://compass/water, the system gives it to the program, the program shows the molecule.
§2 RULES
    1. The only address understood: azimuth://compass/<key> (the scheme and «compass» without regard to case, one
       optional «/» at the end); <key> is one of MOLECULES — lower-case Latin letters and digits, 1…40 characters.
       No query, no fragment, no user or port, nothing after the key.
    2. A link comes from the web and is not trusted: it names a molecule of the program's own library and nothing
       else — no file, no path, no geometry, no command. Whatever does not fit §2.1 is refused (parse → None) and
       nothing is done; the caller writes it to the log.
    3. MOLECULES = {key: the name of the molecule in the library of Compass} — the table of «Открыть в Компасе»
       (it was modules/atlas/browser.ATLAS_MOLECULES; the keys are those of <meta name="qc-molecules"> of the pages).
    4. Windows: the system starts the program with the address as an argument, the command of the scheme is kept in
       the registry of the user (HKEY_CURRENT_USER\\Software\\Classes\\azimuth, no administrator rights):
       command_line(executable, script) — «"<executable>" "%1"» for the built program, «"<pythonw>" -B
       "<gui_launcher.py>" "%1"» for the program run from its folder; register(command, registry) writes it when it
       is not there yet or differs (the installation started last answers the links) and says whether it wrote.
       macOS: the scheme is declared in Info.plist (CFBundleURLTypes), the address arrives as an event of the system.
       The system reads Info.plist when it first meets the application and not again: an Azimuth.app that lies in
       its folder and is updated in place (git) keeps the old description, and the address is answered by «no
       application knows how to open» (seen on 2026-11-11). register_bundle(bundle, marker, version, run) therefore
       asks the system to read the application again (lsregister -f <bundle>) once for every version and place of
       the program — the marker file keeps «version, tab, path» of the last time it did; True when it asked. No
       bundle or no lsregister — nothing is done.
    5. link_in(argv) — the first argument that begins with the scheme (any case), else None: the address as given,
       not yet checked.
    7. Linux (0.286.0): a desktop entry of the user ~/.local/share/applications/azimuth-links.desktop with
       «MimeType=x-scheme-handler/azimuth;» and «Exec=<command> %u» — the AppImage ($APPIMAGE), the built program, or
       Python and gui_launcher.py — and the line «x-scheme-handler/azimuth=azimuth-links.desktop» in ~/.config/
       mimeapps.list (the file xdg-mime writes), [Default Applications]; written when missing or different
       (register_desktop), no rights of an administrator.
    6. The manual (0.286.0): azimuth://open/<section> — a section of PLACE_SECTIONS opened; azimuth://menu/<section>/
       <title>/<title>… — the section opened and the item of its menus with that Russian path shown, not run
       (hub/places.py). Every title percent-encoded on its own (UTF-8; read decoded too), 1…8 titles of 1…120
       characters, no control character, no «?», «#» or «\\»; the whole address at most 1200 characters. The address names no file and no command: the program
       shows only an item its own menus have, and nothing when they have none (hub/window.open_link).
    8. The book of the manual (0.374.4): the PDF viewer of Chromium (the window of the manual, hub/manual_window.py)
       follows only http, https, ftp, file and mailto — a link azimuth:// in a PDF does nothing there, and Preview of
       macOS beeps on it. The book therefore holds a place as WEB + the address without «azimuth://»
       (https://azimuth-chem.com/go/menu/compass/…): the window of the manual gives it back to the program
       (from_web), elsewhere it opens the page of the site, which hands the azimuth:// address to the system.
§3 INTERFACE
    WEB; web_address(address) -> str (ValueError for what is no azimuth:// address); from_web(url) -> str | None;
    SCHEME = 'azimuth'; MOLECULES; PLACE_SECTIONS; Link(action, key, name) — ('compass', molecule key, its name),
    ('open', section, ''), ('menu', section, the Russian path joined by «/»); parse(text) -> Link | None; address(key) ->
    str (ValueError for a key not in MOLECULES); section_address(section) -> str; menu_address(section, path) -> str
    (ValueError for a section or a path out of §2.6); desktop_entry(command) -> str; register_desktop(command,
    home=None) -> bool (Linux, §2.7; home — the folder of the user, for the tests); link_in(argv) -> str | None; command_line(executable, script=None) ->
    str; register(command, registry=None) -> bool (registry — an object with the functions of winreg; None — winreg
    itself, Windows only); register_bundle(bundle, marker, version, run=None, tool=LSREGISTER) -> bool (run — as
    subprocess.run; None — subprocess.run itself).
§4 TESTS
    tests/runtime/test_links.py — the addresses accepted and refused written out by hand, every key leads to a
    molecule the library has, the command lines against the rules of quoting of Windows, the registry as a
    dictionary of the test's own, the registration of the bundle with a run that only records its command.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

SCHEME = 'azimuth'
MOLECULES = {
    'water': 'Вода · H₂O', 'ammonia': 'Аммиак · NH₃', 'methane': 'Метан · CH₄', 'co2': 'Диоксид углерода · CO₂',
    'bf3': 'Трифторид бора · BF₃', 'benzene': 'Бензол · C₆H₆', 'ethene': 'Этен (этилен) · C₂H₄',
    'hf': 'Фтороводород · HF', 'n2': 'Азот · N₂', 'butadiene': 'Бута-1,3-диен · C₄H₆', 'naphthalene': 'Нафталин · C₁₀H₈',
    'pyridine': 'Пиридин · C₅H₅N', 'pyrrole': 'Пиррол · C₄H₅N', 'furan': 'Фуран · C₄H₄O',
    'formaldehyde': 'Метаналь (формальдегид) · CH₂O', 'phenol': 'Фенол · C₆H₆O', 'so3': 'Триоксид серы · SO₃',
    'h2o2': 'Пероксид водорода · H₂O₂', 'ethane': 'Этан · C₂H₆', 'cyclohexane': 'Циклогексан · C₆H₁₂',
    'butane': 'Бутан · C₄H₁₀', 'acetic': 'Этановая (уксусная) кислота · C₂H₄O₂', 'methanol': 'Метанол · CH₄O',
    'acetone': 'Пропан-2-он (ацетон) · C₃H₆O', 'hcl': 'Хлороводород · HCl', 'ethanol': 'Этанол · C₂H₆O',
}
_ADDRESS = re.compile(r'azimuth://compass/([a-z0-9]{1,40})/?', re.ASCII)
PLACE_SECTIONS = ('compass', 'crystal', 'sextant', 'spectrum')  # hub/places.SECTIONS
_PLACE_HEAD = re.compile(r'(azimuth://(?:open|menu)/)(.*)', re.IGNORECASE | re.DOTALL)
PLACE_LIMIT = 1200
_HEAD = re.compile(r'(azimuth://compass/)(.*)', re.ASCII | re.IGNORECASE | re.DOTALL)
REGISTRY_KEY = r'Software\Classes\azimuth'
LSREGISTER = ('/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/'
              'lsregister')


@dataclass(frozen=True)
class Link:
    action: str  # 'compass', 'open', 'menu'
    key: str
    name: str  # the name in the library of Compass


def _title_ok(title):
    return 1 <= len(title) <= 120 and title.strip() == title and not any(ord(ch) < 32 or ord(ch) == 127 for ch in title)


def parse_place(text):
    """§2.6: the link of an address of the manual, or None. The titles may come percent-encoded (the PDF) or already
    decoded (a reader or the system that shows the address «pretty»): both are read the same."""
    from urllib.parse import unquote

    if not isinstance(text, str) or len(text) > PLACE_LIMIT or any(ch in text for ch in '?#\\'):
        return None
    head = _PLACE_HEAD.fullmatch(text.strip())
    if head is None:
        return None
    kind = head.group(1).lower()[len('azimuth://'):-1]
    parts = head.group(2).split('/')
    if parts and parts[-1] == '':
        parts = parts[:-1]  # one «/» at the end
    if not parts or parts[0] not in PLACE_SECTIONS or '' in parts:
        return None
    section, raw = parts[0], parts[1:]
    if kind == 'open':
        return Link('open', section, '') if not raw else None
    if not 1 <= len(raw) <= 8:
        return None
    titles = []
    for part in raw:
        try:
            title = unquote(part, encoding='utf-8', errors='strict')
        except UnicodeDecodeError:
            return None
        if not _title_ok(title):
            return None
        titles.append(title)
    return Link('menu', section, '/'.join(titles))


WEB = 'https://azimuth-chem.com/go/'


def web_address(address):
    """§2.8: azimuth://menu/… as https://azimuth-chem.com/go/menu/… (the links of the book of the manual)."""
    head = f'{SCHEME}://'
    if not isinstance(address, str) or not address.lower().startswith(head):
        raise ValueError(f'No address {head}: {address!r}')
    return WEB + address[len(head):]


def from_web(url):
    """§2.8: the azimuth:// address of a link https://azimuth-chem.com/go/…, or None for any other."""
    if not isinstance(url, str):
        return None
    for head in (WEB, 'http://azimuth-chem.com/go/', 'https://www.azimuth-chem.com/go/'):
        if url.lower().startswith(head):
            rest = url[len(head):]
            return f'{SCHEME}://{rest}' if rest else None
    return None


def section_address(section):
    if section not in PLACE_SECTIONS:
        raise ValueError(f'No section {section!r} for a link.')
    return f'{SCHEME}://open/{section}'


def menu_address(section, path):
    """The address of the item of the Russian path «Расчёт/Цепочка расчётов» of the section."""
    from urllib.parse import quote

    titles = path.split('/') if isinstance(path, str) else []
    if section not in PLACE_SECTIONS or not 1 <= len(titles) <= 8 or not all(_title_ok(t) for t in titles):
        raise ValueError(f'No item {path!r} of {section!r} for a link.')
    text = f'{SCHEME}://menu/{section}/' + '/'.join(quote(t, safe='') for t in titles)
    if len(text) > PLACE_LIMIT:
        raise ValueError(f'The address of {path!r} is too long.')
    return text


def parse(text):
    """§2.1, §2.2, §2.6: the link of an address, or None for anything else."""
    if not isinstance(text, str):
        return None
    place = parse_place(text)
    if place is not None:
        return place
    if len(text) > 200:
        return None
    head = _HEAD.fullmatch(text.strip())
    if head is None:
        return None
    found = _ADDRESS.fullmatch(head.group(1).lower() + head.group(2))
    if found is None or found.group(1) not in MOLECULES:
        return None
    return Link('compass', found.group(1), MOLECULES[found.group(1)])


def address(key):
    if key not in MOLECULES:
        raise ValueError(f'No molecule {key!r} for a link.')
    return f'{SCHEME}://compass/{key}'


def link_in(argv):
    """§2.5."""
    for argument in argv:
        if isinstance(argument, str) and argument[:len(SCHEME) + 1].lower() == SCHEME + ':':
            return argument
    return None


def command_line(executable, script=None):
    """§2.4: the command of the scheme. A path with a quotation mark cannot be a path of Windows — refused."""
    parts = [str(executable)] + ([str(script)] if script is not None else [])
    for part in parts:
        if '"' in part or not part.strip():
            raise ValueError(f'Not a path for a command: {part!r}')
    if script is None:
        return f'"{parts[0]}" "%1"'
    return f'"{parts[0]}" -B "{parts[1]}" "%1"'


def register(command, registry=None):
    """§2.4: the scheme in the registry of the user; True when something was written."""
    if registry is None:
        import winreg as registry
    root = registry.HKEY_CURRENT_USER
    shell = REGISTRY_KEY + r'\shell\open\command'
    try:
        with registry.OpenKey(root, shell) as key:
            present = registry.QueryValueEx(key, '')[0]
        with registry.OpenKey(root, REGISTRY_KEY) as key:
            registry.QueryValueEx(key, 'URL Protocol')
    except OSError:
        present = None
    if present == command:
        return False
    with registry.CreateKey(root, REGISTRY_KEY) as key:
        registry.SetValueEx(key, '', 0, registry.REG_SZ, 'URL:Azimuth')
        registry.SetValueEx(key, 'URL Protocol', 0, registry.REG_SZ, '')
    with registry.CreateKey(root, shell) as key:
        registry.SetValueEx(key, '', 0, registry.REG_SZ, command)
    return True


def register_bundle(bundle, marker, version, run=None, tool=LSREGISTER):
    """§2.4, macOS: the system reads the application again, once for a version and a place; True when asked."""
    from pathlib import Path

    bundle, marker, tool = Path(bundle), Path(marker), Path(tool)
    if not (bundle / 'Contents' / 'Info.plist').is_file() or not tool.is_file():
        return False
    stamp = f'{version}\t{bundle}'
    try:
        if marker.read_text(encoding='utf-8') == stamp:
            return False
    except (OSError, UnicodeDecodeError):
        pass
    if run is None:
        import subprocess

        run = subprocess.run
    done = run([str(tool), '-f', str(bundle)], capture_output=True, timeout=30)
    if getattr(done, 'returncode', 1) != 0:
        return False  # not marked: asked again at the next start
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(stamp, encoding='utf-8')
    return True


DESKTOP_NAME = 'azimuth-links.desktop'


def desktop_entry(command):
    """§2.7: the desktop entry that gives the addresses azimuth:// to the program (command — the program and its
    arguments before the address, quoted as the Desktop Entry Specification asks)."""
    if not command or any(ch in command for ch in '\n\r'):
        raise ValueError(f'Not a command for a desktop entry: {command!r}')
    return ('[Desktop Entry]\nType=Application\nName=Azimuth\nNoDisplay=true\n'
            f'Exec={command} %u\nMimeType=x-scheme-handler/{SCHEME};\nTerminal=false\n')


def _quoted(path):
    text = str(path)
    if any(ch in text for ch in '"`$\\\n'):
        raise ValueError(f'Not a path for a desktop entry: {text!r}')
    return f'"{text}"'


def desktop_command(executable, script=None):
    """The command of the desktop entry: the AppImage or the built program, else Python with gui_launcher.py."""
    return ' '.join(_quoted(p) for p in ([executable] if script is None else [executable, script]))


def register_desktop(command, home=None):
    """§2.7: the entry and the default handler of the scheme for the user; True when something was written."""
    from pathlib import Path

    home = Path(home) if home is not None else Path.home()
    entry = home / '.local' / 'share' / 'applications' / DESKTOP_NAME
    wanted = desktop_entry(command)
    written = False
    try:
        present = entry.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        present = None
    if present != wanted:
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text(wanted, encoding='utf-8')
        written = True
    mimeapps = home / '.config' / 'mimeapps.list'
    line = f'x-scheme-handler/{SCHEME}={DESKTOP_NAME}'
    try:
        text = mimeapps.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        text = ''
    if line not in text.splitlines():
        rows = [r for r in text.splitlines() if not r.startswith(f'x-scheme-handler/{SCHEME}=')]
        if '[Default Applications]' in rows:
            rows.insert(rows.index('[Default Applications]') + 1, line)
        else:
            rows += (([''] if rows and rows[-1] else []) + ['[Default Applications]', line])
        mimeapps.parent.mkdir(parents=True, exist_ok=True)
        mimeapps.write_text('\n'.join(rows) + '\n', encoding='utf-8')
        written = True
    return written
