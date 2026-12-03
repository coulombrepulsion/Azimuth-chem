"""Links azimuth:// (azimuth/links.py) — without Qt. The oracles: the addresses written out by hand, the
library of Compass itself, the rules of quoting of a Windows command line, a registry that is a dictionary here."""

import contextlib

import pytest

from azimuth import links


@pytest.mark.parametrize('text, key', [
    ('azimuth://compass/water', 'water'),
    ('azimuth://compass/water/', 'water'),  # browsers and Windows may add the slash
    ('AZIMUTH://Compass/benzene', 'benzene'),
    ('  azimuth://compass/h2o2\n', 'h2o2'),
])
def test_addresses_understood(text, key):
    link = links.parse(text)
    assert (link.action, link.key) == ('compass', key)
    assert link.name == links.MOLECULES[key]


@pytest.mark.parametrize('text', [
    '', None, 5, 'water', 'azimuth:', 'azimuth://', 'azimuth://compass', 'azimuth://compass/',
    'azimuth://compass/unobtainium',  # not in the table
    'azimuth://compass/Water',  # keys are lower-case
    'azimuth://compass/water/more', 'azimuth://compass/water?x=1', 'azimuth://compass/water#x',
    'azimuth://compass/../../etc/passwd', 'azimuth://compass/water%00', 'azimuth://compass/wa ter',
    'azimuth://open/water', 'azimuth://compass//water', 'azimuth:compass/water', 'azimuth:///compass/water',
    'azimuth://user@compass/water', 'azimuth://compass:80/water', 'azimuth://compass/water" --install-tools "',
    'http://compass/water', 'file:///compass/water', 'azimuth://compass/' + 'a' * 41,
    'azimuth://compass/water\nazimuth://compass/benzene', 'azimuth://compass/' + 'water' * 60,
    'azimuth://compass/вода',
])
def test_everything_else_refused(text):
    assert links.parse(text) is None


def test_every_key_is_a_molecule_of_the_library():
    from modules.compass.chemistry import library

    assert len(links.MOLECULES) == 26
    assert set(links.MOLECULES.values()) <= set(library.keys())
    for key, name in links.MOLECULES.items():
        assert links.parse(links.address(key)).name == name
        assert len(library.molecule(name).atoms) >= 2
    with pytest.raises(ValueError):
        links.address('unobtainium')


def test_the_link_among_the_arguments():
    assert links.link_in(['gui_launcher.py', '--module', 'compass']) is None
    assert links.link_in(['Azimuth.exe', 'azimuth://compass/water']) == 'azimuth://compass/water'
    assert links.link_in(['x', 'AZIMUTH:whatever', 'azimuth://compass/water']) == 'AZIMUTH:whatever'  # as given
    assert links.link_in([]) is None


def test_command_lines():
    exe = r'C:\Users\Иван Петров\AppData\Local\Programs\Azimuth\Azimuth.exe'
    assert links.command_line(exe) == '"' + exe + '" "%1"'
    python, script = r'C:\A zimuth\.venv\Scripts\pythonw.exe', r'C:\A zimuth\gui_launcher.py'
    assert links.command_line(python, script) == '"' + python + '" -B "' + script + '" "%1"'
    for bad in ('C:\\a"b.exe', '', '  '):
        with pytest.raises(ValueError):
            links.command_line(bad)
    with pytest.raises(ValueError):
        links.command_line(exe, 'a"b.py')


class Registry:
    """What winreg does for these calls, over a dictionary {key path: {value name: data}}."""
    HKEY_CURRENT_USER, REG_SZ = 'HKCU', 1

    def __init__(self):
        self.keys = {}
        self.written = 0

    @contextlib.contextmanager
    def OpenKey(self, root, path):
        assert root == 'HKCU'
        if path not in self.keys:
            raise FileNotFoundError(path)
        yield path

    @contextlib.contextmanager
    def CreateKey(self, root, path):
        assert root == 'HKCU'
        self.keys.setdefault(path, {})
        yield path

    def QueryValueEx(self, key, name):
        if name not in self.keys[key]:
            raise FileNotFoundError(name)
        return self.keys[key][name], self.REG_SZ

    def SetValueEx(self, key, name, reserved, kind, data):
        assert reserved == 0 and kind == self.REG_SZ and isinstance(data, str)
        self.keys[key][name] = data
        self.written += 1


def test_registered_once_and_again_when_the_program_moved():
    registry = Registry()
    first = links.command_line(r'C:\Old\Azimuth.exe')
    assert links.register(first, registry) is True
    # what Windows needs to treat the key as a scheme: the empty value «URL Protocol» and shell\open\command
    assert registry.keys[r'Software\Classes\azimuth']['URL Protocol'] == ''
    assert registry.keys[r'Software\Classes\azimuth\shell\open\command'][''] == r'"C:\Old\Azimuth.exe" "%1"'
    written = registry.written
    assert links.register(first, registry) is False and registry.written == written  # nothing rewritten
    second = links.command_line(r'C:\New\Azimuth.exe')
    assert links.register(second, registry) is True
    assert registry.keys[r'Software\Classes\azimuth\shell\open\command'][''] == second
    del registry.keys[r'Software\Classes\azimuth']['URL Protocol']  # damaged by hand: put back
    assert links.register(second, registry) is True
    assert registry.keys[r'Software\Classes\azimuth']['URL Protocol'] == ''


def test_the_bundle_is_registered_once_for_a_version_and_a_place(tmp_path):
    bundle = tmp_path / 'Azimuth.app'
    (bundle / 'Contents').mkdir(parents=True)
    (bundle / 'Contents' / 'Info.plist').write_text('<plist/>', encoding='utf-8')
    tool = tmp_path / 'lsregister'
    tool.write_text('', encoding='utf-8')
    marker = tmp_path / 'logs' / 'links-registered.txt'
    calls, code = [], [0]

    class Done:
        def __init__(self, returncode):
            self.returncode = returncode

    def run(command, **options):
        calls.append(command)
        return Done(code[0])

    assert links.register_bundle(bundle, marker, '0.131.0', run, tool) is True
    assert calls == [[str(tool), '-f', str(bundle)]]
    assert links.register_bundle(bundle, marker, '0.131.0', run, tool) is False and len(calls) == 1  # not again
    assert links.register_bundle(bundle, marker, '0.131.1', run, tool) is True and len(calls) == 2  # a new version
    moved = tmp_path / 'elsewhere' / 'Azimuth.app'
    (moved / 'Contents').mkdir(parents=True)
    (moved / 'Contents' / 'Info.plist').write_text('<plist/>', encoding='utf-8')
    assert links.register_bundle(moved, marker, '0.131.1', run, tool) is True and calls[-1][-1] == str(moved)
    code[0] = 1  # the system refused: not marked, asked again next time
    assert links.register_bundle(moved, marker, '0.131.2', run, tool) is False and len(calls) == 4
    code[0] = 0
    assert links.register_bundle(moved, marker, '0.131.2', run, tool) is True and len(calls) == 5
    # nothing to register, or nothing to register with
    assert links.register_bundle(tmp_path / 'none.app', marker, '9', run, tool) is False
    assert links.register_bundle(moved, marker, '9', run, tmp_path / 'no-tool') is False
    assert len(calls) == 5


# 0.286.0: the links of the user manual — a section, an item of its menus (§2.6); the desktop entry of Linux (§2.7)
@pytest.mark.parametrize('section, path', [('sextant', 'Расчёт/Цепочка расчётов'), ('compass', 'Файл/Открыть…'),
                                           ('crystal', 'Кристалл/Межмолекулярные взаимодействия/Поверхность Хиршфельда…'),
                                           ('spectrum', 'Справка/Что нового')])
def test_an_item_of_the_menus_goes_there_and_back(section, path):
    from urllib.parse import unquote

    address = links.menu_address(section, path)
    assert address.isascii() and len(address) <= links.PLACE_LIMIT
    assert links.parse(address) == links.Link('menu', section, path)
    # a reader or the system may hand it over decoded («pretty»): the same place
    assert links.parse(unquote(address)) == links.Link('menu', section, path)
    assert links.parse('AZIMUTH://MENU/' + address[len('azimuth://menu/'):]) == links.Link('menu', section, path)


def test_a_section_is_opened():
    for section in links.PLACE_SECTIONS:
        assert links.parse(links.section_address(section)) == links.Link('open', section, '')
        assert links.parse(links.section_address(section) + '/') == links.Link('open', section, '')
    from hub import places

    assert links.PLACE_SECTIONS == places.SECTIONS


@pytest.mark.parametrize('text', [
    'azimuth://open/home', 'azimuth://open/atlas', 'azimuth://open/sextant/x', 'azimuth://menu/sextant',
    'azimuth://menu/sextant/', 'azimuth://menu/Sextant/Файл', 'azimuth://menu/sextant//Файл',
    'azimuth://menu/sextant/a?b', 'azimuth://menu/sextant/a#b', 'azimuth://menu/sextant/a\\b',
    'azimuth://menu/sextant/%0A', 'azimuth://menu/sextant/%FF%FE', 'azimuth://menu/sextant/%20a',
    'azimuth://menu/sextant/' + '/'.join(['a'] * 9), 'azimuth://menu/sextant/' + 'a' * 121,
    'azimuth://menu/sextant/' + '%D0%B0' * 300, 'azimuth://run/sextant/Расчёт', 'file:///etc/passwd',
])
def test_a_place_out_of_the_rules_is_refused(text):
    assert links.parse(text) is None


def test_the_address_of_an_item_out_of_the_rules_is_not_made():
    for section, path in (('home', 'Файл'), ('sextant', ''), ('sextant', 'a//b'), ('sextant', '/'.join('a' * 9)),
                          ('sextant', 'a\nb')):
        with pytest.raises(ValueError):
            links.menu_address(section, path)


def test_linux_gives_the_scheme_to_the_program_once(tmp_path):
    command = links.desktop_command('/home/student/Azimuth-Linux-x86_64.AppImage')
    assert command == '"/home/student/Azimuth-Linux-x86_64.AppImage"'
    assert links.desktop_command('/usr/bin/python3', '/opt/az/gui_launcher.py') == '"/usr/bin/python3" "/opt/az/gui_launcher.py"'
    mimeapps = tmp_path / '.config' / 'mimeapps.list'
    mimeapps.parent.mkdir(parents=True)
    mimeapps.write_text('[Default Applications]\ntext/html=firefox.desktop\nx-scheme-handler/azimuth=old.desktop\n',
                        encoding='utf-8')
    assert links.register_desktop(command, tmp_path) is True
    entry = (tmp_path / '.local' / 'share' / 'applications' / links.DESKTOP_NAME).read_text(encoding='utf-8')
    assert 'Exec="/home/student/Azimuth-Linux-x86_64.AppImage" %u\n' in entry
    assert 'MimeType=x-scheme-handler/azimuth;\n' in entry
    rows = mimeapps.read_text(encoding='utf-8').splitlines()
    assert rows == ['[Default Applications]', 'x-scheme-handler/azimuth=azimuth-links.desktop', 'text/html=firefox.desktop']
    assert links.register_desktop(command, tmp_path) is False  # nothing to write the second time
    for bad in ('/home/a"b/Azimuth', '/home/$HOME/x', 'a\nb'):
        with pytest.raises(ValueError):
            links.desktop_command(bad)
