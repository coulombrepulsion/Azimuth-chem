"""critic2 (0.373.0): the topology of the density of a crystal from the cubes of «Заряды Бейдера».

Oracles: QTAIM of silicon — one bond point Si–Si at the middle of the bond (2.35 Å), ρ_b ≈ 0.085 a.u. and ∇²ρ < 0
(shared; Gibbs et al., J. Phys. Chem. A 102, 1998; Otero-de-la-Roza, CPC 185, 2014); the Morse sum of a crystal 0;
NaCl — Na–Cl at a/2 with ρ_b ≈ 0.012 a.u., ∇²ρ > 0 (closed shell), six per atom, and the bond path Cl–Cl of the
literature (Pendás, Luaña et al., PRB 1997), charges ±0.86 (Bader, PBE). Data: Quantum ESPRESSO 7.6 (PBE, SSSP)
on the Mac, critic2 1.7 built by install_tools, 2026-12-09.
"""

import io
import os
import tarfile
from pathlib import Path

import pytest

from modules.sextant import install_tools
from modules.spectrum.readers import critic2

DATA = Path(__file__).parents[1] / 'data' / 'critic2'


def result(name):
    text = (DATA / f'{name}.cro').read_text(encoding='utf-8', errors='replace')
    assert critic2.is_critic2(text)
    return critic2.read(text), critic2.valences((DATA / f'{name}_species.txt').read_text(encoding='utf-8'))


def test_silicon():
    r, valence = result('si')
    assert r.done and r.version == '1.7.0' and r.atoms == {'Si': 2} and valence == {'Si': 4.0}
    assert critic2.census(r) == {'nucleus': 2, 'nnattr': 0, 'bond': 4, 'ring': 4, 'cage': 2, 'poincare_hopf': 0}
    [bond] = critic2.bond_kinds(r)
    assert bond.pair == ('Si', 'Si') and bond.length == pytest.approx(2.352, abs=0.002) and bond.per_atom == {'Si': 4}
    assert bond.rho == pytest.approx(0.085, abs=0.002) and bond.laplacian < 0 and bond.nature == 'shared'
    assert [q for _, q in critic2.charges(r, valence)] == pytest.approx([0, 0], abs=1e-3)


def test_rock_salt():
    r, valence = result('nacl')
    assert valence == {'Na': 9.0, 'Cl': 7.0} and r.atoms == {'Na': 1, 'Cl': 1}
    first, second = critic2.bond_kinds(r)
    assert first.pair == ('Cl', 'Na') and first.length == pytest.approx(2.82, abs=0.01)
    assert first.per_atom == {'Cl': 6, 'Na': 6} and first.rho == pytest.approx(0.012, abs=0.001)
    assert first.laplacian > 0 and first.energy > 0 and first.nature == 'closed'
    assert second.pair == ('Cl', 'Cl') and second.per_atom == {'Cl': 12} and second.rho < first.rho
    assert dict(critic2.charges(r, valence)) == pytest.approx({'Na': 0.864, 'Cl': -0.864}, abs=0.01)


def test_the_input_and_the_abramov_energies():
    text = critic2.input_text('azimuth.rho.cube', {'Na': 9.0, 'Cl': 7.0})
    assert 'load azimuth.rho.cube id rho zpsp Cl 7 Na 9\n' in text and 'auto' in text and 'yt' in text
    g, v, h = critic2.abramov(0.0853, -0.1254)
    assert v == pytest.approx(-0.1254 / 4 - 2 * g) and h == pytest.approx(g + v) and h < 0


def test_the_install_of_critic2(tmp_path):
    assert install_tools.critic2_file('linux', 'x86_64')[0] == 'critic2-linux-x86_64.tar.gz'
    assert install_tools.critic2_file('win32', 'AMD64')[0] == 'critic2-windows.zip'
    assert install_tools.critic2_file('darwin', 'arm64') is None  # built from the sources
    assert install_tools.critic2_file('linux', 'aarch64') is None
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w:gz') as tar:
        data = b'GPL'
        info = tarfile.TarInfo('critic2-1.7/LICENSE')
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
        for name, target in (('critic2-1.7/COPYING', 'LICENSE'), ('critic2-1.7/evil', '../../outside')):
            link = tarfile.TarInfo(name)
            link.type, link.linkname = tarfile.SYMTYPE, target
            tar.addfile(link)
    archive = buffer.getvalue()
    install_tools.unpack_gxtb(archive, 'critic2.tar.gz', tmp_path / 'src')
    assert install_tools.unpack_links(archive, tmp_path / 'src') == 1
    assert (tmp_path / 'src' / 'critic2-1.7' / 'COPYING').read_bytes() == b'GPL'
    assert not (tmp_path / 'src' / 'critic2-1.7' / 'evil').exists()
    prefix = install_tools.critic2_prefix(tmp_path)
    (prefix / 'share' / 'critic2' / 'atomdens').mkdir(parents=True)
    (prefix / 'bin').mkdir()
    program = prefix / 'bin' / 'critic2'
    program.write_text('#!/bin/sh\n')
    program.chmod(0o755)
    assert install_tools.critic2_home(program) == (prefix / 'share' / 'critic2').resolve()


def test_compute_critic2_with_a_program_that_answers(tmp_path, monkeypatch):
    """crystal_analysis.compute_critic2: the input beside the run, critic2 run there, its output read into the rows."""
    import shutil
    import sys

    from azimuth import tasks
    from modules.compass.actions import crystal_analysis
    from modules.sextant import qe_inputs

    folder = tmp_path / 'run'
    folder.mkdir()
    (folder / qe_inputs.BADER_CUBES[0]).write_text('cube')
    (folder / 'pw.out').write_text((DATA / 'nacl_species.txt').read_text(encoding='utf-8'))
    fake = tmp_path / 'critic2'
    fake.write_text(f'#!{sys.executable}\nimport shutil, sys\nshutil.copy({str(DATA / "nacl.cro")!r}, sys.argv[2])\n')
    fake.chmod(0o755)
    monkeypatch.setattr(install_tools, 'critic2_program', lambda root=None: fake)
    monkeypatch.setattr(tasks, 'run_waiting', lambda parent, title, work, *a, **k: work(None))
    if shutil.which('sh') is None or os.name == 'nt':  # 0.378.2: Git for Windows has sh, but CreateProcess runs no script
        pytest.skip('the fake program is a POSIX script')
    rows, meta = crystal_analysis.compute_critic2(None, folder)
    assert rows[0][0] == 'Cl–Na' and rows[0][-1] == 'closed' and meta['atoms'] == 2 and meta['version'] == '1.7.0'
    assert 'zpsp Cl 7 Na 9' in (folder / critic2.INPUT).read_text()
    assert (folder / crystal_analysis.CRITIC2_CSV).read_text().splitlines()[1].startswith('Cl–Na,2.82')
