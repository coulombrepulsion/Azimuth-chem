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


def test_the_libraries_of_pseudopotentials(tmp_path, monkeypatch):
    """0.379.1: PBE and PBEsol of SSSP are listed and downloaded as a job — the command of the panel's «Скачать
    псевдопотенциалы» (python -m modules.sextant.qe_pseudo); a wrong name is refused before anything starts."""
    import subprocess

    from modules.sextant import install_tools, qe_pseudo

    monkeypatch.setattr(install_tools, 'default_root', lambda: tmp_path)
    listed = headless_install.offered()['pseudopotentials']
    assert [row['library'] for row in listed] == ['PBE', 'PBEsol'] and not any(row['installed'] for row in listed)
    assert listed[1]['name'] == 'SSSP_1.3.0_PBEsol_efficiency' and listed[1]['folder'].endswith(listed[1]['name'])
    started = []

    class Quiet:
        def poll(self):
            return 0

    monkeypatch.setattr(subprocess, 'Popen', lambda args, **k: started.append(args) or Quiet())
    jobs = headless.Jobs()
    for wrong in ([], ['LDA'], ['PBE', 'x']):
        with pytest.raises(ValueError, match='PBE'):
            headless_install.start_pseudo(jobs, wrong)
    assert not started
    found = headless_install.start_pseudo(jobs, ['PBEsol', 'PBE'])
    assert started[0][1:] == ['-m', 'modules.sextant.qe_pseudo', '--root', str(tmp_path), '--library', 'PBEsol', 'PBE']
    entry = jobs.jobs[found['job']]
    entry['handle'].close()
    entry['log'].write_text('[pseudo] 85 elements in x\n[pseudo] done\n', encoding='utf-8')
    assert headless_install.status(found['job'], entry)['state'] == 'done'
    entry['log'].write_text('[pseudo] ERROR: the download differs\n', encoding='utf-8')
    assert headless_install.status(found['job'], entry)['state'] == 'failed'
    # the libraries one after another by one command
    seen = []
    monkeypatch.setattr(qe_pseudo, 'download', lambda root, fetch=None, library=None: seen.append(library['name']))
    assert qe_pseudo.main(['--root', str(tmp_path), '--library', 'PBE', 'PBEsol']) == 0
    assert seen == ['SSSP_1.3.0_PBE_efficiency', 'SSSP_1.3.0_PBEsol_efficiency']
