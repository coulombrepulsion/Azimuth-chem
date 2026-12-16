"""The programs of calculation installed and removed without the window (0.357.0, the owner: «сразу же добавить
возможность с помощью MCP сервера и устанавливать и удалять программы»).

§1 PURPOSE
    What «Расчёт → Установить программы для расчёта…» offers, for a language model: which programs Azimuth can install
    here, where each is found, which of them Azimuth itself installed (only those can be removed: its .tools), and
    the installation or the removal as a job of azimuth/headless.Jobs (the script modules.sextant.install_tools, the
    same the window runs; its log in artifacts/mcp).
§2 RULES
    1. offered() — the packages of this system as the window offers them (install_actions.InstallTool.offered):
       MPI, xtb, MOPAC, Quantum ESPRESSO; not on Windows — CREST, NWChem, Psi4; CP2K where it can be had.
    2. A removal needs confirm=True (the model asked the user): the tool says so instead of removing otherwise; a
       program Azimuth did not install is refused by name (install_tools.installed_here).
    3. ORCA and GAMESS are not installed here: their licences give them only after a registration on the sites of
       their authors (the answer says where).
§4 SPECIFICATION
    offered(configured=None) -> [{package, name, found, installed_by_azimuth, size}]; start(jobs, packages,
    remove=False, confirm=False) -> {job, log, command}.
§7 TESTS tests/core/test_headless_install.py.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRATION = {'orca': 'https://orcaforum.kofo.mpg.de/', 'gamess': 'https://www.msg.chem.iastate.edu/gamess/download.html'}  # as install_actions.ORCA_SITE, GAMESS_SITE


def packages_here():
    from modules.sextant import install_tools

    found = ['openmpi', 'xtb', 'mopac', 'qe'] if os.name == 'nt' else ['openmpi', 'xtb', 'crest', 'mopac', 'qe', 'nwchem']
    found += ['psi4', 'pyscf', 'veloxchem']  # every system: PySCF 0.359.0, Psi4 on Windows 0.361.0, VeloxChem 0.363.0
    if not sys.platform.startswith('win'):
        found += ['gpaw', 'siesta']  # macOS and Linux (conda-forge has no Windows build): GPAW 0.366.0, SIESTA 0.367.0
    if os.name != 'nt':
        found += ['dftbplus', 'sparrow']  # DFTB+ 0.360.0, Sparrow 0.362.0: no builds for Windows
    if install_tools.cp2k_installable():
        found.append('cp2k')
    found.append('aimnet2')  # AIMNet2 (0.371.0): PyTorch of conda-forge on every system
    found.append('mace')  # MACE (0.377.0): the same PyTorch; the potential of crystals MACE-MP-0
    if install_tools.gxtb_file() is not None:  # g-xTB (0.370.0): the binaries of GitHub — macOS, Linux x86_64, Windows
        found.append('gxtb')
    if install_tools.critic2_installable():  # critic2 (0.373.0): a build of GitHub, or built here (macOS)
        found.append('critic2')
    return found


def offered(configured=None):
    from modules.sextant import install_tools, runner
    from modules.sextant.install_actions import NAMES

    configured = configured or {}
    rows = []
    for package in packages_here():
        if package == 'openmpi':
            found = runner.find_mpirun()
        elif package == 'qe':
            found = install_tools.qe_program()
        elif package == 'cp2k':
            found = install_tools.cp2k_program()
        elif package == 'pyscf':
            found = install_tools.pyscf_program() or runner.find_program('pyscf', configured.get('pyscf'))
        elif package == 'siesta':
            found = install_tools.siesta_program() or runner.find_program('siesta', configured.get('siesta'))
        elif package == 'gpaw':
            found = install_tools.gpaw_program() or runner.find_program('gpaw', configured.get('gpaw'))
        elif package == 'gxtb':
            found = install_tools.gxtb_program()
        elif package == 'critic2':
            found = install_tools.critic2_program()
        elif package == 'mace':
            found = install_tools.mace_program()
        elif package == 'aimnet2':
            found = install_tools.aimnet2_program() or runner.find_program('aimnet2', configured.get('aimnet2'))
        elif package == 'veloxchem':
            found = install_tools.veloxchem_program() or runner.find_program('veloxchem', configured.get('veloxchem'))
        elif package == 'sparrow':
            found = install_tools.sparrow_program() or runner.find_program('sparrow', configured.get('sparrow'))
        elif package == 'dftbplus':
            found = install_tools.dftb_program() or runner.find_program('dftbplus', configured.get('dftbplus'))
        else:
            found = runner.find_program(package, configured.get(package))
        mine = install_tools.installed_here(package)
        rows.append({'package': package, 'name': NAMES[package], 'found': str(found) if found else None,
                     'installed_by_azimuth': str(mine) if mine else None})
    return {'programs': rows, 'by_registration': REGISTRATION, 'pseudopotentials': pseudopotentials(),
            'note': 'remove only what installed_by_azimuth names; ORCA and GAMESS come from the sites of their '
                    'authors after a registration'}


PSEUDO = ('PBE', 'PBEsol')  # the whole libraries (SSSP); LDA is fetched for the elements of a crystal by its panel


def pseudopotentials(root=None):
    """The libraries of pseudopotentials of Quantum ESPRESSO Azimuth downloads whole, and whether they are here."""
    from modules.sextant import install_tools, qe_pseudo

    root = root or install_tools.default_root()
    return [{'library': key, 'name': qe_pseudo.LIBRARIES[key]['name'], 'installed': qe_pseudo.installed(root, qe_pseudo.LIBRARIES[key]),
             'folder': str(qe_pseudo.folder(root, qe_pseudo.LIBRARIES[key]))} for key in PSEUDO]


def start_pseudo(jobs, libraries):
    """The download of the libraries (PSEUDO) as a job 'tools' — what «Скачать псевдопотенциалы» of the panel of the
    crystal does (0.379.1: without the window there was no way to get PBEsol; the owner, 2026-12-16)."""
    from modules.sextant import install_tools

    libraries = [str(x) for x in (libraries or [])]
    unknown = [x for x in libraries if x not in PSEUDO]
    if not libraries or unknown:
        raise ValueError(f'pseudopotentials: some of {", ".join(PSEUDO)}' + (f' (not {", ".join(unknown)})' if unknown else ''))
    args = [jobs.python, '-m', 'modules.sextant.qe_pseudo', '--root', str(install_tools.default_root()), '--library',
            *libraries]
    return _launch(jobs, args, '[pseudo] done')


def _launch(jobs, args, mark):
    folder = ROOT / 'artifacts' / 'mcp'
    folder.mkdir(parents=True, exist_ok=True)
    ident = jobs._id('install')  # i…: not t… of the tests
    log = folder / f'{ident}.log'
    handle = open(log, 'w', encoding='utf-8')
    group = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {'start_new_session': True}
    process = subprocess.Popen(args, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT,
                               env={**os.environ, 'PYTHONUNBUFFERED': '1', 'PYTHONIOENCODING': 'utf-8',
                                    'PYTHONUTF8': '1'}, **group)
    jobs.jobs[ident] = {'kind': 'tools', 'process': process, 'log': log, 'handle': handle, 'args': args[1:],
                        'started': time.time(), 'remove': False, 'mark': mark}
    return {'job': ident, 'log': str(log), 'command': ' '.join(args[1:]),
            'note': 'follow it with azimuth_wait (a download takes minutes)'}


def start(jobs, packages, remove=False, confirm=False):
    """The installation or the removal as a job 'tools' of jobs (its log in artifacts/mcp)."""
    from modules.sextant import install_tools

    packages = [str(p) for p in (packages or [])]
    known = packages_here()
    unknown = [p for p in packages if p not in known]
    if not packages or unknown:
        raise ValueError(f'packages: some of {", ".join(known)}' + (f' (not {", ".join(unknown)})' if unknown else ''))
    if remove:
        if not confirm:
            raise ValueError('a removal deletes programs from this computer: ask the user, then call again with '
                             'confirm: true')
        foreign = [p for p in packages if install_tools.installed_here(p) is None]
        if foreign:
            raise ValueError('not installed by Azimuth (nothing of its own to remove): ' + ', '.join(foreign))
    root = install_tools.default_root()
    args = [jobs.python, '-m', 'modules.sextant.install_tools', '--root', str(root), *(['--remove'] if remove else []),
            *packages]
    folder = ROOT / 'artifacts' / 'mcp'
    folder.mkdir(parents=True, exist_ok=True)
    ident = jobs._id('install')  # i…: not t… of the tests
    log = folder / f'{ident}.log'
    handle = open(log, 'w', encoding='utf-8')
    group = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {'start_new_session': True}
    process = subprocess.Popen(args, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT,
                               env={**os.environ, 'PYTHONUNBUFFERED': '1', 'PYTHONIOENCODING': 'utf-8',
                                    'PYTHONUTF8': '1'}, **group)
    jobs.jobs[ident] = {'kind': 'tools', 'process': process, 'log': log, 'handle': handle, 'args': args[1:],
                        'started': time.time(), 'remove': bool(remove)}
    return {'job': ident, 'log': str(log), 'command': ' '.join(args[1:]),
            'note': 'follow it with azimuth_wait (an installation takes minutes)'}


def status(ident, entry, lines=40):
    code = entry['process'].poll()
    text = Path(entry['log']).read_text(encoding='utf-8', errors='replace')
    mark = entry.get('mark') or ('[tools] removed' if entry.get('remove') else '[tools] done')
    state = ('running' if code is None else 'stopped' if entry.get('stopped')
             else 'done' if code == 0 and mark in text else 'failed')
    return {'job': ident, 'state': state, 'exit_code': code, 'seconds': round(time.time() - entry['started']),
            'tail': '\n'.join(text.splitlines()[-lines:])}
