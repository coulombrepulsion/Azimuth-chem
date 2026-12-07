"""The programs installed and removed without the window (azimuth/headless_install.py, 0.357.0).

Oracles: the packages the window offers on this system (install_actions.InstallTool.offered); a removal is refused
without confirm and for a program Azimuth did not install (its .tools only); the job runs the script of the window
(python -m modules.sextant.install_tools [--remove] …) — a fake python records it and answers as the script does.
"""

import os
import sys

import pytest

from azimuth import headless, headless_install
from modules.sextant import install_tools

POSIX = pytest.mark.skipif(os.name == 'nt', reason='the fake python is a POSIX script')


def test_what_is_offered_and_found():
    found = headless_install.offered()
    names = [row['package'] for row in found['programs']]
    assert names == headless_install.packages_here() and {'xtb', 'mopac', 'openmpi', 'qe'} <= set(names)
    assert all(set(row) == {'package', 'name', 'found', 'installed_by_azimuth'} for row in found['programs'])
    assert 'orca' in found['by_registration'] and 'gamess' in found['by_registration']


@POSIX
def test_install_and_remove_are_jobs_and_a_removal_asks(tmp_path, monkeypatch):
    calls = tmp_path / 'calls.txt'
    fake = tmp_path / 'python'
    fake.write_text(f'#!{sys.executable}\nimport sys\nopen({str(calls)!r}, "a").write(" ".join(sys.argv[1:]) + "\\n")\n'
                    'print("[tools] removed" if "--remove" in sys.argv else "[tools] done", flush=True)\n')
    fake.chmod(0o755)
    jobs = headless.Jobs(python=str(fake))
    with pytest.raises(ValueError, match='packages'):
        headless_install.start(jobs, ['gaussian'])
    monkeypatch.setattr(install_tools, 'installed_here', lambda package, root=None: tmp_path if package == 'xtb' else None)
    with pytest.raises(ValueError, match='confirm'):
        headless_install.start(jobs, ['xtb'], remove=True)
    with pytest.raises(ValueError, match='not installed by Azimuth'):
        headless_install.start(jobs, ['mopac'], remove=True, confirm=True)
    made = headless_install.start(jobs, ['xtb'], remove=True, confirm=True)
    assert made['job'].startswith('i') and jobs.wait(made['job'], 30)['state'] == 'done'
    installed = headless_install.start(jobs, ['mopac'])
    assert jobs.wait(installed['job'], 30)['state'] == 'done'
    lines = calls.read_text().splitlines()
    assert lines[0].endswith('--remove xtb') and lines[1].endswith('mopac') and '--remove' not in lines[1]
    assert all(line.startswith('-m modules.sextant.install_tools --root') for line in lines)
