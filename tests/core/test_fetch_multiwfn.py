"""The Multiwfn that comes with Azimuth (packaging/fetch_multiwfn.py, modules/spectrum/wavefunction/multiwfn.find):
the version of the download page and of the archives, the files kept, the order of the search — the installed program
uses only the Multiwfn chosen in «Настройках» or its own (the owner, 2026-12-03)."""

import importlib.util
import os
import sys
from pathlib import Path

import pytest

from modules.spectrum.wavefunction import multiwfn

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('fetch_multiwfn', ROOT / 'packaging' / 'fetch_multiwfn.py')
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)

# the lines of the download page of 2026-12-03 that are read
PAGE = ('<p> Version: 2026.11.29 (latest version) </p> <a href="misc/Multiwfn_2026.11.29_bin_Win64.7z">'
        'Multiwfn_2026.11.29_bin_Win64.7z</a>')


def test_versions_and_files():
    assert fetch.page_version(PAGE) == '2026.11.29' and fetch.page_version('nothing') is None
    assert fetch.page_version('Version: 2026.12.3 (latest version)') == '2026.12.3'  # one digit of the day
    assert fetch.archive_version('Multiwfn_2026.11.29_bin_Linux_noGUI') == '2026.11.29'
    assert fetch.archive_version('Multiwfn_latest_bin_Win64.7z') is None
    for name in ('Multiwfn.exe', 'Multiwfn_noGUI', 'libiomp5md.dll', 'settings.ini', 'LICENSE.txt'):
        assert fetch.KEEP.match(name), name
    for name in ('examples', 'readme.txt', 'Multiwfn_manual.pdf'):
        assert not fetch.KEEP.match(name), name
    assert fetch.page_version('Version: ' + (ROOT / 'packaging' / 'multiwfn.txt').read_text().strip())  # a date
    assert 'free component of commercial code' in fetch.LICENSE.read_text(encoding='utf-8')


def _program(folder):
    folder.mkdir(parents=True)
    path = folder / ('Multiwfn.exe' if os.name == 'nt' else 'Multiwfn')
    path.write_text('#!/bin/sh\n', encoding='utf-8')
    path.chmod(0o755)
    return path


def test_from_a_build(tmp_path):
    binary = tmp_path / 'build' / 'multiwfn'
    binary.parent.mkdir()
    binary.write_text('#!/bin/sh\n', encoding='utf-8')
    source = tmp_path / 'src'
    source.mkdir()
    (source / 'settings.ini').write_text('nthreads= 4\n', encoding='utf-8')
    dest = fetch.from_build(binary, tmp_path / 'out', source, '2026.11.29')
    assert {p.name for p in dest.iterdir()} == {'Multiwfn', 'settings.ini', 'VERSION', 'MULTIWFN-LICENSE.txt'}
    assert (dest / 'VERSION').read_text().strip() == '2026.11.29' and os.access(dest / 'Multiwfn', os.X_OK)


def test_its_own_multiwfn_first(tmp_path, monkeypatch):
    own = _program(tmp_path / 'root' / 'multiwfn')
    (own.parent / 'VERSION').write_text('2026.11.29\n', encoding='utf-8')
    assert multiwfn.bundled(tmp_path / 'root') == own and multiwfn.bundled_version(tmp_path / 'root') == '2026.11.29'
    assert multiwfn.bundled(tmp_path / 'none') is None
    other = _program(tmp_path / 'elsewhere')
    monkeypatch.setattr(multiwfn, 'bundled', lambda root=None: own)
    monkeypatch.delenv('AZIMUTH_MULTIWFN_SEARCH', raising=False)
    assert multiwfn.find(None, path_env=str(other.parent), home=tmp_path) == own  # its own, not the one in PATH
    assert multiwfn.find(str(other), path_env='', home=tmp_path) == other  # chosen in «Настройках»
    # the installed program without its own: nothing found on the computer is taken
    monkeypatch.setattr(multiwfn, 'bundled', lambda root=None: None)
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    assert multiwfn.find(None, path_env=str(other.parent), home=tmp_path) is None
    monkeypatch.delattr(sys, 'frozen')
    assert multiwfn.find(None, path_env=str(other.parent), home=tmp_path) == other  # a checkout still looks around
