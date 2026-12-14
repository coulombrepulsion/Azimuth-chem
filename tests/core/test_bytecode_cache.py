"""The compiled code of Azimuth kept between starts (azimuth/bytecode_cache.py)."""
import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

from azimuth import bytecode_cache

ROOT = Path(__file__).parents[2]


@pytest.fixture
def program(tmp_path):
    root = tmp_path / 'program'
    (root / 'azimuth').mkdir(parents=True)
    (root / 'azimuth' / '__init__.py').write_text('', encoding='utf-8')
    (root / 'other').mkdir()
    (root / 'other' / '__init__.py').write_text('', encoding='utf-8')
    return root


def run(root, store, code):
    script = (f'import sys; sys.path.insert(0, {str(ROOT)!r})\n'
              'from azimuth import bytecode_cache\n'
              'for name in [n for n in sys.modules if n == "azimuth" or n.startswith("azimuth.")]:\n'
              '    del sys.modules[name]\n'
              f'sys.path.insert(0, {str(root)!r})\n'
              f'print(bytecode_cache.install({str(root)!r}, {str(store)!r}))\n' + code)
    said = subprocess.run([sys.executable, '-B', '-c', script], capture_output=True, text=True, encoding='utf-8')
    assert said.returncode == 0, said.stderr
    return said.stdout.split()


def test_code_is_kept_and_made_again_when_the_source_changes(program, tmp_path):
    store = tmp_path / 'cache'
    module = program / 'azimuth' / 'thing.py'
    module.write_text('VALUE = 1\n', encoding='utf-8')
    (program / 'other' / 'left.py').write_text('VALUE = 5\n', encoding='utf-8')
    code = 'import azimuth.thing, other.left; print(azimuth.thing.VALUE, other.left.VALUE)\n'
    assert run(program, store, code) == ['True', '1', '5']
    kept = store / 'azimuth' / 'thing.py.bin'
    assert kept.is_file() and (store / 'azimuth' / '__init__.py.bin').is_file()
    assert not (store / 'other').exists()  # only the folders of Azimuth
    assert not list(program.rglob('__pycache__'))  # nothing in the folder of the program
    first = kept.read_bytes()
    assert run(program, store, code) == ['True', '1', '5'] and kept.read_bytes() == first  # read, not written again
    module.write_text('VALUE = 22\n', encoding='utf-8')
    stamp = os.stat(module).st_mtime_ns + 5_000_000_000
    os.utime(module, ns=(stamp, stamp))
    assert run(program, store, code) == ['True', '22', '5'] and kept.read_bytes() != first
    kept.write_bytes(kept.read_bytes()[:bytecode_cache.HEADER] + b'broken')  # a broken file: compiled as before
    assert run(program, store, code) == ['True', '22', '5']
    assert len(kept.read_bytes()) > bytecode_cache.HEADER + 10


def test_a_cache_that_cannot_be_written_does_not_stop_the_import(program, tmp_path):
    blocked = tmp_path / 'file-not-folder'
    blocked.write_text('x', encoding='utf-8')
    (program / 'azimuth' / 'thing.py').write_text('VALUE = 3\n', encoding='utf-8')
    code = 'import azimuth.thing; print(azimuth.thing.VALUE)\n'
    assert run(program, blocked, code) == ['False', '3']  # not installed: the usual import
    assert run(program, blocked / 'inside', code) == ['False', '3']


def test_where_the_cache_is(monkeypatch, tmp_path):
    monkeypatch.setenv('AZIMUTH_PYCACHE', str(tmp_path / 'given'))
    assert bytecode_cache.cache_dir() == tmp_path / 'given'
    monkeypatch.delenv('AZIMUTH_PYCACHE')
    found = bytecode_cache.cache_dir()
    assert found.name == 'pycache' and 'zimuth' in found.parent.name and ROOT not in found.parents


def test_the_launcher_installs_it():
    text = (ROOT / 'gui_launcher.py').read_text(encoding='utf-8')
    assert 'keep_bytecode()' in text.split('def run():')[1].split('\n')[1]
    assert importlib.util.find_spec('azimuth.bytecode_cache') is not None
