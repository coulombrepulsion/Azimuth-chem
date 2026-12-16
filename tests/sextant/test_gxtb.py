"""g-xTB (0.370.0): the archive of grimme-lab/g-xtb for each system, its safe unpacking, the arguments of xtb.

Oracles: the release v2.0.1 of grimme-lab/g-xtb (its assets and their .sha256 files, 2026-05-14): builds for macOS
arm64 and x86_64, Linux x86_64 and Windows x86_64, none for Linux on ARM; the README: «xtb struc.xyz --gxtb», elements
Z = 1–103, the solvation of the preliminary version not reliable.
"""

import io
import os
import tarfile
import zipfile

import pytest

from azimuth.core import Calculation, read_xyz
from modules.sextant import inputs, install_tools

WATER = read_xyz('3\nwater\nO 0 0 0.117\nH 0.757 0 -0.469\nH -0.757 0 -0.469\n')


def test_the_archive_of_each_system():
    assert install_tools.gxtb_file('darwin', 'arm64')[0].endswith('macos-arm64.tar.gz')
    assert install_tools.gxtb_file('darwin', 'x86_64')[0].endswith('macos-x86_64.tar.gz')
    assert install_tools.gxtb_file('linux', 'x86_64')[0].endswith('linux-x86_64.tar.xz')
    assert install_tools.gxtb_file('win32', 'AMD64')[0].endswith('windows-x86_64.zip')
    assert install_tools.gxtb_file('linux', 'aarch64') is None  # no build: the program is not offered
    assert all(len(sha) == 64 for _, sha in install_tools.GXTB_FILES.values())


def _tar(members):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w:gz') as tar:
        for name, text, mode in members:
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(text), mode
            tar.addfile(info, io.BytesIO(text))
    return data.getvalue()


def test_the_archive_is_unpacked_inside_its_folder_only(tmp_path):
    archive = _tar([('g-xtb/bin/xtb', b'#!/bin/sh\necho xtb version 6.7.1\n', 0o755),
                    ('g-xtb/README.md', b'g-xTB', 0o644), ('../outside', b'x', 0o644), ('/etc/evil', b'x', 0o644)])
    folder = install_tools.gxtb_prefix(tmp_path)  # .tools/gxtb
    assert install_tools.unpack_gxtb(archive, 'x.tar.gz', folder) == 3  # «/etc/evil» lands inside
    assert not (folder.parent / 'outside').exists() and (folder / 'etc' / 'evil').is_file()
    # on Windows the program is xtb.exe: the «xtb» of this archive is not it (0.378.2 — the test failed on the runner
    # of GitHub from 0.370.0 on)
    assert install_tools.gxtb_program(tmp_path) == (None if os.name == 'nt' else folder / 'g-xtb' / 'bin' / 'xtb')
    box = io.BytesIO()
    with zipfile.ZipFile(box, 'w') as z:
        z.writestr('g-xtb/bin/xtb.exe', b'MZ')
        z.writestr('..\\escape.txt', b'x')
    assert install_tools.unpack_gxtb(box.getvalue(), 'x.zip', tmp_path / 'win') == 1
    assert not (tmp_path / 'escape.txt').exists()


def test_the_arguments_of_g_xtb():
    calc = Calculation(task='Оптимизация + частоты', xtb_method='gxtb')
    args = inputs.xtb_arguments(calc)
    assert '--gxtb' in args and '--gfn' not in args and '--ohess' in args
    with pytest.raises(ValueError, match='без растворителя'):
        inputs.validate_xtb(WATER, Calculation(task='Энергия', xtb_method='gxtb', solvent='water'))
    uranium = read_xyz('1\nU\nU 0 0 0\n')
    inputs.validate_xtb(uranium, Calculation(task='Энергия', xtb_method='gxtb', multiplicity=5))  # Z ≤ 103
    with pytest.raises(ValueError, match='H–Rn'):
        inputs.validate_xtb(uranium, Calculation(task='Энергия', multiplicity=5))


def test_the_output_of_g_xtb_is_read_with_its_method():
    from pathlib import Path

    from modules.spectrum.readers.xtb import read_xtb

    path = Path(__file__).parents[1] / 'data' / 'gxtb' / 'water_ohess.out'
    r = read_xtb(path.read_text(encoding='utf-8'), path)
    assert r.program == 'xtb 6.7.1 · g-xTB' and r.energies[-1] == pytest.approx(-76.437641477265, abs=1e-9)
    values = [f[1] if isinstance(f, tuple) else f for f in r.frequencies]
    real = sorted(f for f in values if f > 100)
    assert real == pytest.approx([1602.95, 3615.04, 3671.53], abs=0.1)
