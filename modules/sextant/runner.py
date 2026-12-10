"""Run ORCA, Psi4, xtb and the other programs of Sextant: find the program, prepare a job folder, start, watch, stop.
Gaussian is no longer run (0.358.0); its outputs in old job folders are still read (progress, finished_normally).

§1 THEORY
    A calculation is a separate program that reads input files in a working folder and writes its output
    there. ORCA reads one input file (the name is its only argument) and prints the output to stdout; for
    more than one process it starts its parts through Open MPI's mpirun, which must be found in PATH, and it
    must be called by its full path. Psi4 reads input.dat and writes the output file named after it (-n: threads). xtb (GFN2-xTB) reads an
    XYZ file and options, prints to stdout and writes xtbopt.xyz, xtbopt.log, g98.out, charges, wbo. The
    input files themselves: modules/sextant/inputs.py. Programs started from the macOS Finder see only the
    system PATH (/usr/bin:/bin:/usr/sbin:/sbin), so Homebrew, conda and the program folders are searched.
§2 ALGORITHM
    find_program: the configured path (when it is a program of that kind), then PATH, then the usual
    install folders (newest-looking name first). A file is ORCA only when an orca_* program lies next to it
    (on Linux /usr/bin/orca is the GNOME screen reader).
    prepare: a new folder <root>/<date>_<time>_<formula>_<program> (suffix -2, -3 … if taken) with the
    input files; the environment adds the program's folder, mpirun's folder and the usual folders to PATH,
    the program's folder to (DY)LD_LIBRARY_PATH (ORCA), OMP_NUM_THREADS = processes, for xtb
    OMP_STACKSIZE = 1G (its documentation asks for a large OpenMP stack), for Psi4 PSI_SCRATCH = the job
    folder. ORCA on several processes: macOS (System Integrity Protection) removes every DYLD_*
    variable when ORCA starts mpirun through /bin/sh, and orca_startup_mpi then cannot load libmpi.40.dylib
    («Library not loaded», signal 6 in Startup); mpi_wrapper() writes a small mpirun into
    <job>/.azimuth-mpi (first in PATH after the ORCA folder) that sets (DY)LD_LIBRARY_PATH again from
    AZIMUTH_(DY)LD_LIBRARY_PATH (not removed) and executes the real mpirun. Job: subprocess.Popen in its own session
    (process group), stdout and stderr into the stdout
    file (ORCA, xtb: that is the output; Psi4: <program>.stdout, the output is its own file);
    poll() is called by a timer of the window; stop() sends SIGTERM to the whole group (ORCA's mpirun and
    its parts too), SIGKILL after 3 s. progress(): optimization cycles and the last energy (ORCA:
    «GEOMETRY OPTIMIZATION CYCLE», «FINAL SINGLE POINT ENERGY»; Gaussian: «Step number», «SCF Done:
    E(…) = E»; Psi4: «@… Final Energy:» lines — every SCF, also those of finite-difference frequencies;
    xtb: «energy:» frames in xtbopt.log, else «TOTAL ENERGY»). finished_normally(): exit code 0 and
    «ORCA TERMINATED NORMALLY» / «Normal termination of Gaussian» without «Error termination» /
    «Psi4 exiting successfully» / xtb «normal termination» or «finished run».
§3 APPLICATIONS
    modules/sextant/workspace.py (the «Запуск расчёта» card, the «Расчёт» menu).
§4 SPECIFICATION
    find_program(kind, configured=None, home=None, path_env=None, system=True) -> Path | None, kind ∈ KINDS;
    system=False leaves out the folders outside home (tests)
    check_program(kind, path) -> Path (ValueError with the reason)
    find_mpirun(orca=None, home=None, path_env=None) -> Path | None
    job_folder(root, molecule, kind, now) -> Path (created)
    mpi_wrapper(folder, mpirun, env) -> env (PATH and AZIMUTH_* changed; scripts mpirun, mpiexec written)
    prepare(kind, program, molecule, calculation, constraints, root, now=None, mpirun=None, neb=None, quick=False,
            text=None) -> JobSpec; text: the input edited by hand
    Job(spec): start(), poll() -> None | int, running, stop(), elapsed(), text(limit), stdout_text(limit)
    progress(kind, text, folder=None) -> (cycles, last_energy | None) and finished_normally(kind, text, code) -> bool —
    with the problems and the stages of an output in runner_diagnosis.py (0.315.1), named here too
    tail(text, lines) -> str; duration(seconds) -> str
    molden_from_gbw(gbw, configured=None) -> Path of <name>.molden.input (orca_2mkl)
    xtb_arguments, xcontrol, xtb_preview, validate_xtb — from inputs.py (kept here for the callers of 0.36.0).
§5 PROCEDURES - below.
§6 NOTES
    ASSUMPTION: the options follow the manuals of xtb 6 and Psi4 1.7 (psi4 input output -n); ORCA ≥ 5 is assumed. The real programs were not run
    in the tests (not installed there); fake programs print their output.
§7 TESTS
    tests/sextant/test_runner.py; tests/test_gui.py::test_sextant_runs_a_program.
§8' ROBUSTNESS
    Nothing is started when the program, mpirun (for more than one ORCA process) or the input is invalid;
    an output larger than the limit is read only at its end for the progress; stop() on a finished job is a
    no-op.
"""

from dataclasses import dataclass, field
from datetime import datetime
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

from modules.sextant.inputs import KINDS, crest_arguments, input_files, validate_xtb, xcontrol, xtb_arguments, xtb_preview  # noqa: F401
from azimuth.core import XTB_ORCA, task_keywords, validate_constraints
from azimuth.i18n import tr
from modules.sextant.runner_diagnosis import (  # noqa: F401 — moved there in 0.315.1, still named here
    _CHUNKED,
    CREST_ZERO_WINDOW,
    KILLED,
    MILESTONES,
    PROBLEMS,
    OutputProgress,
    crest_window_broken,
    diagnose,
    finished_normally,
    milestones,
    problem_keys,
    progress,
)

# the files are named after the calculation (core.file_base); here the output and what the program prints, by
# the base name of the input: ORCA <base>.out (its stdout), Gaussian <base>.log (+ <base>.stdout), Psi4 <base>.out
# (+ <base>.stdout), xtb and CREST print their output: <base>.out
OUTPUT = {'orca': '{}.out', 'gaussian': '{}.log', 'psi4': '{}.out', 'pyscf': '{}.out', 'dftbplus': '{}.out', 'sparrow': '{}.out', 'veloxchem': '{}.out', 'gpaw': '{}.out', 'siesta': '{}.out', 'aimnet2': '{}.out', 'xtb': '{}.out', 'crest': '{}.out', 'mopac': '{}.out',
          'gamess': '{}.log', 'nwchem': '{}.out'}  # both print their output: it is their stdout
STDOUT = {'orca': '{}.out', 'gaussian': '{}.stdout', 'psi4': '{}.stdout', 'pyscf': '{}.out', 'dftbplus': '{}.out', 'sparrow': '{}.out', 'veloxchem': '{}.out', 'gpaw': '{}.out', 'siesta': '{}.out', 'aimnet2': '{}.out', 'xtb': '{}.out', 'crest': '{}.out',
          'mopac': '{}.stdout', 'gamess': '{}.log', 'nwchem': '{}.out'}  # MOPAC writes <name>.out itself
# GAMESS is started by its script rungms (ASSUMPTION: «rungms JOB VERNO NCPUS» of the GAMESS distribution,
# JOB without .inp; the script is set up for its own computer); NWChem — the program nwchem
PROGRAM_NAMES = {'orca': ('orca',), 'psi4': ('psi4',), 'pyscf': ('python3', 'python'), 'dftbplus': ('dftb+',), 'sparrow': ('python3', 'python'), 'veloxchem': ('python3', 'python'), 'gpaw': ('python3', 'python'), 'siesta': ('python3', 'python'), 'aimnet2': ('python3', 'python'), 'xtb': ('xtb',), 'crest': ('crest',),
                 'mopac': ('mopac', 'MOPAC2016.exe'), 'gamess': ('rungms',), 'nwchem': ('nwchem',)}
SYSTEM_BIN = ('/opt/homebrew/bin', '/usr/local/bin', '/opt/local/bin', '/usr/bin', '/bin')
CONDA = ('miniconda3', 'miniforge3', 'mambaforge', 'anaconda3', 'opt/miniconda3', 'opt/anaconda3', 'micromamba')


WINDOWS_PROGRAMS = ('.exe', '.cmd', '.bat', '.com')


def _executable(path, windows=None):
    """A file that starts as a program. On Windows os.access(X_OK) is true of any file there is (a .txt
    passed for xtb) — there a program is a file of the kinds Windows starts (WINDOWS_PROGRAMS)."""
    p = Path(path)
    windows = os.name == 'nt' if windows is None else windows
    try:  # a place the system refuses to look at is no program (0.372.0: WinError 1920 — below an alias of
        found = p.is_file()  # the Microsoft Store, «WindowsApps\\python3.11.exe\\orca.exe», an entry of PATH)
    except OSError:
        return False
    if windows:
        return found and p.suffix.lower() in WINDOWS_PROGRAMS
    return found and os.access(p, os.X_OK)


def _is_orca(path):
    p = Path(path)
    return _executable(p) and any(p.parent.glob('orca_*'))


def _is_pyscf(path, package='pyscf'):
    """A Python whose own packages hold PySCF (the prefix of «Установить программы», or an environment of the user):
    found without starting it. package — the folder of another one (scine_sparrow of Sparrow, 0.362.0)."""
    p = Path(path)
    if not (_executable(p) or (os.name == 'nt' and p.suffix.lower() == '.exe' and p.is_file())):
        return False
    roots = [p.parent.parent / 'lib', p.parent / 'Lib', p.parent.parent / 'Lib']
    for root in roots:
        try:
            if (root / 'site-packages' / package).is_dir() or any(root.glob(f'python3*/site-packages/{package}')):
                return True
        except OSError:
            continue
    return False


def _is_kind(kind, path):
    if kind == 'orca':
        return _is_orca(path)
    if kind == 'pyscf':
        return _is_pyscf(path)
    if kind == 'sparrow':
        return _is_pyscf(path, 'scine_sparrow')
    if kind == 'veloxchem':
        return _is_pyscf(path, 'veloxchem')
    if kind == 'gpaw':
        return _is_pyscf(path, 'gpaw')
    if kind == 'siesta':  # the Python of the prefix of SIESTA: bin/siesta next to it (0.367.0)
        return _executable(path) and _executable(Path(path).parent / 'siesta')
    if kind == 'aimnet2':  # the Python of its prefix with the package aimnet (0.371.0)
        return _is_pyscf(path, 'aimnet')
    return _executable(path)


def _version_key(path):
    return [int(n) for n in re.findall(r'\d+', str(path))]


def _named(base, prefixes):
    try:
        found = [d for d in Path(base).iterdir() if d.is_dir() and d.name.lower().startswith(prefixes)]
    except OSError:
        return []
    return sorted(found, key=_version_key, reverse=True)


def tools_bin():
    """The programs installed by «Установить программы для расчёта» (install_tools.py)."""
    return tools_bins()[0]


def tools_bins():
    """All the folders of those programs — on Windows conda-forge puts them into Library\\bin."""
    from modules.sextant.install_tools import bin_dirs, tool_roots

    # the .tools of this program first, then those of another version next to it (install_tools.tool_roots)
    return [d for root in tool_roots() for d in bin_dirs(root)]


def _search_dirs(kind, home, system=True):
    home = Path(home)
    dirs = list(tools_bins()) if system else []
    outside = (Path('/Applications'), Path('/opt'), Path('/usr/local')) if system else ()
    if kind == 'orca':
        for base in (outside[:1] + (home / 'Applications', home) + outside[1:]):
            for d in _named(base, ('orca',)):
                dirs += [d, d / 'bin']
    else:
        if kind == 'gamess' and system:  # GAMESS built from the user's sources into .tools/gamess/gamess (0.374.2)
            from modules.sextant.gamess_build import gamess_home
            from modules.sextant.install_tools import tool_roots

            dirs += [gamess_home(root) for root in tool_roots()]
        if kind == 'nwchem' and system:  # «Установить программы для расчёта» puts it into .tools/nwchem
            from modules.sextant.install_tools import nwchem_prefix, tool_roots

            dirs += [nwchem_prefix(root) / 'bin' for root in tool_roots()]
        if kind == 'pyscf' and system:  # «Установить программы для расчёта» puts it into .tools/pyscf (0.359.0)
            from modules.sextant.install_tools import pyscf_prefix, tool_roots

            dirs += [d for root in tool_roots() for d in (pyscf_prefix(root) / 'bin', pyscf_prefix(root))]
        if kind == 'siesta' and system:  # «Установить программы для расчёта» puts it into .tools/siesta (0.367.0)
            from modules.sextant.install_tools import siesta_prefix, tool_roots

            dirs += [d for root in tool_roots() for d in (siesta_prefix(root) / 'bin', siesta_prefix(root))]
        if kind == 'aimnet2' and system:  # «Установить программы для расчёта» puts it into .tools/aimnet2 (0.371.0)
            from modules.sextant.install_tools import aimnet2_prefix, tool_roots

            dirs += [d for root in tool_roots() for d in (aimnet2_prefix(root) / 'bin', aimnet2_prefix(root))]
        if kind == 'gpaw' and system:  # «Установить программы для расчёта» puts it into .tools/gpaw (0.366.0)
            from modules.sextant.install_tools import gpaw_prefix, tool_roots

            dirs += [d for root in tool_roots() for d in (gpaw_prefix(root) / 'bin', gpaw_prefix(root))]
        if kind == 'veloxchem' and system:  # «Установить программы для расчёта» puts it into .tools/veloxchem (0.363.0)
            from modules.sextant.install_tools import tool_roots, veloxchem_prefix

            dirs += [d for root in tool_roots() for d in (veloxchem_prefix(root) / 'bin', veloxchem_prefix(root))]
        if kind == 'sparrow' and system:  # «Установить программы для расчёта» puts it into .tools/sparrow (0.362.0)
            from modules.sextant.install_tools import sparrow_prefix, tool_roots

            dirs += [sparrow_prefix(root) / 'bin' for root in tool_roots()]
        if kind == 'dftbplus' and system:  # «Установить программы для расчёта» puts it into .tools/dftbplus (0.360.0)
            from modules.sextant.install_tools import dftb_prefix, tool_roots

            dirs += [dftb_prefix(root) / 'bin' for root in tool_roots()]
        if kind == 'psi4' and system:  # «Установить программы для расчёта» puts it into .tools/psi4
            from modules.sextant.install_tools import psi4_prefix, tool_roots

            dirs += [psi4_prefix(root) / ('Scripts' if os.name == 'nt' else 'bin') for root in tool_roots()]
        system_conda = [Path('/opt/homebrew/Caskroom/miniforge/base'), Path('/opt/miniconda3')] if system else []
        # on Windows conda keeps the programs of an environment in Library\bin (xtb.exe of conda-forge),
        # Scripts and the environment itself, not in bin
        inside = (('Library', 'bin'), ('Scripts',), (), ('bin',)) if os.name == 'nt' else (('bin',),)
        for base in [home / c for c in CONDA] + system_conda:
            dirs += [base.joinpath(*parts) for parts in inside]
            try:
                dirs += [e.joinpath(*parts) for e in sorted((base / 'envs').iterdir(), key=str) for parts in inside]
            except OSError:
                pass
        for base in (home, home / 'Applications') + outside[:2]:
            dirs += [d / 'bin' for d in _named(base, (kind,))]
    return dirs + ([Path(d) for d in SYSTEM_BIN] if system else [])


def find_program(kind, configured=None, home=None, path_env=None, system=True):
    """The program of this kind: the configured path, PATH, the usual folders; None if not found."""
    if kind not in KINDS:
        raise ValueError(kind)
    if configured and _is_kind(kind, configured):
        return Path(configured)
    path_env = os.environ.get('PATH', '') if path_env is None else path_env
    names = PROGRAM_NAMES[kind]
    if os.name == 'nt':  # a .cmd or .bat too (rungms.bat of GAMESS, a wrapper script)
        names = tuple(n + ext for ext in ('.exe', '.cmd', '.bat') for n in names if not n.lower().endswith('.exe')) + \
            tuple(n for n in names if n.lower().endswith('.exe'))
    dirs = [Path(d) for d in path_env.split(os.pathsep) if d] + _search_dirs(kind, home or Path.home(), system)
    for d in dirs:
        for name in names:
            try:
                if _is_kind(kind, d / name):
                    return d / name
            except OSError:  # an entry of PATH the system will not open (a file, an alias of the Store): skipped
                continue
    return None


def check_program(kind, path):
    p = Path(path)
    if not p.is_file():
        raise ValueError(tr('Файл программы не найден.'))
    if not _executable(p):
        raise ValueError(tr('Этот файл нельзя запустить как программу.'))
    if kind == 'orca' and not _is_orca(p):
        raise ValueError(tr('Это не ORCA: рядом нет её частей (файлов orca_*). Укажите файл orca в папке ORCA.'))
    if kind == 'pyscf' and not _is_pyscf(p):
        raise ValueError(tr('В этом Python нет PySCF — укажите python окружения, где он установлен, или поставьте PySCF '
                            '(«Расчёт → Установить программы для расчёта…»).'))
    if kind == 'dftbplus':
        dftb_sets_of(p)
    if kind == 'veloxchem' and not _is_pyscf(p, 'veloxchem'):
        raise ValueError(tr('В этом Python нет VeloxChem — поставьте VeloxChem через «Расчёт → Установить программы для '
                            'расчёта…» или укажите python окружения, где он есть.'))
    if kind == 'siesta' and not _executable(p.parent / 'siesta'):
        raise ValueError(tr('Рядом с этим Python нет программы siesta — поставьте SIESTA через «Расчёт → Установить '
                            'программы для расчёта…» или укажите python окружения, где она есть.'))
    if kind == 'aimnet2' and not _is_pyscf(p, 'aimnet'):
        raise ValueError(tr('В этом Python нет AIMNet2 — поставьте AIMNet2 через «Расчёт → Установить программы для '
                            'расчёта…» или укажите python окружения, где он есть.'))
    if kind == 'gpaw' and not _is_pyscf(p, 'gpaw'):
        raise ValueError(tr('В этом Python нет GPAW — поставьте GPAW через «Расчёт → Установить программы для '
                            'расчёта…» или укажите python окружения, где он есть.'))
    if kind == 'sparrow' and not _is_pyscf(p, 'scine_sparrow'):
        raise ValueError(tr('В этом Python нет SCINE Sparrow — поставьте Sparrow через «Расчёт → Установить программы для '
                            'расчёта…» или укажите python окружения, где он есть.'))
    return p


def dftb_sets_of(program):
    """The folder of the parameter sets for a dftb+: share/slakos beside it (installed by «Установить программы»), else
    that of the DFTB+ of «Установить программы»; ValueError when there is none."""
    from modules.sextant.install_tools import dftb_prefix, dftb_sets, tool_roots

    found = dftb_sets(program) or next((dftb_sets(dftb_prefix(root) / 'bin' / 'dftb+') for root in tool_roots()
                                        if dftb_sets(dftb_prefix(root) / 'bin' / 'dftb+')), None)
    if found is None:
        raise ValueError(tr('Для DFTB+ нет наборов параметров (3ob, mio) — поставьте DFTB+ через «Расчёт → Установить '
                            'программы для расчёта…»: он ставится вместе с ними.'))
    return found


# the scratch files a program leaves when it stops on an error or is stopped (ORCA removes its own .tmp only
# on a normal end): ORCA <base>.tmp, <base>_D0.tmp, <base>.tmp.0…; Gaussian Gau-<pid>.rwf/.int/.d2e/.scr/.inp/.chk
# (GAUSS_SCRDIR is the job folder); Psi4 psi.<pid>.<n>
TEMPORARY = re.compile(r'\.tmp($|\.)|^Gau-\d+\.(rwf|int|d2e|scr|inp|chk)$|^psi\.\d+\.\d+$', re.I)


def clean_temporaries(folder):
    """Removes the scratch files of a finished, failed or stopped job from its folder → their names."""
    removed = []
    try:
        entries = list(Path(folder).iterdir())
    except OSError:
        return removed
    for path in entries:
        if TEMPORARY.search(path.name) and path.is_file():
            try:
                path.unlink()
                removed.append(path.name)
            except OSError:  # Windows: still held by a process that has not died yet
                pass
    return sorted(removed)


MSMPI_PAGE = 'https://learn.microsoft.com/message-passing-interface/microsoft-mpi'  # MS-MPI for ORCA on Windows


def msmpi_dirs(environ=None):
    """Where the installer of Microsoft MPI puts mpiexec.exe (MSMPI_BIN, Program Files) — ORCA on Windows runs
    its parallel parts with it."""
    environ = os.environ if environ is None else environ
    dirs = [Path(environ['MSMPI_BIN'])] if environ.get('MSMPI_BIN') else []
    for root in (environ.get('ProgramFiles', 'C:\\Program Files'), 'C:\\Program Files'):
        dirs.append(Path(root) / 'Microsoft MPI' / 'Bin')
    return dirs


def find_mpirun(orca=None, home=None, path_env=None, windows=None, environ=None):
    windows = os.name == 'nt' if windows is None else windows
    path_env = os.environ.get('PATH', '') if path_env is None else path_env
    dirs = [Path(d) for d in path_env.split(os.pathsep) if d]
    if windows:
        dirs = msmpi_dirs(environ) + dirs
    if orca is not None:
        dirs.insert(0, Path(orca).parent)
    home = Path(home or Path.home())
    at = 1 if orca is not None else 0
    dirs[at:at] = tools_bins()  # .tools/calc of the program folder (Library\bin on Windows)
    dirs += [home / c / 'bin' for c in CONDA] + [Path('/opt/openmpi/bin'), home / 'openmpi' / 'bin']
    dirs += [Path(d) for d in SYSTEM_BIN]
    for d in dirs:
        for name in ('mpiexec.exe', 'mpirun.exe') if windows else ('mpirun',):
            if _executable(d / name):
                return d / name
    return None


def _safe(text):
    return re.sub(r'[^0-9A-Za-z_.-]+', '', text)[:40] or 'molecule'


def default_jobs_root(home=None, windows=None, environ=None):
    """Where the folders of the calculations are made until the user chooses another folder. macOS and Linux:
    «Documents/Azimuth/Расчёты», as before. Windows: ORCA, xtb and the other programs there do not open files on a path
    with letters outside Latin, so the folder is «Documents\\Azimuth\\Calculations», and when the home folder itself
    has such letters (a user name in Cyrillic) — «C:\\Users\\Public\\Documents\\Azimuth\\Calculations», or the
    root of the system drive."""
    from azimuth.project_folders import documents_folder

    windows = os.name == 'nt' if windows is None else windows
    environ = os.environ if environ is None else environ
    if not windows:
        return documents_folder(home, False) / 'Azimuth' / 'Расчёты'
    first = documents_folder(home, True) / 'Azimuth' / 'Calculations'  # the real «Документы» (OneDrive …)
    public = environ.get('PUBLIC', '')
    if str(first).isascii():
        found = first
    elif public and public.isascii():
        found = Path(public) / 'Documents' / 'Azimuth' / 'Calculations'
    else:
        found = Path(environ.get('SystemDrive', 'C:') + '\\') / 'Azimuth' / 'Calculations'
    if home is None:  # the real one: written to, else a folder Windows allows (project_folders.writable_root)
        from azimuth.project_folders import writable_root

        return writable_root(found, fallback_roots(windows, environ))
    return found


def latin_path(path, windows=None):
    """False when the path would trouble a calculation program on Windows (letters outside ASCII); always
    True elsewhere."""
    windows = os.name == 'nt' if windows is None else windows
    return not windows or str(path).isascii()


def start_orbitals(kind, calculation):
    """The .gbw to start from (MORead of ORCA) as a Path, or None; ValueError when it is gone."""
    if kind != 'orca' or not getattr(calculation, 'guess', ''):
        return None
    path = Path(calculation.guess).expanduser()
    if not path.is_file():
        raise ValueError(tr(f'Файл начальных орбиталей не найден: {path}. Выберите другой или уберите его.'))
    return path


def copy_start_orbitals(path, folder):
    """The copy named core.GUESS_FILE in the job folder (ORCA reads it by %moinp); nothing without a path."""
    if path is None:
        return None
    import shutil

    from azimuth.core import GUESS_FILE

    target = Path(folder) / GUESS_FILE
    shutil.copyfile(path, target)
    return target


def fallback_roots(windows=None, environ=None):
    """Where the folders of the calculations go when the chosen one cannot be made (Windows: «Документы» in OneDrive
    not synced, closed by «Контролируемый доступ к папкам» of Defender, a folder of another disk gone): the root of the
    system drive, the local application data, the temporary folder — Latin paths only on Windows."""
    import tempfile

    windows = os.name == 'nt' if windows is None else windows
    environ = os.environ if environ is None else environ
    found = []
    if windows:  # not the public «Документы»: Controlled folder access guards them as well
        found.append(Path(environ.get('SystemDrive', 'C:') + '\\') / 'Azimuth' / 'Calculations')
        if environ.get('LOCALAPPDATA'):
            found.append(Path(environ['LOCALAPPDATA']) / 'Azimuth' / 'Calculations')
    found.append(Path(tempfile.gettempdir()) / 'Azimuth' / 'Calculations')
    return [p for p in found if not windows or str(p).isascii()] or found


# the root really used by the last job_folder when the asked one could not be made: (asked, used, the error), for
# the message of Sextant (run_actions); None — the asked one
last_fallback = None


def usable_root(root, fallbacks=None):
    """root made (with its parents), or the first of fallbacks (fallback_roots()) that can be made and written to;
    last_fallback tells which and why. OSError when none can."""
    global last_fallback

    root = Path(root)
    last_fallback = None
    try:
        root.mkdir(parents=True, exist_ok=True)
        if root.is_dir():
            return root
        problem = OSError(tr('папка не появилась'))
    except OSError as exc:
        problem = exc
    for other in fallbacks if fallbacks is not None else fallback_roots():
        try:
            other = Path(other)
            other.mkdir(parents=True, exist_ok=True)
            probe = other / '.azimuth-write-test'
            probe.write_text('ok', encoding='utf-8')
            probe.unlink()
        except OSError:
            continue
        last_fallback = (root, other, problem)
        return other
    raise OSError(tr('Не удалось создать папку для расчётов {}: {}. Выберите другую папку значком папки в '
                     'Секстанте.').format(root, problem))


def job_folder(root, molecule, kind, now, fallbacks=None):
    root = usable_root(root, fallbacks)
    base = f'{now:%Y-%m-%d_%H-%M-%S}_{_safe(molecule.formula)}_{kind}'
    folder, n = root / base, 1
    while folder.exists():
        n += 1
        folder = root / f'{base}-{n}'
    folder.mkdir()
    return folder


@dataclass(frozen=True)
class JobSpec:
    kind: str
    folder: Path
    command: tuple
    output: Path
    env: dict = field(repr=False)
    stdout: Path = None  # None: the output itself


def environment(program, kind, cores, mpirun=None, base=None, folder=None):
    env = dict(os.environ if base is None else base)
    here = Path(program).parent
    dirs = [str(here)] + ([str(Path(mpirun).parent)] if mpirun else [])
    dirs += [d for d in SYSTEM_BIN if d not in dirs]
    old = [d for d in env.get('PATH', '').split(os.pathsep) if d and d not in dirs]
    env['PATH'] = os.pathsep.join(dirs + old)
    library = 'DYLD_LIBRARY_PATH' if sys.platform == 'darwin' else 'LD_LIBRARY_PATH'
    if kind == 'crest':  # CREST calls xtb: the folder of an xtb found next to it or in PATH
        env['OMP_STACKSIZE'] = '1G'
    if kind == 'orca':
        env[library] = os.pathsep.join(filter(None, (str(here), env.get(library, ''))))
    if mpirun:  # ORCA loads libmpi from the folder of mpirun; a conda Open MPI needs OPAL_PREFIX
        mpi_root = Path(mpirun).parent.parent
        parts = [p for p in env.get(library, '').split(os.pathsep) if p]
        parts.insert(1 if kind == 'orca' else 0, str(mpi_root / 'lib'))  # after the program's own
        env[library] = os.pathsep.join(parts)
        if (mpi_root / 'conda-meta').is_dir():
            env['OPAL_PREFIX'] = str(mpi_root)
    env['OMP_NUM_THREADS'] = str(cores)
    if kind == 'xtb':
        env['OMP_STACKSIZE'] = '1G'
        env['OMP_MAX_ACTIVE_LEVELS'] = '1'
    if kind == 'psi4' and folder is not None:
        env['PSI_SCRATCH'] = str(folder)
    if kind == 'psi4' and os.name == 'nt':  # Psi4 of a conda prefix on Windows (0.361.0): its DLLs in PATH
        from modules.sextant.install_tools import conda_windows_path

        env['PATH'] = os.pathsep.join(conda_windows_path(program) + [env['PATH']])
    if kind in ('sparrow', 'veloxchem', 'gpaw', 'siesta', 'aimnet2'):  # the packages of its own prefix, not the user's
        env['PYTHONNOUSERSITE'] = '1'
        env['PYTHONUNBUFFERED'] = '1'
    if kind == 'pyscf':  # its scratch in the job folder; the packages of its own prefix, not those of the user
        env['PYTHONNOUSERSITE'] = '1'
        env['PYTHONUNBUFFERED'] = '1'
        if folder is not None:
            env['PYSCF_TMPDIR'] = str(folder)
    if kind == 'dftbplus':  # the program and its parameter sets for the script of Sextant
        env['DFTB'] = str(program)
        try:
            env['SKDIR'] = str(dftb_sets_of(program))
        except ValueError:
            pass
    if kind == 'nwchem':  # a NWChem of conda-forge: its own MPI and basis library without activating its environment
        from modules.sextant.install_tools import nwchem_environment

        env.update(nwchem_environment(program))
    return env


def xtb_for_orca(orca, configured=None, environ=None):
    """The program xtb ORCA is to call for «! XTB2», or None when ORCA finds it by itself (otool_xtb next to ORCA, or
    XTBEXE already set). ORCA 6.0.1 without either: «otool_xtb not available. Trying xtb instead ... failed! Please set
    the XTBEXE environment variable» (code 52). ValueError when there is no xtb on this computer."""
    environ = os.environ if environ is None else environ
    here = Path(orca).parent
    if environ.get('XTBEXE') or any((here / name).is_file() for name in ('otool_xtb', 'otool_xtb.exe')):
        return None
    if configured is None:
        try:
            from azimuth.settings import open_settings

            configured = open_settings().value('programs/xtb', '') or None
        except Exception:  # noqa: BLE001 — no settings (no Qt): the usual folders
            configured = None
    found = find_program('xtb', configured)
    if found is None:
        raise ValueError(tr('Для GFN2-xTB в ORCA нужна программа xtb, она не найдена: «Расчёт → Установить программы для '
                            'расчёта…» ставит её.'))
    return found


MPI_WRAPPER = '.azimuth-mpi'


def mpi_wrapper(folder, mpirun, env):
    """An mpirun that restores the library path macOS removes on the way through /bin/sh."""
    import shlex

    target = Path(folder) / MPI_WRAPPER
    target.mkdir(exist_ok=True)
    env = dict(env)
    lines = ['#!/bin/sh', '# Azimuth: macOS removes DYLD_* when ORCA calls mpirun through /bin/sh; set them again.']
    for name in ('DYLD_LIBRARY_PATH', 'LD_LIBRARY_PATH'):
        if env.get(name):
            env['AZIMUTH_' + name] = env[name]
            lines.append(f'export {name}="$AZIMUTH_{name}"')
    for tool in ('mpirun', 'mpiexec'):
        real = Path(mpirun).with_name(tool) if tool != 'mpirun' and _executable(Path(mpirun).with_name(tool)) else Path(mpirun)
        path = target / tool
        path.write_text('\n'.join(lines + [f'exec {shlex.quote(str(real))} "$@"']) + '\n', encoding='utf-8')
        path.chmod(0o755)
    parts = [d for d in env.get('PATH', '').split(os.pathsep) if d]
    parts.insert(1 if parts else 0, str(target))
    env['PATH'] = os.pathsep.join(parts)
    return env


def prepare(kind, program, molecule, calculation, constraints, root, now=None, mpirun=None, neb=None, quick=False,
            text=None, crest=None):
    """Check everything, then create the job folder with its input; returns what Job starts. text: the
    input file as edited by hand in Sextant (ORCA, Psi4 …) — written instead of the generated one."""
    if kind not in KINDS:
        raise ValueError(kind)
    program = check_program(kind, program)
    files = input_files(kind, molecule, calculation, constraints, neb)  # validates
    if text is not None and kind in ('orca', 'psi4', 'mopac', 'gamess', 'nwchem'):  # MOPAC too
        if not text.strip():
            raise ValueError(tr('Входной файл пуст.'))
        main = next(iter(files))
        files[main] = text.rstrip('\n') + '\n'  # every program reads a last line only with its newline
    if kind == 'orca' and calculation.cores > 1 and mpirun is None:
        if os.name == 'nt':  # on Windows ORCA works with Microsoft MPI, not Open MPI
            raise ValueError(tr('Для нескольких процессов ORCA на Windows нужен Microsoft MPI (mpiexec.exe), он не найден. '
                                'Поставьте 1 процесс или установите MS-MPI (кнопка «Установить MS-MPI…»; '
                                'нужен файл msmpisetup.exe) и перезапустите программу.'))
        raise ValueError(
            tr('Для нескольких процессов ORCA нужен Open MPI (программа mpirun), он не найден. Поставьте 1 процесс или установите Open MPI.')
        )
    guess = start_orbitals(kind, calculation)  # checked before the folder is made
    # GFN2-xTB of ORCA, and xtb as the low level of QM/QM2 — ORCA starts the program xtb for both
    xtb = xtb_for_orca(program) if kind == 'orca' and (
        getattr(calculation, 'method', '') == XTB_ORCA
        or getattr(calculation, 'qm_atoms', '').strip() and getattr(calculation, 'qm2_method', '') == 'XTB') else None
    folder = job_folder(root, molecule, kind, now or datetime.now())
    for name, text in files.items():
        (folder / name).write_text(text, encoding='utf-8')
    copy_start_orbitals(guess, folder)
    main = next(iter(files))  # <base>.inp / .dat / .xyz …
    base = Path(main).stem
    if kind == 'orca':
        command = (str(program.resolve()), main)
    elif kind == 'psi4':
        command = (str(program), main, OUTPUT['psi4'].format(base), '-n', str(calculation.cores))
    elif kind == 'pyscf':  # the script of Sextant in the folder of the job (its .molden is written there)
        command = (str(program), '-u', main)
    elif kind == 'veloxchem':  # the script of Sextant (modules/sextant/veloxchem_inputs.py, 0.363.0)
        command = (str(program), '-u', main)
    elif kind == 'siesta':  # the script of Sextant (modules/sextant/siesta_inputs.py, 0.367.0)
        if os.name == 'nt':
            raise ValueError(tr('SIESTA для Windows не собран — считайте на сервере, на macOS или Linux.'))
        command = (str(program), '-u', main)
    elif kind == 'gpaw':  # the script of Sextant (modules/sextant/gpaw_inputs.py, 0.366.0)
        if os.name == 'nt':
            raise ValueError(tr('GPAW для Windows не собран — считайте на сервере, на macOS или Linux.'))
        command = (str(program), '-u', main)
    elif kind in ('sparrow', 'aimnet2'):  # the scripts of Sextant (sparrow_inputs.py 0.362.0, aimnet2_inputs.py 0.371.0)
        command = (str(program), '-u', main)
    elif kind == 'dftbplus':  # the shell script of Sextant: DFTB+ once or twice (modules/sextant/dftb_inputs.py)
        if os.name == 'nt':
            raise ValueError(tr('DFTB+ для Windows не собран — считайте на сервере, на macOS или Linux.'))
        dftb_sets_of(program)
        command = ('/bin/sh', main)
    elif kind == 'crest':
        command = (str(program), *crest_arguments(calculation, quick, xyz=main, **(crest or {})))  # ewin, mdlen
    elif kind == 'mopac':  # «mopac name.mop» in the folder of the job
        command = (str(program), main)
    elif kind == 'gamess':  # «rungms name 00 n» — the job name without .inp, version 00, processes
        command = (str(program), base, '00', str(calculation.cores))
    elif kind == 'nwchem':  # one process «nwchem name.nw»; more — through mpirun
        if calculation.cores > 1:  # the mpirun of its own prefix first (NWChem of «Установить программы»)
            own = Path(program).parent / 'mpirun'
            found = (own if _executable(own) else None) or mpirun or find_mpirun(program)
            if found is None:
                raise ValueError(tr('Для нескольких процессов NWChem нужен mpirun (Open MPI), он не найден. Поставьте '
                                    '1 процесс или установите Open MPI.'))
            command = (str(found), '-np', str(calculation.cores), str(program), main)
        else:
            command = (str(program), main)
    else:
        fixed = validate_constraints(constraints, len(molecule.atoms)) if 'Opt' in task_keywords(calculation) else ()
        command = (str(program), *xtb_arguments(calculation, fixed, xyz=main))
    env = environment(program, kind, calculation.cores, mpirun if kind == 'orca' else None, folder=folder)
    if xtb is not None:  # ORCA starts the program xtb for «! XTB2» by this variable
        env['XTBEXE'] = str(xtb)
    if kind == 'orca' and mpirun is not None and calculation.cores > 1 and os.name != 'nt':
        env = mpi_wrapper(folder, mpirun, env)
    return JobSpec(kind, folder, command, folder / OUTPUT[kind].format(base), env, folder / STDOUT[kind].format(base))


def _read_end(path, limit):
    try:
        with open(path, 'rb') as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - limit))
            return f.read().decode('utf-8', errors='replace')
    except OSError:
        return ''


def kill_tree(pid):
    """Windows: the process pid and every process it started (taskkill /T /F); False when taskkill could not
    do it (the caller then ends the process itself)."""
    try:
        done = subprocess.run(['taskkill', '/T', '/F', '/PID', str(int(pid))], capture_output=True, timeout=20,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


class Job:
    """One running program; poll() from a timer, never blocks."""

    def __init__(self, spec):
        self.spec = spec
        self.process = None
        self.code = None
        self.started = None
        self.finished = None
        self.stopped = False
        self._kill_at = None

    def start(self):
        out = open(self.spec.stdout or self.spec.output, 'wb')
        try:
            kwargs = {}
            if os.name == 'nt':
                # and no console window — ORCA, xtb and their parts (mpiexec) run hidden, the output goes to
                # the file as before (azimuth/consoles.py does the same for every child)
                hidden = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
                kwargs['creationflags'] = subprocess.CREATE_NEW_PROCESS_GROUP | hidden
            else:
                kwargs['start_new_session'] = True
            self.process = subprocess.Popen(
                self.spec.command,
                cwd=self.spec.folder,
                env=self.spec.env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.STDOUT,
                **kwargs,
            )
        except OSError as exc:
            raise ValueError(tr('Программа не запустилась: ') + str(exc)) from exc
        finally:
            out.close()
        self.started = time.monotonic()
        return self

    @property
    def running(self):
        return self.process is not None and self.code is None

    def poll(self):
        if self.process is None:
            return None
        if self.code is None:
            code = self.process.poll()
            if code is None:
                if self._kill_at is not None and time.monotonic() >= self._kill_at:
                    self._signal(getattr(signal, 'SIGKILL', signal.SIGTERM))
                    self._kill_at = None
                return None
            self.code = code
            self.finished = time.monotonic()
            clean_temporaries(self.spec.folder)  # after any end, an error and a stop too
        return self.code

    def _signal(self, number):
        try:
            if os.name == 'nt':
                # the program and all it started (orca_scf, orca_scfhess …, mpiexec and its processes; the
                # interpreter behind a launcher). terminate() ended only the program started — its parts went on
                # computing after «Остановить». Windows has no gentler stop for a console program: at once.
                if not kill_tree(self.process.pid):
                    self.process.kill()
            else:
                os.killpg(self.process.pid, number)
        except (ProcessLookupError, PermissionError, OSError):
            pass

    def stop(self):
        if not self.running:
            return
        self.stopped = True
        self._signal(signal.SIGTERM)
        self._kill_at = time.monotonic() + 3.0

    def elapsed(self):
        if self.started is None:
            return 0.0
        return (self.finished or time.monotonic()) - self.started

    def text(self, limit=32_000_000):
        """The output of the program ('' while it does not exist)."""
        return _read_end(self.spec.output, limit)

    def stdout_text(self, limit=1_000_000):
        """What the program printed (for Gaussian and Psi4 separate from the output: their error messages)."""
        return _read_end(self.spec.stdout or self.spec.output, limit)


def path_file(spec):
    """The minimum-energy path ORCA writes after a NEB run, or None. ASSUMPTION: the name
    <input>_MEP_trj.xyz of ORCA 5/6."""
    candidate = spec.folder / (spec.output.stem + '_MEP_trj.xyz')  # named after the calculation
    return candidate if candidate.is_file() else None


def tail(text, lines=12):
    return '\n'.join(text.rstrip('\n').splitlines()[-lines:])


def duration(seconds):
    seconds = int(round(seconds))
    s, m, h = tr('с'), tr('мин'), tr('ч')  # units, not patterns: «{} с» would also match «2 мин 05 с»
    if seconds < 60:
        return f'{seconds} {s}'
    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return f'{minutes} {m} {seconds:02d} {s}'
    hours, minutes = divmod(minutes, 60)
    return f'{hours} {h} {minutes:02d} {m}'


def molden_from_gbw(gbw, configured=None, timeout=120):
    """The orbitals of an ORCA result as a Molden file: ORCA keeps them in <name>.gbw, and its own tool
    orca_2mkl (next to the orca program) writes <name>.molden.input next to it — what Spectrum and Compass read.
    An existing Molden file newer than the .gbw is used as it is. ValueError with a message otherwise."""
    gbw = Path(gbw)
    if not gbw.is_file():
        raise ValueError(tr('Нет файла орбиталей ORCA: ') + gbw.name)
    target = gbw.with_name(gbw.stem + '.molden.input')
    if target.is_file() and target.stat().st_mtime >= gbw.stat().st_mtime:
        return target
    orca = find_program('orca', configured)
    if orca is None:
        raise ValueError(tr('Орбитали ORCA лежат в файле .gbw; прочитать его может программа orca_2mkl из ORCA. ORCA не найдена — укажите её в Секстанте («Указать…»).'))
    tool = Path(orca).with_name('orca_2mkl' + ('.exe' if os.name == 'nt' else ''))
    if not tool.is_file():
        raise ValueError(tr('Рядом с ORCA нет программы orca_2mkl: ') + str(tool.parent))
    try:
        subprocess.run(
            [str(tool), gbw.stem, '-molden'], cwd=str(gbw.parent), env=environment(orca, 'orca', 1),
            capture_output=True, timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(tr('orca_2mkl не сработала: ') + str(exc)) from exc
    if not target.is_file():
        raise ValueError(tr('orca_2mkl не записала файл Molden: ') + target.name)
    return target
