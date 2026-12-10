"""GAMESS built here from the sources the user downloaded from its site (the owner, 0.374.2: «Мне предоставили гамесс»).

§1 PURPOSE
    The license of GAMESS (Iowa State University) lets nobody give its sources or programs away: every user registers
    on its site and downloads them. Azimuth therefore carries none of GAMESS: it builds the folder the user downloaded
    into .tools/gamess and sets its script rungms up for the calculations of Sextant (runner: «rungms JOB 00 N»).
§2 ALGORITHM
    1. The compilers of conda-forge into the prefix .tools/gamess: gfortran 13 (GAMESS 2024.2 knows gfortran up to
       14.1; its script comp takes 11.*–13.* for mac64), make and GNU sed (its Makefile parses compall with GNU
       expressions the sed of macOS refuses).
    2. The sources copied into .tools/gamess/gamess (the folder of the user is not changed; .git, objects and
       programs of an earlier build left out).
    3. install.info written here as its interactive script config writes it for the answers «mac64, gfortran
       <version>, vecLib, sockets, no plug-ins» — with POSIX shared memory (System V of macOS is 4 MB).
    4. `make ddi` and `make -j N` by «<manager> run -p <prefix>» (the compilers of the prefix on PATH).
    5. The programs gamess.00.x and ddikick.x are given the folder lib of the prefix as an rpath (libgfortran) and
       signed again (codesign -s -: a changed program is not started on Apple silicon otherwise).
    6. rungms: its path of the input by «readlink -f JOB.inp» (readlink of macOS finds no «JOB»); GMSPATH — this folder; SCR — a folder of its own in the temporary folder; USERSCR — the folder of the
       job (the .dat of the run next to the .log) unless its path has a space (csh cuts it there): SCR then.
    7. Checked by RHF/STO-3G of water: «EXECUTION OF GAMESS TERMINATED NORMALLY» and «FINAL RHF ENERGY IS».
§3 APPLICATIONS
    Sextant: «Расчёт → Установить программы для расчёта…», the row of GAMESS («Собрать из скачанной папки…»);
    runner.find_program('gamess') looks into gamess_home of every tool root.
§4 SPECIFICATION
    SITE; BUILD — the packages of conda-forge; gamess_prefix(root), gamess_home(root) -> Path;
    gamess_program(root=None) -> Path | None (rungms of a finished build); is_sources(folder) -> bool;
    sources_version(folder) -> str; buildable() -> bool (macOS only); install_info(home, verno, osx='11') -> str;
    set_up_rungms(text, home) -> str; build(tool, root, sources) -> exit code; check(program) -> str.
§5 PROCEDURES - below.
§6 NOTES
    ASSUMPTION: the layout of GAMESS 2024.2.1 (comp, compall, lked, Makefile, ddi/compddi, rungms, gms-files.csh,
    VERSION.md); the build of another version may need another gfortran (its comp says which).
    A path with a space (~/Library/Application Support of the installed application) breaks the csh scripts of
    GAMESS: the build then goes to ~/.azimuth/gamess.
    Windows: GAMESS has builds of its own for Windows (on its site); Azimuth does not build it there.
§7 TESTS
    tests/sextant/test_gamess_build.py.
§8' ROBUSTNESS
    Every failure prints its reason and returns a non-zero code; nothing out of the prefix is written.
"""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

SITE = 'https://www.msg.chem.iastate.edu/gamess/download.html'
BUILD = ('gfortran=13', 'make', 'sed')  # GNU sed: the Makefile of GAMESS reads compall with it (BSD sed refuses)
VERNO = '00'
LEFT_OUT = ('.git', '*.o', '*.mod', '*.x', 'install.info', 'gamess.lis')
CHECK = (' $CONTRL SCFTYP=RHF RUNTYP=ENERGY $END\n $BASIS GBASIS=STO NGAUSS=3 $END\n $DATA\nwater\nC1\n'
         'O 8.0 0.0 0.0 0.1173\nH 1.0 0.0 0.7572 -0.4692\nH 1.0 0.0 -0.7572 -0.4692\n $END\n')


def gamess_prefix(root):
    """The folder of GAMESS: .tools/gamess of the program, or ~/.azimuth/gamess when that path has a space."""
    folder = Path(root) / '.tools' / 'gamess'
    return Path.home() / '.azimuth' / 'gamess' if ' ' in str(folder) else folder


def gamess_home(root):
    """GMSPATH: the copy of the sources, the programs and rungms."""
    return gamess_prefix(root) / 'gamess'


def buildable():
    return sys.platform == 'darwin'


def gamess_program(root=None):
    """rungms of a finished build (gamess.00.x and ddikick.x next to it), or None."""
    if root is not None:
        roots = [Path(root)]
    else:
        from modules.sextant.install_tools import tool_roots

        roots = tool_roots()
    for base in roots:
        home = gamess_home(base)
        script = home / 'rungms'
        if script.is_file() and (home / f'gamess.{VERNO}.x').is_file() and (home / 'ddikick.x').is_file():
            return script
    return None


def is_sources(folder):
    """The folder of the sources of GAMESS as its site gives them."""
    folder = Path(folder)
    return all((folder / name).is_file() for name in ('comp', 'compall', 'lked', 'rungms', 'Makefile')) and \
        (folder / 'source').is_dir() and (folder / 'ddi' / 'compddi').is_file()


def sources_version(folder):
    """«v2024.2.1» of VERSION.md, or ''."""
    try:
        text = (Path(folder) / 'VERSION.md').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''
    found = re.search(r'#\s*Version\s*\n\s*(\S+)', text)
    return found.group(1) if found else ''


def install_info(home, gfortran, osx='11'):
    """install.info of config for mac64, gfortran «13.3», vecLib, sockets, POSIX shared memory and no plug-ins.
    POSIX, not System V: macOS gives a System V segment of 4 MB at most (kern.sysv.shmmax, raised only by root), and
    DDI of a run of one process asks for ~160 MB («shmget returned an error … EINVAL»)."""
    lines = ['#!/bin/csh -f', '', '#   Compilation configuration for GAMESS (written by Azimuth)', '',
             f'setenv GMS_VERSION           {VERNO}', f'setenv GMS_PATH              {home}',
             f'setenv GMS_BUILD_DIR         {home}', 'setenv GMS_TARGET            mac64',
             'setenv GMS_HPC_SYSTEM_TARGET generic', 'setenv GMS_ARCH              arm',
             f'setenv GMS_MAC_OSX_VERNO     {osx}', 'setenv GMS_FORTRAN           gfortran',
             f'setenv GMS_GFORTRAN_VERNO    {gfortran}', 'setenv GMS_MATHLIB           vecLib',
             'setenv GMS_THREADED_BLAS     false', 'setenv GMS_LAPACK_LINK_LINE  ""',
             'setenv GMS_DDI_COMM          sockets', 'setenv GMS_MSUAUTO           false',
             'setenv GMS_HPCCHEM           false', 'setenv GMS_HPCCHEM_PATH      ',
             'setenv GMS_HPCCHEM_USE_DATA_SERVERS false', 'setenv GMS_PHI               none',
             'setenv GMS_SHMTYPE           posix', 'setenv GMS_OPENMP            false',
             'setenv GMS_OPENMP_OFFLOAD    false', 'setenv GMS_USE_HIPFORT       false',
             'setenv USE_CUBLAS            false', 'setenv USE_HIPBLAS           false',
             'setenv GMS_LIBXC             false', 'setenv GMS_MDI               false',
             'setenv  GMS_VM2              false', 'setenv  TINKER               false',
             'setenv  VB2000               false', 'setenv  XMVB                 false',
             'setenv  NEO                  false', 'setenv  NBO                  false',
             'setenv  RISM                 false', "setenv GMS_FPE_FLAGS        ''", '']
    return '\n'.join(lines)


SET_UP = '''set GMSPATH={home}
if ($?TMPDIR) then
   set SCR=$TMPDIR/azimuth-gamess-$$
else
   set SCR=/tmp/azimuth-gamess-$$
endif
mkdir -p $SCR
set USERSCR=$SCR
if ("$cwd" !~ "* *") set USERSCR=$cwd'''


def set_up_rungms(text, home):
    """rungms with GMSPATH, SCR and USERSCR of Azimuth instead of the three lines «set …=~/gamess…» of GAMESS."""
    lines = text.splitlines()
    names = ('set SCR=', 'set USERSCR=', 'set GMSPATH=')
    places = [i for i, line in enumerate(lines) if line.startswith(names)]
    if len(places) < 3:
        raise ValueError('rungms: no lines «set SCR=», «set USERSCR=», «set GMSPATH=»')
    first = places[0]
    kept = [line for i, line in enumerate(lines) if i not in places[:3]]
    kept[first:first] = SET_UP.format(home=home).splitlines()
    # «readlink -f water» of macOS prints nothing for a file that is not there (water.inp is): the input itself
    kept = [line.replace('`readlink -f $JOB`', '`readlink -f $JOB:r.inp`') for line in kept]
    return '\n'.join(kept) + '\n'


def _run(argv, env, cwd=None):
    """A command with its output copied to this output (the log of the window); its exit code."""
    try:
        process = subprocess.Popen([str(a) for a in argv], env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except OSError as exc:
        print(f'[tools] ERROR: {argv[0]} does not start: {exc}', flush=True)
        return 1
    for line in iter(process.stdout.readline, b''):
        print(line.decode('utf-8', 'replace').rstrip(), flush=True)
    process.stdout.close()
    return process.wait()


def gfortran_version(tool, prefix, env):
    """«13.3» of `gfortran -dumpversion` of the prefix, or ''."""
    try:
        said = subprocess.run([str(tool), 'run', '-p', str(prefix), 'gfortran', '-dumpversion'], env=env,
                              capture_output=True, text=True, timeout=120, encoding='utf-8', errors='replace')
    except (OSError, subprocess.SubprocessError):
        return ''
    found = re.search(r'(\d+)\.(\d+)', said.stdout)
    return f'{found.group(1)}.{found.group(2)}' if found else ''


def _fix_programs(home, lib):
    """libgfortran of the prefix by an rpath; the programs signed again (Apple silicon starts no changed program)."""
    for name in (f'gamess.{VERNO}.x', 'ddikick.x'):
        program = home / name
        said = subprocess.run(['otool', '-l', str(program)], capture_output=True, text=True, encoding='utf-8',
                              errors='replace')
        if str(lib) not in said.stdout:
            subprocess.run(['install_name_tool', '-add_rpath', str(lib), str(program)], capture_output=True)
        subprocess.run(['codesign', '-f', '-s', '-', str(program)], capture_output=True)


def build(tool, root, sources):
    """GAMESS of the folder sources into .tools/gamess; checked by a run of water."""
    from modules.sextant import install_tools

    sources = Path(sources).expanduser()
    if not buildable():
        print('[tools] ERROR: Azimuth builds GAMESS on macOS only; on Windows take the build of its site', flush=True)
        return 2
    if not is_sources(sources):
        print(f'[tools] ERROR: {sources} is not the folder of the sources of GAMESS (comp, lked, rungms, source/, ddi/)',
              flush=True)
        return 2
    prefix, home = gamess_prefix(root), gamess_home(root)
    print(f'[tools] GAMESS {sources_version(sources) or "?"} from {sources} → {home}', flush=True)
    env = install_tools.manager_env(root)
    # gfortran 13 takes the version of macOS from the kernel and passes «-mmacosx-version-min=18.0» for macOS 26 to
    # the assembler (clang), which refuses it: the target given
    env['MACOSX_DEPLOYMENT_TARGET'] = '11.0'
    verb = 'install' if (prefix / 'conda-meta').is_dir() else 'create'
    argv = [tool, verb, '-y', '-p', prefix, '--override-channels', '-c', install_tools.CHANNEL, *BUILD]
    print('[tools] GAMESS 1/5 compilers: ' + ' '.join(map(str, argv)), flush=True)
    code = _run(argv, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    version = gfortran_version(tool, prefix, env)
    print(f'[tools] gfortran {version or "?"}', flush=True)
    if not version:
        print('[tools] ERROR: no gfortran in ' + str(prefix), flush=True)
        return 1
    print('[tools] GAMESS 2/5 sources', flush=True)
    try:
        shutil.copytree(sources, home, symlinks=True, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*LEFT_OUT))
        (home / 'object').mkdir(exist_ok=True)
        (home / 'install.info').write_text(install_info(home, version), encoding='utf-8')
    except OSError as exc:
        print(f'[tools] ERROR: the sources were not copied: {exc}', flush=True)
        return 1
    for name in ('ddi/libddi.a', 'ddikick.x', f'gamess.{VERNO}.x'):  # a build again: DDI and the link anew
        (home / name).unlink(missing_ok=True)
    jobs = str(max(1, min(8, (os.cpu_count() or 2) - 1)))
    for n, step in ((3, ['make', '-C', home, 'ddi']), (4, ['make', '-C', home, '-j', jobs])):
        print(f'[tools] GAMESS {n}/5 ' + ' '.join(map(str, step)), flush=True)
        code = _run([tool, 'run', '-p', prefix, *step], env)
        if code != 0:
            print(f'[tools] ERROR: the build of GAMESS ended with code {code}', flush=True)
            return code
    if not (home / f'gamess.{VERNO}.x').is_file() or not (home / 'ddikick.x').is_file():
        print(f'[tools] ERROR: no gamess.{VERNO}.x or ddikick.x in {home}', flush=True)
        return 1
    _fix_programs(home, prefix / 'lib')
    try:
        script = home / 'rungms'
        script.write_text(set_up_rungms((sources / 'rungms').read_text(encoding='utf-8', errors='replace'), home),
                          encoding='utf-8')
        script.chmod(0o755)
    except (OSError, ValueError) as exc:
        print(f'[tools] ERROR: rungms: {exc}', flush=True)
        return 1
    print('[tools] GAMESS 5/5 check: water, RHF/STO-3G', flush=True)
    line = check(home / 'rungms')
    if not line:
        print('[tools] ERROR: GAMESS does not run: ' + check.said, flush=True)
        return 1
    print('[tools] GAMESS: ' + line, flush=True)
    print('[tools] done: GAMESS is in ' + str(home), flush=True)
    return 0


def check(program):
    """«FINAL RHF ENERGY IS …» of RHF/STO-3G of water, or '' (the end of the output in .said)."""
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / 'water.inp').write_text(CHECK, encoding='utf-8')
        try:
            said = subprocess.run(['/bin/csh', '-f', str(program), 'water', VERNO, '1'], cwd=folder,
                                  capture_output=True, text=True, timeout=600, encoding='utf-8',
                                  errors='replace')
            text = said.stdout + said.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
    check.said = ' '.join(text.split())[-600:]
    if 'TERMINATED NORMALLY' not in text:
        return ''
    found = re.search(r'FINAL RHF ENERGY IS\s+(-?\d+\.\d+)', text)
    return f'FINAL RHF ENERGY IS {found.group(1)}' if found else 'TERMINATED NORMALLY'


check.said = ''
