"""The links of the user manual to the program (0.286.0): docs/manual/places.json is as new as the menus of the program
in its three languages, the books link most of their quoted paths, and every link is an address the program takes."""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def test_the_places_of_the_book_are_those_of_the_menus():
    done = subprocess.run([sys.executable, str(ROOT / 'tools' / 'menu_places.py'), '--check'], cwd=ROOT,
                          capture_output=True, text=True, timeout=900)
    assert done.returncode == 0, (done.stdout + done.stderr)[-3000:] + '\nrun: python tools/menu_places.py'


def test_the_books_link_their_paths_and_every_link_is_taken():
    from azimuth import links
    from hub import places

    known = json.loads((ROOT / 'docs' / 'manual' / 'places.json').read_text(encoding='utf-8'))
    for lang in ('ru', 'en', 'zh'):
        markdown = (ROOT / 'docs' / 'manual' / f'{lang}.md').read_text(encoding='utf-8')
        made = places.link_markdown(markdown, lang)
        addresses = re.findall(r'\]\((azimuth://[^)\s]+)\)', made)
        assert len(addresses) >= 100, (lang, len(addresses))  # 0.286.0: ru 121, en 119, zh 115
        for address in addresses:
            link = links.parse(address)
            assert link is not None and link.action == 'menu', address
            assert link.name in known[lang][link.key], (lang, link)


def test_the_places_printed_count_even_when_the_child_fell_after_them():
    # 0.309.2: GitHub, windows-latest — «menu_places en» printed all its places, then an access violation as Windows
    # took the process down; the places were all there
    import importlib.util

    spec = importlib.util.spec_from_file_location('menu_places', ROOT / 'tools' / 'menu_places.py')
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    assert tool._printed('qt: noise\n{"hub": {"Файл": "File"}}\n') == {'hub': {'Файл': 'File'}}
    assert tool._printed('{"hub": {"Файл": "Fi') is None  # cut in the middle
    assert tool._printed('') is None and tool._printed('{}') is None
