"""Psi4 installed on Windows (0.361.0): the win-64 build of conda-forge.

Oracles: the file list of psi4-1.11-py314hd285c10_4.conda (conda-forge win-64, 2026-12-07) — the launcher
Scripts/psi4.exe of Scripts/psi4-script.py, the libraries in Library/bin; micromamba 2.9 solved «psi4 dftd3-python
dftd4-python>=3.5 gcp-correction» for win-64 to psi4 1.11 with Python 3.14 (a dry run of 2026-12-07). Not run on
Windows yet — the owner checks it on his Windows computer.
"""

from pathlib import Path

from modules.sextant import install_tools


def test_the_psi4_of_windows_is_its_launcher(tmp_path):
    launcher = install_tools.psi4_prefix(tmp_path) / 'Scripts' / 'psi4.exe'
    launcher.parent.mkdir(parents=True)
    launcher.write_bytes(b'MZ')
    assert install_tools.psi4_program(tmp_path, windows=True) == launcher
    assert install_tools.psi4_program(tmp_path, windows=False) is None  # bin/psi4 of macOS and Linux is not there


def test_the_dlls_of_a_conda_prefix_go_to_path(tmp_path):
    prefix = tmp_path / 'psi4'
    (prefix / 'conda-meta').mkdir(parents=True)
    dirs = install_tools.conda_windows_path(prefix / 'Scripts' / 'psi4.exe')
    assert dirs[0] == str(prefix) and str(prefix / 'Library' / 'bin') in dirs and dirs[-1] == str(prefix / 'Scripts')
    assert install_tools.conda_windows_path(prefix / 'Library' / 'bin' / 'xtb.exe')[0] == str(prefix)
    assert install_tools.conda_windows_path(tmp_path / 'elsewhere' / 'psi4.exe') == []  # not a conda prefix


def test_the_command_is_the_same_on_windows():
    root = Path('C:/Azimuth')
    argv = install_tools.command('mamba.exe', root, ['psi4'], windows=True, darwin=False)
    assert argv[-4:] == ['psi4', 'dftd3-python', 'dftd4-python>=3.5', 'gcp-correction']
    assert argv[4] == str(root / '.tools' / 'psi4')
