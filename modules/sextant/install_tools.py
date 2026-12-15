"""Install the calculation tools: Open MPI 4.1 (parallel ORCA), xtb, CREST from conda-forge.

§1 PURPOSE
    ORCA runs on several processes through Open MPI (Linux, macOS; MS-MPI on Windows), and its macOS and
    Linux builds are linked against Open MPI 4.1 (libmpi.40): another major version does not load. xtb
    and CREST come as conda-forge packages too. Everything goes into one prefix inside the program folder,
    .tools/calc (like .venv): no administrator rights, no change of the shell profile, removed with the
    folder.
§2 ALGORITHM
    manager(): a conda, mamba or micromamba already on the computer (PATH, CONDA_EXE, the usual folders
    ~/miniconda3, ~/miniforge3, ~/mambaforge, ~/anaconda3, /opt/anaconda3, /opt/miniforge3, the Homebrew casks,
    the prefixes of ~/.conda/environments.txt, .tools/bin/micromamba), else micromamba is downloaded from
    micro.mamba.pm (the address of the mamba documentation; when Python has no root certificates — the
    python.org build on macOS — with /usr/bin/curl, which uses the keychain) and the file bin/micromamba of the
    archive is unpacked to .tools/bin. command():
    `<manager> create|install -y -p .tools/calc --override-channels -c https://conda.anaconda.org/conda-forge
    openmpi=4.1 xtb crest`
    (create when the prefix does not exist yet; micromamba and conda take the same words; «crest=2.12» on
    macOS — CREST 3.0.2 there keeps the energy window of CREGEN at 0, crest-lab/crest#431; an installed 3.0.2 is
    replaced by the same command). main() prints every step (the window shows the end of the log) and checks `mpirun
    --version` for 4.1.
§3 APPLICATIONS
    Sextant: «Установить Open MPI…» in the «Запуск расчёта» card and «Расчёт → Установить программы
    для расчёта…»; runner.find_mpirun / find_program look into .tools/calc/bin first.
§4 SPECIFICATION
    QE_PACKAGES = {'qe': 'qe'} — Quantum ESPRESSO into .tools/qe (qe_prefix; its own Open MPI 5), not on Windows;
    qe_program(root, name='pw.x'); install_qe(tool, root) — checked by «Program PWSCF v.» of pw.x on an empty input.
    NWCHEM_PACKAGES = {'nwchem': 'nwchem'} — NWChem into .tools/nwchem (nwchem_prefix; its own MPI), not on Windows;
    nwchem_program(root); install_nwchem(tool, root) — checked by «Total SCF energy» of a helium atom (NWCHEM_CHECK);
    nwchem_environment(program) -> {OPAL_PREFIX, NWCHEM_BASIS_LIBRARY} of its conda prefix.
    PSI4_PACKAGES = {'psi4': 'psi4'} — Psi4 into .tools/psi4 (psi4_prefix; its own Python; on Windows too since 0.361.0 — Scripts\\psi4.exe), with
    PSI4_EXTRAS (the D3 and D4 corrections it calls through QCEngine);
    psi4_program(root); install_psi4(tool, root) — checked by «Total Energy =» of a helium atom (PSI4_CHECK).
    tool_roots() -> [Path] — this folder, then the «Azimuth…» folders next to it and the folder of the
    installed application that have a .tools (the programs of another version found, not installed again).
    PACKAGES = {'openmpi': 'openmpi=4.1', 'xtb': 'xtb', 'crest': 'crest', 'mopac': 'mopac'}; MACOS_PACKAGES — the same
    with 'crest=2.12'; prefix(root) -> Path; manager(root, home=None, path_env=None) -> Path | None;
    command(manager, root, packages, windows=None, darwin=None) -> list[str];
    unpack_micromamba(archive bytes, target) -> Path; check_micromamba(archive, platform) -> archive | ValueError;
    main(argv) -> exit code (python -m modules.sextant.install_tools
    [--root DIR] [--remove] [openmpi] [xtb] [crest] [mopac]; MOPAC only when named).
    installed_here(package, root=None) -> Path | None — the folder of .tools where Azimuth installed it;
    remove(packages, root, tool=None) -> exit code — its own prefix deleted whole (only inside .tools), a package of
    .tools/calc by `<manager> remove -y -p .tools/calc <names>` (0.357.0).
§5 PROCEDURES - below.
§6 NOTES
    micromamba is pinned: MICROMAMBA_VERSION from https://micro.mamba.pm/api/micromamba/<platform>/<version>,
    and the archive must match MICROMAMBA_SHA256 of its platform (refused otherwise). The hashes were taken
    2026-11-24 on the owner's Mac (osx-arm64, osx-64, linux-64, linux-aarch64, win-64; «latest» was 2.10.0 then).
    A new version: download the five archives, put the version and their SHA-256 here.
    ASSUMPTION: the conda-forge packages openmpi 4.1.x, xtb and crest for osx-arm64 and linux-64 as of 2026-10.
    Windows: conda-forge has win-64 builds of xtb (6.7.1), MOPAC (23.2.5) and Microsoft MPI (msmpi 10.1.1 —
    mpiexec.exe and smpd.exe, the MPI of ORCA on Windows) — checked 2026-11-03 on anaconda.org; micromamba for win-64
    (Library/bin/micromamba.exe of the archive). «openmpi» means msmpi there; CREST has no Windows build — refused.
    The programs of a Windows prefix are in Library\\bin (bin_dirs). A program frozen into an .exe (PyInstaller):
    the prefix lives in %LOCALAPPDATA%\\Azimuth (Program Files cannot be written), the script is run by the .exe
    itself (`Azimuth.exe --install-tools …`, gui_launcher).
    On macOS crest, xtb and mopac are made files of their own when they are hard links (own_copy: dyld looks for
    their libraries next to the copy in the package cache otherwise), and `crest --version` must print «Version».
§7 TESTS
    tests/sextant/test_install_tools.py (a fake conda records its arguments and creates mpirun).
§8' ROBUSTNESS
    Every failure prints its reason and returns a non-zero code; nothing outside .tools is changed — the removal
    included: what Azimuth did not install there (Homebrew, the user's conda, ORCA) is never touched.
"""

import argparse
import io
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile

# the full address, not the name «conda-forge»: a conda of the computer turns a name into the address of its own
# .condarc (channel_alias, custom_channels — a mirror), and an unreachable mirror stopped the installation
CHANNEL = 'https://conda.anaconda.org/conda-forge'
PACKAGES = {'openmpi': 'openmpi=4.1', 'xtb': 'xtb', 'crest': 'crest', 'mopac': 'mopac'}  # MOPAC (conda-forge, 23.x)
WINDOWS_PACKAGES = {'openmpi': 'msmpi', 'xtb': 'xtb', 'mopac': 'mopac'}  # no CREST for Windows
# CREST 3.0.2 of conda-forge on macOS keeps the energy window of CREGEN at 0 («sorting energy window (EWIN) :
# 0.0000» whatever --ewin says, also «--ewin 20.0»): every search ends with one conformer (crest-lab/crest#431; the
# user's Mac, 4 different structures within 12.6 kcal/mol — 3.0.2 kept 1, 2.12 of conda-forge kept 4)
MACOS_PACKAGES = {**PACKAGES, 'crest': 'crest=2.12'}
# Quantum ESPRESSO (pw.x and the other programs of the qe package of conda-forge, 7.6 for osx-arm64 and the
# Linux platforms, none for Windows — checked 2026-11-11 in current_repodata.json) needs Open MPI 5, ORCA 4.1: it goes
# into a prefix of its own, .tools/qe, so that the two MPI never meet
QE_PACKAGES = {'qe': 'qe'}
CP2K_PACKAGES = {'cp2k': 'cp2k'}  # conda-forge builds for Linux only (none for Apple Silicon and Windows)
# NWChem (conda-forge 7.3.1 for osx-arm64, osx-64, linux-64; none for Windows) brings its own MPI: a prefix of its own,
# .tools/nwchem, as Quantum ESPRESSO, so that it never meets the Open MPI 4.1 of ORCA
NWCHEM_PACKAGES = {'nwchem': 'nwchem'}
# a helium atom in STO-3G: NWChem starts, finds its basis library and ends in a second
# Psi4 (conda-forge 1.11: osx-arm64, osx-64, linux-64) — its own prefix with its own Python, so that its libraries never
# meet those of the shared .tools/calc
PSI4_PACKAGES = {'psi4': 'psi4'}
# PySCF (0.359.0; conda-forge 2.15.1 for osx-arm64, linux-64, win-64 — checked 2026-12-07 in current_repodata.json): its
# own prefix with its own Python; geomeTRIC for the optimizations, pyscf-dispersion for D3 and D4 (no win-64 build)
PYSCF_PACKAGES = {'pyscf': 'pyscf'}
# DFTB+ (0.360.0) into its own prefix: the build without MPI (conda-forge osx-arm64, osx-64, linux-64; no win-64) and its
# parameter sets from GitHub (dftbparams, CC-BY-SA 4.0), pinned by tag and SHA-256 (taken 2026-12-07), into
# share/slakos/<set> — where the script of Sextant looks (modules/sextant/dftb_inputs.py)
DFTB_PACKAGES = {'dftbplus': 'dftbplus=*=nompi_*'}
# SCINE Sparrow (0.362.0) into its own prefix with its Python: scine-sparrow (osx-arm64, osx-64, linux-64,
# linux-aarch64; no win-64) and its Python interface (noarch); NOT «sparrow» of conda-forge — a library of Apache Arrow
SPARROW_PACKAGES = {'sparrow': 'scine-sparrow'}
# VeloxChem (0.363.0) into its own prefix: its own channel (osx-arm64, osx-64, linux-64, win-64; 1.0rc4) over
# conda-forge, with dftd4-python for its D4 (veloxchem.dispersionmodel)
VELOXCHEM_PACKAGES = {'veloxchem': 'veloxchem'}
# GPAW (0.366.0) into its own prefix: conda-forge (osx-arm64, osx-64, linux-64; no Windows), the build without MPI,
# with gpaw-data — the PAW datasets and dzp basis sets (H–Bi, Rn)
GPAW_PACKAGES = {'gpaw': 'gpaw=*=*nompi*'}
# SIESTA (0.367.0) into its own prefix: conda-forge (osx-arm64, osx-64, linux-64; no Windows), the build without MPI,
# with Python and NumPy for the script of Sextant; the pseudopotentials of PseudoDojo (psml) from GitHub, each checked
# by its SHA-256 (modules/sextant/data/siesta_pseudos.json)
SIESTA_PACKAGES = {'siesta': 'siesta=*=nompi*'}
# g-xTB (0.370.0): no conda package — the binaries of grimme-lab/g-xtb (a modified xtb 6.7.1, «xtb --gxtb», the
# parameters inside), the archive of the system unpacked into .tools/gxtb, each checked by its SHA-256 (release v2.0.1)
GXTB_PACKAGES = {'gxtb': 'g-xTB'}
# AIMNet2 (0.371.0) into its own prefix: PyTorch for the processor of conda-forge (that of PyPI on Linux brings the
# CUDA libraries, gigabytes) with Python and the packages aimnet needs; then aimnet, nvalchemi-toolkit-ops and
# warp-lang by pip without their dependencies (pinned), and the weights of three models of its registry (their
# SHA-256 in model_registry.yaml of aimnet) into share/aimnet — the script points AIMNET_CACHE_DIR there
AIMNET2_PACKAGES = {'aimnet2': 'pytorch>=2.10=cpu*'}
AIMNET2_EXTRAS = ('python=3.12', 'numpy', 'ase', 'h5py', 'jinja2', 'pyyaml', 'requests', 'click', 'pip')
AIMNET2_PIP = ('aimnet==0.2.6', 'nvalchemi-toolkit-ops==0.6.0', 'warp-lang==1.20.0')
AIMNET2_MODELS = ('aimnet2-wb97m-d3_0', 'aimnet2-b973c-d3_0', 'aimnet2-nse_0')
AIMNET2_CHECK = ('import os, sys\n'
                 'from pathlib import Path\n'
                 'os.environ["AIMNET_CACHE_DIR"] = str(Path(sys.executable).resolve().parent.parent / "share" / "aimnet")\n'
                 'from ase import Atoms\n'
                 'from aimnet.calculators import AIMNet2ASE\n'
                 'h2 = Atoms("H2", positions=[(0, 0, 0), (0, 0, 0.74)])\n'
                 'h2.calc = AIMNet2ASE("aimnet2")\n'
                 'print("Azimuth check", h2.get_potential_energy())\n')
# MACE (0.377.0) into its own prefix: PyTorch for the processor, ASE and Phonopy of conda-forge; mace-torch by pip (its
# pinned e3nn and the small packages it needs come with it; PyTorch is there already); the foundation model MACE-MP-0
# «small» (Batatia et al., 2023; MIT) of the release mace_mp_0 of ACEsuit/mace-mp into share/mace, checked by SHA-256
MACE_PACKAGES = {'mace': 'pytorch>=2.5=cpu*'}
MACE_EXTRAS = ('python=3.12', 'numpy', 'scipy', 'ase', 'phonopy', 'h5py', 'pyyaml', 'tqdm', 'matplotlib-base', 'pandas',
               'pip')
MACE_PIP = ('mace-torch==0.3.17',)
MACE_MODELS = {
    'small': ('2023-12-10-mace-128-L0_energy_epoch-249.model',
              'https://github.com/ACEsuit/mace-mp/releases/download/mace_mp_0/'
              '2023-12-10-mace-128-L0_energy_epoch-249.model', '2ddb079cee0e131eaaf6912ba581b394551ead283e95c99cfe78c605d10b5736'),
}
MACE_CHECK = ('import sys, warnings\n'
              'from pathlib import Path\n'
              'warnings.filterwarnings("ignore")\n'
              'from ase.build import bulk\n'
              'from mace.calculators import mace_mp\n'
              'model = Path(sys.executable).resolve().parent.parent / "share" / "mace" / "{file}"\n'
              'if not model.is_file():\n'
              '    model = Path(sys.executable).resolve().parent / "share" / "mace" / "{file}"\n'
              'si = bulk("Si", "diamond", a=5.431)\n'
              'si.calc = mace_mp(model=str(model), device="cpu", default_dtype="float64")\n'
              'print("Azimuth check", si.get_potential_energy() / len(si))\n')
# critic2 (0.373.0; A. Otero-de-la-Roza, GPL-3): the topology of the density of a crystal. Its builds of GitHub (release
# 1.7, SHA-256 of its SHA256SUMS) for Linux x86_64 and Windows; on macOS and Linux on ARM it is built from the sources
# of the tag with the compilers, cmake and make of conda-forge in .tools/critic2 (the libraries left out)
CRITIC2_PACKAGES = {'critic2': 'critic2'}
CRITIC2_TAG = '1.7'
CRITIC2_URL = 'https://github.com/aoterodelaroza/critic2/releases/download/1.7/{}'
CRITIC2_SOURCE = 'https://github.com/aoterodelaroza/critic2/archive/refs/tags/1.7.tar.gz'
CRITIC2_SOURCE_SHA256 = 'e756af537fc2c704ff95824a4b544e8399f7e615d4ea4e7e620343443bfc0c59'  # the archive of the tag (2026-12-09)
CRITIC2_FILES = {
    ('linux', 'x86_64'): ('critic2-linux-x86_64.tar.gz',
                          '2ef1ea6674973c81aa913912fb78caff640964b6e156ceea37df6b3d36b3fcdf'),
    ('win32', 'x86_64'): ('critic2-windows.zip', '7cd0d13230e1322eb88c27b29517b682cb97e0964ba41ef016cd552aaf162d83'),
}
CRITIC2_BUILD = ('fortran-compiler', 'c-compiler', 'cmake', 'make')
CRITIC2_CMAKE = ('-DCMAKE_BUILD_TYPE=Release', '-DUSE_EXTERNAL_LAPACK=OFF', '-DUSE_LIBXC=OFF', '-DUSE_LIBCINT=OFF',
                 '-DUSE_READLINE=OFF', '-DUSE_NLOPT=OFF', '-DUSE_TBLITE=OFF', '-DUSE_XTB=OFF', '-DENABLE_GUI=OFF',
                 '-DBUILD_TESTING=OFF')
CRITIC2_CHECK = 'crystal\n cell 5.43 5.43 5.43 90 90 90\n neq 0 0 0 Si\n spg F m -3 m\nendcrystal\nend\n'
GXTB_URL = 'https://github.com/grimme-lab/g-xtb/releases/download/v2.0.1/{}'
GXTB_FILES = {
    ('darwin', 'arm64'): ('xtb-6.7.1-gxtb-140526-macos-arm64.tar.gz',
                          '035a37f241a24067eb854177ea0dd3e1d1b48aca2155cf934aae315351e098af'),
    ('darwin', 'x86_64'): ('xtb-6.7.1-gxtb-140526-macos-x86_64.tar.gz',
                           '3f5f7ee80a66bce911cd51dcca894fa087e7039b51e8c2e036ba74208a8e3b62'),
    ('linux', 'x86_64'): ('xtb-6.7.1-gxtb-140526-linux-x86_64.tar.xz',
                          'cdfb81164f8d3300fc451dbbf2414528b533e71f7a30ec824b564cd30d6d9e5c'),
    ('win32', 'x86_64'): ('xtb-6.7.1-gxtb-140526-windows-x86_64.zip',
                          'fa6d6491b38d895196e2312c6ce34b74e60cd974f9c01da6c3ee567b3ca41830'),
}
SIESTA_EXTRAS = ('python', 'numpy')
SIESTA_RAW = 'https://raw.githubusercontent.com/{repository}/{commit}/{path}'
GPAW_EXTRAS = ('gpaw-data', 'phonopy')  # Phonopy (0.372.0): the phonons of a crystal
GPAW_CHECK = ('from ase import Atoms\n'
              'from gpaw import GPAW\n'
              'h2 = Atoms("H2", positions=[(0, 0, 0), (0, 0, 0.74)])\n'
              'h2.center(vacuum=3.0)\n'
              'h2.calc = GPAW(mode="lcao", basis="dzp", xc="PBE", txt=None)\n'
              'print("Azimuth check", h2.get_potential_energy())\n')
VELOXCHEM_CHANNEL = 'https://conda.anaconda.org/veloxchem'
VELOXCHEM_EXTRAS = ('dftd4-python',)
VELOXCHEM_CHECK = ('import veloxchem as vlx\n'
                   'mol = vlx.Molecule.read_xyz_string("2\\nH2\\nH 0 0 0\\nH 0 0 0.74")\n'
                   'basis = vlx.MolecularBasis.read(mol, "sto-3g", ostream=None)\n'
                   'scf = vlx.ScfRestrictedDriver()\n'
                   'scf.ostream.mute()\n'
                   'print("Azimuth check", scf.compute(mol, basis)["scf_energy"])\n')
SPARROW_EXTRAS = ('scine-sparrow-python',)
SPARROW_CHECK = ('import scine_utilities as su, scine_sparrow\n'
                 'calc = su.core.get_calculator("PM6", "Sparrow")\n'
                 'calc.log = su.core.Log.silent()\n'
                 'open("h2.xyz", "w").write("2\\nH2\\nH 0 0 0\\nH 0 0 0.74\\n")\n'
                 'calc.structure = su.io.read("h2.xyz")[0]\n'
                 'calc.set_required_properties([su.Property.Energy])\n'
                 'print("Azimuth check", calc.calculate().energy)\n')
DFTB_SETS = {
    '3ob': ('https://github.com/dftbparams/3ob/archive/refs/tags/v3.1.0.tar.gz', '3ob-3.1.0',
            '9dacb26ffa4f9d6e54b2ac627ed171001b47638474b6c7194b34666f2b0101a0'),
    'mio': ('https://github.com/dftbparams/mio/archive/refs/tags/v1.1.0.tar.gz', 'mio-1.1.0',
            'f798d9f69f3e38a8de2dd478fedb078222ad56ee1c0f4aa2aa17b7098ba084ce'),
}
PYSCF_EXTRAS = ('geometric', 'pyscf-dispersion')
PYSCF_CHECK = ('from pyscf import gto, scf\n'
               'print("Azimuth check: E(He) =", scf.RHF(gto.M(atom="He 0 0 0", basis="sto-3g", verbose=0)).kernel())\n')
# the dispersion corrections of Psi4 are programs of their own (QCEngine): without them «b3lyp-d3bj» stopped with
# «Program s-dftd3 is registered with QCEngine, but cannot be found» (Psi4 1.11, 2026-11-22)
PSI4_EXTRAS = ('dftd3-python', 'dftd4-python>=3.5', 'gcp-correction')
PSI4_CHECK = 'molecule {\n  He 0 0 0\n}\nset basis sto-3g\nenergy(\'scf\')\n'
NWCHEM_CHECK = 'start check\ngeometry\n  He 0 0 0\nend\nbasis\n  * library sto-3g\nend\ntask scf\n'
CP2K_NAMES = ('cp2k.psmp', 'cp2k.ssmp', 'cp2k.popt', 'cp2k.sopt', 'cp2k', 'cp2k.ssmp.exe')  # the last — Windows (MSYS2)
CP2K_DIRS = ('/opt/homebrew/bin', '/usr/local/bin', str(Path.home() / '.homebrew' / 'bin'))  # Homebrew: «brew install cp2k»
MICROMAMBA_VERSION = '2.10.0'
MICROMAMBA_URL = 'https://micro.mamba.pm/api/micromamba/{}/' + MICROMAMBA_VERSION
MICROMAMBA_SHA256 = {  # the archives of MICROMAMBA_VERSION (2026-11-24)
    'osx-arm64': 'acef4eaab19ec2174ad5a449e5aad981ca326270db819502ff096a92fc31caa6',
    'osx-64': '17b20c4271d65c030a5c86788f5ca86eb575187209f626edabdb8c6a875c6838',
    'linux-64': '9a97976244929bbae28fb1fae504e74a3e7e6d1932870e3a03321f01b7fbd07b',
    'linux-aarch64': '890bc4906e6ab17f1b393f0da21547f75e000078e573a156316ec925b92a4a4c',
    'win-64': '6283f25f8142606d86e81a43c7103b5d4f1d5c2027e3f9d7326eff23b33930d8',
}
CONDA_HOMES = ('miniconda3', 'miniforge3', 'mambaforge', 'anaconda3', 'opt/miniconda3', 'opt/anaconda3', 'micromamba')
# system-wide places of the Anaconda / Miniconda / Miniforge installers and of Homebrew casks on macOS
SYSTEM_CONDA = ('/opt/anaconda3', '/opt/miniconda3', '/opt/miniforge3', '/opt/mambaforge', '/usr/local/anaconda3',
                '/usr/local/miniconda3', '/opt/homebrew/Caskroom/miniforge/base', '/opt/homebrew/Caskroom/miniconda/base',
                '/usr/local/Caskroom/miniforge/base', '/usr/local/Caskroom/miniconda/base', '/opt/homebrew/anaconda3')


def default_root():
    """The folder whose .tools holds the programs installed: the folder of the program; a frozen program
    (the .exe of the installer, in Program Files) — %LOCALAPPDATA%\\Azimuth, which the user can write; the
    Azimuth.app of the disk image (in /Applications, signed: nothing may be added inside it) —
    ~/Library/Application Support/Azimuth; the AppImage of Linux (read only) — ~/.local/share/Azimuth."""
    if getattr(sys, 'frozen', False):
        if sys.platform == 'darwin':
            return Path.home() / 'Library' / 'Application Support' / 'Azimuth'
        if sys.platform.startswith('linux'):  # 0.249.61: the AppImage — its own files cannot be written
            return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / 'Azimuth'
        base = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
        return Path(base) / 'Azimuth'
    return Path(__file__).resolve().parents[2]


def tool_roots():
    """The folders whose .tools may hold the programs — the one of this program first, then the folders «Azimuth…» next
    to it (another version unpacked beside) and the folder of the installed application (~/Library/Application
    Support/Azimuth, %LOCALAPPDATA%\\Azimuth) when they have a .tools."""
    first = default_root()
    roots = [first]
    candidates = []
    try:
        candidates += [p for p in first.parent.iterdir() if p.is_dir() and p.name.lower().startswith('azimuth')]
    except OSError:
        pass
    if sys.platform == 'darwin':
        candidates.append(Path.home() / 'Library' / 'Application Support' / 'Azimuth')
    elif os.name == 'nt':
        candidates.append(Path(os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')) / 'Azimuth')
    for folder in sorted(candidates, key=lambda p: str(p)):
        try:
            if folder.resolve() != first.resolve() and (folder / '.tools').is_dir() and folder not in roots:
                roots.append(folder)
        except OSError:
            continue
    return roots


def bin_dirs(root, windows=None):
    """Where the programs of the prefix are — bin (macOS, Linux); Library\\bin, Scripts and the prefix
    itself on Windows (conda-forge puts the .exe of its packages into Library\\bin)."""
    windows = os.name == 'nt' if windows is None else windows
    target = prefix(root)
    return [target / 'Library' / 'bin', target / 'Scripts', target, target / 'bin'] if windows else [target / 'bin']


def prefix(root):
    return Path(root) / '.tools' / 'calc'


def qe_prefix(root):
    """The prefix of Quantum ESPRESSO (its own Open MPI 5)."""
    return Path(root) / '.tools' / 'qe'


MSYS2_ROOTS = ('C:/msys64', 'C:/tools/msys64')  # where MSYS2 installs itself (and Chocolatey puts it)


def qe_program(root=None, name='pw.x', windows=None):
    """Pw.x (or another program of QE) of the prefix of the program, else in PATH, else None. On Windows — the native
    build (qe_windows: pw.exe): of the prefix, of an MSYS2 of the user (its ucrt64\\bin), of PATH."""
    windows = os.name == 'nt' if windows is None else windows
    if windows:
        from modules.sextant import qe_windows

        name = qe_windows.exe_name(name)
    for base in ([root] if root else tool_roots()):  # of another version next to this one too
        path = qe_prefix(base) / 'bin' / name
        if path.is_file() if windows else _executable(path):
            return path
    if windows:
        for base in (os.environ.get('MSYS2_ROOT', ''), *MSYS2_ROOTS):
            path = Path(base) / 'ucrt64' / 'bin' / name if base else None
            if path is not None and path.is_file():
                return path
    found = shutil.which(name)
    return Path(found) if found else None


def nwchem_prefix(root):
    """The prefix of NWChem (its own MPI)."""
    return Path(root) / '.tools' / 'nwchem'


def nwchem_program(root=None):
    """nwchem of the prefix of the program (of another version next to this one too), else None."""
    for base in ([root] if root else tool_roots()):
        path = nwchem_prefix(base) / 'bin' / 'nwchem'
        if _executable(path):
            return path
    return None


def pyscf_prefix(root):
    """The prefix of PySCF (its own Python, 0.359.0)."""
    return Path(root) / '.tools' / 'pyscf'


def pyscf_program(root=None, windows=None):
    """The Python of the prefix of PySCF (of another version next to this one too), else None."""
    windows = os.name == 'nt' if windows is None else windows
    for base in ([root] if root else tool_roots()):
        path = pyscf_prefix(base) / ('python.exe' if windows else 'bin/python')
        if (path.is_file() if windows else _executable(path)):
            return path
    return None


def dftb_prefix(root):
    """The own prefix of DFTB+ (0.360.0): the program in bin, the parameter sets in share/slakos."""
    return Path(root) / '.tools' / 'dftbplus'


def dftb_program(root=None):
    """dftb+ installed here (its parameter sets beside it), or None."""
    for base in ([Path(root)] if root else tool_roots()):
        path = dftb_prefix(base) / 'bin' / 'dftb+'
        if _executable(path) and dftb_sets(path):
            return path
    return None


def sparrow_prefix(root):
    """The own prefix of SCINE Sparrow (0.362.0), with its Python."""
    return Path(root) / '.tools' / 'sparrow'


def sparrow_program(root=None):
    """The Python of the Sparrow prefix, or None."""
    for base in ([Path(root)] if root else tool_roots()):
        path = sparrow_prefix(base) / 'bin' / 'python'
        if _executable(path) and any((sparrow_prefix(base) / 'lib').glob('python3*/site-packages/scine_sparrow')):
            return path
    return None


def siesta_prefix(root):
    """The own prefix of SIESTA (0.367.0), with its Python and the pseudopotentials (share/azimuth-pseudos)."""
    return Path(root) / '.tools' / 'siesta'


def siesta_program(root=None):
    """The Python of the SIESTA prefix (it runs the script of Sextant, which runs bin/siesta), or None."""
    for base in ([Path(root)] if root else tool_roots()):
        prefix_ = siesta_prefix(base)
        path = prefix_ / 'bin' / 'python'
        if path.is_file() and _executable(prefix_ / 'bin' / 'siesta'):
            return path
    return None


def siesta_pseudos():
    import json

    return json.loads((Path(__file__).parent / 'data' / 'siesta_pseudos.json').read_text(encoding='utf-8'))


def aimnet2_prefix(root):
    """The own prefix of AIMNet2 (0.371.0), with its Python, PyTorch and the weights (share/aimnet)."""
    return Path(root) / '.tools' / 'aimnet2'


def aimnet2_program(root=None, windows=None):
    """The Python of the AIMNet2 prefix, or None."""
    windows = os.name == 'nt' if windows is None else windows
    for base in ([Path(root)] if root else tool_roots()):
        prefix_ = aimnet2_prefix(base)
        path = prefix_ / ('python.exe' if windows else 'bin/python')
        packages = [prefix_ / 'Lib' / 'site-packages' / 'aimnet'] if windows else list(
            (prefix_ / 'lib').glob('python3*/site-packages/aimnet'))
        if path.is_file() and any(p.is_dir() for p in packages):
            return path
    return None


def install_aimnet2(tool, root):
    """AIMNet2 into .tools/aimnet2: the prefix of conda-forge, the three packages by pip, the weights of AIMNET2_MODELS
    (each checked by the SHA-256 of the registry of aimnet); checked by the energy of H2 (AIMNET2_CHECK)."""
    import json
    import tempfile

    argv_ = command(tool, root, ['aimnet2'])
    print('[tools] AIMNet2: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    prefix_ = aimnet2_prefix(root)
    python = prefix_ / ('python.exe' if os.name == 'nt' else 'bin/python')
    clean = dict(env, PYTHONNOUSERSITE='1', PIP_DISABLE_PIP_VERSION_CHECK='1')
    pip = [str(python), '-m', 'pip', 'install', '--no-deps', '--no-cache-dir', *AIMNET2_PIP]
    print('[tools] AIMNet2: ' + ' '.join(pip), flush=True)
    done = subprocess.run(pip, env=clean, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
    if done.returncode != 0 or aimnet2_program(root) is None:
        print(f'[tools] ERROR: pip ended with code {done.returncode}', flush=True)
        return done.returncode or 1
    ask = ('import json, yaml, aimnet.calculators.model_registry as r\n'
           'm = r.load_model_registry()["models"]\n'
           f'print(json.dumps([[m[k]["file"], m[k]["url"], m[k]["sha256"]] for k in {list(AIMNET2_MODELS)!r}]))\n')
    said = subprocess.run([str(python), '-c', ask], capture_output=True, text=True, env=clean, timeout=300,
                          encoding='utf-8', errors='replace')
    try:
        weights = json.loads(said.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        print('[tools] ERROR: the registry of aimnet: ' + ' '.join((said.stdout + said.stderr).split())[-300:],
              flush=True)
        return 1
    target = prefix_ / 'share' / 'aimnet'
    target.mkdir(parents=True, exist_ok=True)
    import hashlib

    for name, url, sha256 in weights:
        kept = target / name
        if kept.is_file() and hashlib.sha256(kept.read_bytes()).hexdigest() == sha256:
            continue
        print(f'[tools] AIMNet2: the weights {name}', flush=True)
        try:
            kept.write_bytes(download(url, sha256))
        except (OSError, ValueError) as exc:
            print(f'[tools] ERROR: the weights {name}: {exc}', flush=True)
            return 1
    with tempfile.TemporaryDirectory() as folder:
        try:
            said = subprocess.run([str(python), '-c', AIMNET2_CHECK], cwd=folder, capture_output=True, text=True,
                                  timeout=900, env=dict(clean, OMP_NUM_THREADS='1'), encoding='utf-8', errors='replace')
            text = said.stdout + said.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'Azimuth check' in s), '')
    if not line:
        print('[tools] ERROR: AIMNet2 does not start: ' + ' '.join(text.split())[-300:], flush=True)
        return 1
    print('[tools] AIMNet2: ' + line, flush=True)
    print('[tools] done: AIMNet2 is in ' + str(prefix_), flush=True)
    return 0


def mace_prefix(root):
    """The own prefix of MACE (0.377.0), with its Python, PyTorch, Phonopy and the model (share/mace)."""
    return Path(root) / '.tools' / 'mace'


def mace_program(root=None, windows=None):
    """The Python of the MACE prefix, or None."""
    windows = os.name == 'nt' if windows is None else windows
    for base in ([Path(root)] if root else tool_roots()):
        prefix_ = mace_prefix(base)
        path = prefix_ / ('python.exe' if windows else 'bin/python')
        packages = [prefix_ / 'Lib' / 'site-packages' / 'mace'] if windows else list(
            (prefix_ / 'lib').glob('python3*/site-packages/mace'))
        if path.is_file() and any(p.is_dir() for p in packages):
            return path
    return None


def mace_model(root=None, name='small'):
    """The file of a model of MACE_MODELS in the prefix (share/mace), or None."""
    program = mace_program(root)
    if program is None or name not in MACE_MODELS:
        return None
    file = MACE_MODELS[name][0]
    for base in (Path(program).parent.parent, Path(program).parent):  # bin/python; python.exe of Windows
        if (base / 'share' / 'mace' / file).is_file():
            return base / 'share' / 'mace' / file
    return None


def install_mace(tool, root):
    """MACE into .tools/mace: the prefix of conda-forge, mace-torch by pip, the model MACE-MP-0 «small» (checked by its
    SHA-256); checked by the energy of silicon (MACE_CHECK)."""
    import hashlib
    import tempfile

    argv_ = command(tool, root, ['mace'])
    print('[tools] MACE: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    prefix_ = mace_prefix(root)
    python = prefix_ / ('python.exe' if os.name == 'nt' else 'bin/python')
    clean = dict(env, PYTHONNOUSERSITE='1', PIP_DISABLE_PIP_VERSION_CHECK='1')
    pip = [str(python), '-m', 'pip', 'install', '--no-cache-dir', *MACE_PIP]
    print('[tools] MACE: ' + ' '.join(pip), flush=True)
    done = subprocess.run(pip, env=clean, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
    if done.returncode != 0 or mace_program(root) is None:
        print(f'[tools] ERROR: pip ended with code {done.returncode}', flush=True)
        return done.returncode or 1
    target = prefix_ / 'share' / 'mace'
    target.mkdir(parents=True, exist_ok=True)
    for name, (file, url, sha256) in MACE_MODELS.items():
        kept = target / file
        if kept.is_file() and hashlib.sha256(kept.read_bytes()).hexdigest() == sha256:
            continue
        print(f'[tools] MACE: the model {name} ({file})', flush=True)
        try:
            kept.write_bytes(download(url, sha256))
        except (OSError, ValueError) as exc:
            print(f'[tools] ERROR: the model {name}: {exc}', flush=True)
            return 1
    with tempfile.TemporaryDirectory() as folder:
        try:
            said = subprocess.run([str(python), '-c', MACE_CHECK.format(file=MACE_MODELS['small'][0])], cwd=folder,
                                  capture_output=True, text=True, timeout=900, env=dict(clean, OMP_NUM_THREADS='1'),
                                  encoding='utf-8', errors='replace')
            text = said.stdout + said.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'Azimuth check' in s), '')
    if not line:
        print('[tools] ERROR: MACE does not start: ' + ' '.join(text.split())[-300:], flush=True)
        return 1
    print('[tools] MACE: ' + line, flush=True)
    print('[tools] done: MACE is in ' + str(prefix_), flush=True)
    return 0


def gxtb_prefix(root):
    """The folder of g-xTB (0.370.0): the unpacked archive of grimme-lab/g-xtb."""
    return Path(root) / '.tools' / 'gxtb'


def gxtb_file(system=None, machine=None):
    """(archive, sha256) of g-xTB for this system, or None (no build: Linux on ARM, for one)."""
    import platform

    system = system or ('win32' if sys.platform.startswith('win') else sys.platform)
    machine = (machine or platform.machine()).lower()
    machine = {'amd64': 'x86_64', 'aarch64': 'arm64'}.get(machine, machine)
    return GXTB_FILES.get(('linux' if system.startswith('linux') else system, machine))


def gxtb_program(root=None):
    """The xtb of g-xTB (it takes --gxtb), or None."""
    name = 'xtb.exe' if os.name == 'nt' else 'xtb'
    for base in ([Path(root)] if root else tool_roots()):
        folder = gxtb_prefix(base)
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob(name)):
            if path.is_file() and _executable(path):
                return path
    return None


def unpack_gxtb(archive, name, target):
    """The files of the archive of g-xTB into target — plain files and folders only, no path out of it; the programs
    of bin/ executable. Returns the number of files."""
    import io
    import zipfile

    target = Path(target).resolve()
    target.mkdir(parents=True, exist_ok=True)
    count = 0

    def place(member_name):
        parts = [p for p in member_name.replace('\\', '/').split('/') if p not in ('', '.')]
        if not parts or any(p == '..' for p in parts):
            return None
        path = target.joinpath(*parts).resolve()
        return path if target in path.parents else None

    if name.endswith('.zip'):
        with zipfile.ZipFile(io.BytesIO(archive)) as box:
            for info in box.infolist():
                path = place(info.filename)
                if path is None or info.is_dir():
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(box.read(info))
                count += 1
        return count
    mode = 'r:xz' if name.endswith('.xz') else 'r:gz'
    with tarfile.open(fileobj=io.BytesIO(archive), mode=mode) as tar:
        for member in tar.getmembers():
            path = place(member.name)
            if path is None or not member.isfile():
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(tar.extractfile(member).read())
            if member.mode & 0o111:
                path.chmod(0o755)
            count += 1
    return count


def install_gxtb(tool, root):
    """g-xTB into .tools/gxtb: the archive of the system from GitHub (its SHA-256 checked), unpacked; checked by the
    version its xtb prints."""
    found = gxtb_file()
    if found is None:
        print('[tools] ERROR: g-xTB has no build for this system (macOS, Linux x86_64 and Windows only)', flush=True)
        return 1
    name, sha256 = found
    print('[tools] g-xTB: ' + GXTB_URL.format(name), flush=True)
    try:
        archive = download(GXTB_URL.format(name), sha256)
    except (OSError, ValueError) as exc:
        print(f'[tools] ERROR: the archive of g-xTB: {exc}', flush=True)
        return 1
    count = unpack_gxtb(archive, name, gxtb_prefix(root))
    program = gxtb_program(root)
    if program is None:
        print(f'[tools] ERROR: no xtb in the archive of g-xTB ({count} files)', flush=True)
        return 1
    try:
        said = subprocess.run([str(program), '--version'], capture_output=True, text=True, timeout=120,
                              stdin=subprocess.DEVNULL, encoding='utf-8', errors='replace')
        text = said.stdout + said.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'version' in s.lower()), '')
    if not line:
        print('[tools] ERROR: g-xTB does not start: ' + ' '.join(text.split())[-300:], flush=True)
        return 1
    print('[tools] g-xTB: ' + ' '.join(line.split()), flush=True)
    print('[tools] done: g-xTB is in ' + str(gxtb_prefix(root)), flush=True)
    return 0


def critic2_prefix(root):
    """The folder of critic2 (0.373.0): an unpacked build of GitHub, or a prefix of conda-forge it was built in."""
    return Path(root) / '.tools' / 'critic2'


def critic2_file(system=None, machine=None):
    """(archive, sha256) of the build of critic2 for this system, or None: built from the sources (macOS, ARM)."""
    system = system or ('win32' if sys.platform.startswith('win') else sys.platform)
    machine = (machine or platform.machine()).lower()
    machine = {'amd64': 'x86_64', 'aarch64': 'arm64'}.get(machine, machine)
    return CRITIC2_FILES.get(('linux' if system.startswith('linux') else system, machine))


def critic2_installable():
    """A build of GitHub (Linux x86_64, Windows) or the compilers of conda-forge (macOS, Linux on ARM)."""
    return critic2_file() is not None or not sys.platform.startswith('win')


def critic2_program(root=None):
    """The program critic2, or None."""
    name = 'critic2.exe' if os.name == 'nt' else 'critic2'
    for base in ([Path(root)] if root else tool_roots()):
        folder = critic2_prefix(base)
        if not folder.is_dir():
            continue
        for path in [folder / 'bin' / name] + sorted(folder.rglob(name)):
            if path.is_file() and _executable(path):
                return path
    return None


def critic2_home(program):
    """The folder critic2 takes as CRITIC_HOME (its data — the atomic densities, «dat/»), or None."""
    for up in list(Path(program).resolve().parents)[:4]:
        for place in (up, up / 'share' / 'critic2'):
            if (place / 'dat').is_dir() or (place / 'atomdens').is_dir():  # a build of GitHub; one built here
                return place
    return None


def critic2_check(program):
    """The line «critic2 …» of a run of critic2 on a cell of silicon, or '' (with the end of its output in .said)."""
    import tempfile

    env = dict(os.environ, OMP_NUM_THREADS='1')
    home = critic2_home(program)
    if home is not None:
        env['CRITIC_HOME'] = str(home)
    with tempfile.TemporaryDirectory() as folder:
        try:
            said = subprocess.run([str(program)], input=CRITIC2_CHECK, cwd=folder, capture_output=True, text=True,
                                  timeout=300, env=env, encoding='utf-8', errors='replace')
            text = said.stdout + said.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
    critic2_check.said = ' '.join(text.split())[-300:]
    if 'ended successfully' not in text.lower():
        return ''
    return next((' '.join(s.split()) for s in text.splitlines() if 'critic2' in s.lower() and 'version' in s.lower()),
                'critic2 ' + CRITIC2_TAG)


def build_critic2(tool, root):
    """critic2 from the sources of its tag: the compilers of conda-forge into .tools/critic2, cmake and make there
    (by «run», so that the compilers of the prefix are set), installed into the same prefix."""
    import hashlib
    import tempfile

    target = critic2_prefix(root)
    verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
    argv_ = [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL, *CRITIC2_BUILD]
    print('[tools] critic2 1/3 compilers: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    print('[tools] critic2 2/3 sources: ' + CRITIC2_SOURCE, flush=True)
    try:
        data = download(CRITIC2_SOURCE, CRITIC2_SOURCE_SHA256) if CRITIC2_SOURCE_SHA256 else _fetch(CRITIC2_SOURCE)
    except (OSError, ValueError) as exc:
        print(f'[tools] ERROR: the sources of critic2: {exc}', flush=True)
        return 1
    print('[tools] critic2 sources sha256 ' + hashlib.sha256(data).hexdigest(), flush=True)
    with tempfile.TemporaryDirectory() as folder:
        count = unpack_gxtb(data, 'critic2.tar.gz', Path(folder) / 'src')
        tops = [d for d in (Path(folder) / 'src').iterdir() if (d / 'CMakeLists.txt').is_file()]
        if not tops:
            print(f'[tools] ERROR: no CMakeLists.txt in the sources of critic2 ({count} files)', flush=True)
            return 1
        links = unpack_links(data, Path(folder) / 'src')  # COPYING → LICENSE (CPack wants it)
        print(f'[tools] critic2: {count} files, {links} links as copies', flush=True)
        build = Path(folder) / 'build'
        jobs = str(max(1, min(8, (os.cpu_count() or 2) - 1)))
        steps = [['cmake', '-S', str(tops[0]), '-B', str(build), f'-DCMAKE_INSTALL_PREFIX={target}', *CRITIC2_CMAKE],
                 ['cmake', '--build', str(build), '-j', jobs], ['cmake', '--install', str(build)]]
        for n, step in enumerate(steps, 1):
            argv_ = [str(tool), 'run', '-p', str(target), *step]
            print(f'[tools] critic2 3/3 build ({n}/3): ' + ' '.join(step), flush=True)
            code = run_manager(argv_, env)
            if code != 0:
                print(f'[tools] ERROR: the build of critic2 ended with code {code}', flush=True)
                return code
    return 0


def unpack_links(archive, target):
    """The symbolic links of a .tar.gz to a file of the same archive, written as copies of that file (unpack_gxtb
    leaves them out); none out of target. Returns their number."""
    import io
    import posixpath

    target = Path(target).resolve()
    count = 0
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as tar:
        for member in tar.getmembers():
            if not member.issym():
                continue
            source = posixpath.normpath(posixpath.join(posixpath.dirname(member.name), member.linkname))
            place, origin = (target / member.name).resolve(), (target / source).resolve()
            if target not in place.parents or target not in origin.parents or not origin.is_file() or place.exists():
                continue
            place.parent.mkdir(parents=True, exist_ok=True)
            place.write_bytes(origin.read_bytes())
            count += 1
    return count


def _fetch(url):
    """The bytes of url (no checksum to check them by)."""
    import urllib.error
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=600) as response:
            return response.read()
    except urllib.error.URLError as exc:
        if 'CERTIFICATE_VERIFY_FAILED' not in str(exc):
            raise
        return curl(url)


def install_critic2(tool, root):
    """critic2 into .tools/critic2: the build of GitHub (its SHA-256 checked) or one built here; checked by a run."""
    found = critic2_file()
    if found is not None:
        name, sha256 = found
        print('[tools] critic2: ' + CRITIC2_URL.format(name), flush=True)
        try:
            archive = download(CRITIC2_URL.format(name), sha256)
        except (OSError, ValueError) as exc:
            print(f'[tools] ERROR: the archive of critic2: {exc}', flush=True)
            return 1
        count = unpack_gxtb(archive, name, critic2_prefix(root))
        print(f'[tools] critic2: {count} files', flush=True)
    else:
        if tool is None:
            tool = manager(root)
        if tool is None:
            try:
                tool = download_micromamba(root)
            except (OSError, ValueError) as exc:
                print(f'[tools] ERROR: no conda/mamba and micromamba could not be downloaded: {exc}', flush=True)
                return 1
        code = build_critic2(tool, root)
        if code != 0:
            return code
    program = critic2_program(root)
    if program is None:
        print('[tools] ERROR: no program critic2 in ' + str(critic2_prefix(root)), flush=True)
        return 1
    line = critic2_check(program)
    if not line:
        print('[tools] ERROR: critic2 does not start: ' + critic2_check.said, flush=True)
        return 1
    print('[tools] critic2: ' + line, flush=True)
    print('[tools] done: critic2 is in ' + str(critic2_prefix(root)), flush=True)
    return 0


def gpaw_prefix(root):
    """The own prefix of GPAW (0.366.0), with its Python."""
    return Path(root) / '.tools' / 'gpaw'


def gpaw_has_phonopy(program):
    """Whether the prefix of the Python of GPAW has Phonopy (0.372.0: GPAW_EXTRAS; an older install has not)."""
    prefix_ = Path(program).resolve().parent.parent
    return any(p.is_dir() for p in (prefix_ / 'lib').glob('python3*/site-packages/phonopy'))


def gpaw_program(root=None):
    """The Python of the GPAW prefix, or None (no Windows build)."""
    for base in ([Path(root)] if root else tool_roots()):
        prefix_ = gpaw_prefix(base)
        path = prefix_ / 'bin' / 'python'
        if path.is_file() and any(p.is_dir() for p in (prefix_ / 'lib').glob('python3*/site-packages/gpaw')):
            return path
    return None


def veloxchem_prefix(root):
    """The own prefix of VeloxChem (0.363.0), with its Python."""
    return Path(root) / '.tools' / 'veloxchem'


def veloxchem_program(root=None, windows=None):
    """The Python of the VeloxChem prefix, or None."""
    windows = os.name == 'nt' if windows is None else windows
    for base in ([Path(root)] if root else tool_roots()):
        prefix_ = veloxchem_prefix(base)
        path = prefix_ / ('python.exe' if windows else 'bin/python')
        packages = [prefix_ / 'Lib' / 'site-packages' / 'veloxchem'] if windows else list(
            (prefix_ / 'lib').glob('python3*/site-packages/veloxchem'))
        if path.is_file() and any(p.is_dir() for p in packages):
            return path
    return None


def dftb_sets(program):
    """The folder of the parameter sets of a dftb+ (share/slakos next to its bin) when it holds 3ob or mio, or None."""
    folder = Path(program).parent.parent / 'share' / 'slakos'
    return folder if any((folder / name / 'H-H.skf').is_file() for name in DFTB_SETS) else None


def psi4_prefix(root):
    """The prefix of Psi4 (its own Python)."""
    return Path(root) / '.tools' / 'psi4'


def psi4_program(root=None, windows=None):
    """psi4 of the prefix of the program (of another version next to this one too), else None. On Windows the conda
    launcher Scripts\\psi4.exe (of psi4-script.py; the win-64 build of conda-forge 1.11, its file list 2026-12-07)."""
    windows = os.name == 'nt' if windows is None else windows
    for base in ([root] if root else tool_roots()):
        path = psi4_prefix(base) / ('Scripts/psi4.exe' if windows else 'bin/psi4')
        if (path.is_file() if windows else _executable(path)):
            return path
    return None


def conda_windows_path(program):
    """The folders a program of a conda prefix on Windows needs in PATH without the activation of its environment (the
    DLLs of the prefix: python3xx.dll at its top, the libraries in Library\\bin) — for a program in <prefix>\\Scripts or
    <prefix>\\Library\\bin; [] for any other."""
    here = Path(program).parent
    top = here.parent.parent if here.name.lower() == 'bin' and here.parent.name.lower() == 'library' else (
        here.parent if here.name.lower() == 'scripts' else None)
    if top is None or not (top / 'conda-meta').is_dir():
        return []
    return [str(top), str(top / 'Library' / 'mingw-w64' / 'bin'), str(top / 'Library' / 'usr' / 'bin'),
            str(top / 'Library' / 'bin'), str(top / 'Scripts')]


def cp2k_prefix(root):
    """The prefix of CP2K (its own MPICH)."""
    return Path(root) / '.tools' / 'cp2k'


def _gamess_prefix(root):
    from modules.sextant.gamess_build import gamess_prefix

    return gamess_prefix(root)


def places(root, packages):
    """The folders the packages go to, in their order and each once: Quantum ESPRESSO, NWChem, Psi4 and CP2K have
    prefixes of their own, the rest share .tools/calc."""
    own = {'qe': qe_prefix, 'nwchem': nwchem_prefix, 'psi4': psi4_prefix, 'cp2k': cp2k_prefix, 'pyscf': pyscf_prefix,
           'dftbplus': dftb_prefix, 'sparrow': sparrow_prefix, 'veloxchem': veloxchem_prefix,
           'gpaw': gpaw_prefix, 'siesta': siesta_prefix, 'gxtb': gxtb_prefix,
           'aimnet2': aimnet2_prefix, 'mace': mace_prefix, 'critic2': critic2_prefix, 'gamess': _gamess_prefix}
    found = []
    for package in packages:
        where = own.get(package, prefix)(root)
        if where not in found:
            found.append(where)
    return found


def cp2k_installable(system=None):
    """conda-forge has CP2K for Linux (x86-64, aarch64) only; a Mac takes it from Homebrew («brew install
    cp2k» run by the installer, cp2k_by_brew), Windows — the build of MSYS2 (qe_windows.install_cp2k; checked on
    the owner's laptop 2026-11-28: Si of 54 atoms, E = −212.57644 Eh, with the file of cp2k_statm)."""
    return (system or platform.system()) in ('Linux', 'Darwin', 'Windows')


def cp2k_by_brew(system=None):
    """CP2K of this system comes from Homebrew (macOS: its bottle for Apple Silicon and Intel, with Open MPI)."""
    return (system or platform.system()) == 'Darwin'


BREW_PATHS = ('/opt/homebrew/bin/brew', '/usr/local/bin/brew', str(Path.home() / '.homebrew' / 'bin' / 'brew'))


def brew_program():
    """Homebrew of this Mac (the usual folders first: a program started from the Finder has a short PATH)."""
    for path in BREW_PATHS:
        if _executable(Path(path)):
            return Path(path)
    found = shutil.which('brew')
    return Path(found) if found else None


def cp2k_program(root=None):
    """CP2K of its prefix, else in PATH, else of Homebrew, else None."""
    for base in ([root] if root else tool_roots()):  # of another version next to this one too
        for name in CP2K_NAMES:
            path = cp2k_prefix(base) / 'bin' / name
            if _executable(path) or (name.endswith('.exe') and path.is_file()):  # a Windows program has no such bit
                return path
    for name in CP2K_NAMES:
        found = shutil.which(name)
        if found:
            return Path(found)
    for folder in CP2K_DIRS:
        for name in CP2K_NAMES:
            if _executable(Path(folder) / name):
                return Path(folder) / name
    return None


def cp2k_environment(program, processes=1, environ=None):
    """The environment of a run of CP2K: its folder first in PATH; a build without MPI (cp2k.ssmp — Windows) takes the
    processes asked for as threads of OpenMP with a stack of their own, an MPI build one thread per process; the data
    of a CP2K of MSYS2 (the path compiled into it is that of the machine it was built on) — by CP2K_DATA_DIR."""
    env = dict(os.environ if environ is None else environ)
    program = Path(program)
    threads = 'ssmp' in program.name.lower()
    env['OMP_NUM_THREADS'] = str(max(1, int(processes))) if threads else '1'
    if threads:
        env['OMP_STACKSIZE'] = '512M'
    env['PATH'] = os.pathsep.join([str(program.parent), env.get('PATH', '')])
    data = program.parent.parent / 'share' / 'cp2k' / 'data'
    if program.suffix.lower() == '.exe' and (data / 'BASIS_MOLOPT').is_file():
        env['CP2K_DATA_DIR'] = str(data)
    return env


STATM = '100000 50000 0 0 0 0 0\n'  # pages: size, resident, shared, text, lib, data, dirty


def cp2k_statm(folder, system=None):
    """CP2K of MSYS2 (Windows) reads /proc/self/statm at its start (DBCSR 2.10, the memory it reports) — on Windows
    the path is that of the drive of the folder of the calculation (C:\\proc\\self\\statm); without the file CP2K
    stops before the first step. The file is written once, before a run, and left (a later run reads it too).
    Returns its path (None — not Windows); ValueError with what to do when it cannot be written."""
    if (system or platform.system()) != 'Windows':
        return None
    anchor = Path(folder).anchor or Path.cwd().anchor
    path = Path(anchor) / 'proc' / 'self' / 'statm'
    if path.is_file():
        return path
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(STATM, encoding='ascii', newline='\n')
    except OSError as exc:
        raise ValueError(f'CP2K needs the file {path} (its build for Windows reads it at the start) and it was not '
                         f'written ({exc}); create it once by hand in PowerShell: New-Item -ItemType Directory -Force '
                         f'{path.parent}; Set-Content {path} "{STATM.strip()}"') from None
    return path


def _executable(path):
    p = Path(path)
    return p.is_file() and os.access(p, os.X_OK)


def _registered(home):
    """Prefixes conda itself lists in ~/.conda/environments.txt (the base one among them)."""
    try:
        lines = (Path(home) / '.conda' / 'environments.txt').read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return []
    return [Path(line.strip()) for line in lines if line.strip()]


def manager(root, home=None, path_env=None, system=True):
    """A conda-compatible package manager on this computer, or None. A program started from the Finder has
    neither CONDA_EXE nor the PATH of the shell, so the usual folders and ~/.conda/environments.txt are read too."""
    root, home = Path(root), Path(home or Path.home())
    path_env = os.environ.get('PATH', '') if path_env is None else path_env
    candidates = [root / '.tools' / 'bin' / ('micromamba.exe' if os.name == 'nt' else 'micromamba')]
    if os.environ.get('CONDA_EXE'):
        candidates.append(Path(os.environ['CONDA_EXE']))
    names = ('micromamba.exe', 'mamba.exe', 'conda.exe') if os.name == 'nt' else ('micromamba', 'mamba', 'conda')
    for name in names:
        candidates += [Path(d) / name for d in path_env.split(os.pathsep) if d]
    bases = [home / c for c in CONDA_HOMES] + _registered(home) + ([Path(p) for p in SYSTEM_CONDA] if system else [])
    for base in bases:
        if os.name == 'nt':  # Miniconda / Miniforge of Windows
            candidates += [base / 'Scripts' / 'mamba.exe', base / 'Scripts' / 'conda.exe', base / 'condabin' / 'conda.bat']
        else:
            candidates += [base / 'bin' / 'mamba', base / 'bin' / 'conda', base / 'condabin' / 'conda']
    return next((c for c in candidates if _executable(c)), None)


def command(tool, root, packages, windows=None, darwin=None):
    windows = os.name == 'nt' if windows is None else windows
    darwin = platform.system() == 'Darwin' if darwin is None else darwin  # CREST 2.12 on macOS
    if list(packages) == ['cp2k']:  # CP2K into its own prefix
        target = cp2k_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL, CP2K_PACKAGES['cp2k']]
    if list(packages) == ['nwchem']:  # NWChem into its own prefix
        target = nwchem_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL,
                NWCHEM_PACKAGES['nwchem']]
    if list(packages) == ['pyscf']:  # PySCF into its own prefix (0.359.0)
        target = pyscf_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        extras = tuple(p for p in PYSCF_EXTRAS if not (windows and p == 'pyscf-dispersion'))
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL,
                PYSCF_PACKAGES['pyscf'], *extras]
    if list(packages) == ['mace']:  # MACE into its own prefix (0.377.0): PyTorch for the processor, ASE, Phonopy
        target = mace_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL,
                MACE_PACKAGES['mace'], *MACE_EXTRAS]
    if list(packages) == ['aimnet2']:  # AIMNet2 into its own prefix (0.371.0): PyTorch for the processor
        target = aimnet2_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL,
                AIMNET2_PACKAGES['aimnet2'], *AIMNET2_EXTRAS]
    if list(packages) == ['siesta']:  # SIESTA into its own prefix (0.367.0)
        target = siesta_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL,
                SIESTA_PACKAGES['siesta'], *SIESTA_EXTRAS]
    if list(packages) == ['gpaw']:  # GPAW into its own prefix (0.366.0)
        target = gpaw_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL,
                GPAW_PACKAGES['gpaw'], *GPAW_EXTRAS]
    if list(packages) == ['veloxchem']:  # VeloxChem into its own prefix (0.363.0): its channel first
        target = veloxchem_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', VELOXCHEM_CHANNEL, '-c', CHANNEL,
                VELOXCHEM_PACKAGES['veloxchem'], *VELOXCHEM_EXTRAS]
    if list(packages) == ['sparrow']:  # SCINE Sparrow into its own prefix (0.362.0)
        target = sparrow_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL,
                SPARROW_PACKAGES['sparrow'], *SPARROW_EXTRAS]
    if list(packages) == ['dftbplus']:  # DFTB+ into its own prefix (0.360.0); its parameter sets: install_dftb
        target = dftb_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL,
                DFTB_PACKAGES['dftbplus']]
    if list(packages) == ['psi4']:  # Psi4 into its own prefix
        target = psi4_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL,
                PSI4_PACKAGES['psi4'], *PSI4_EXTRAS]
    if list(packages) == ['qe']:  # Quantum ESPRESSO into its own prefix
        target = qe_prefix(root)
        verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
        return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL, QE_PACKAGES['qe']]
    target = prefix(root)
    verb = 'install' if (target / 'conda-meta').is_dir() else 'create'
    specs = [(WINDOWS_PACKAGES if windows else MACOS_PACKAGES if darwin else PACKAGES)[p] for p in packages]
    return [str(tool), verb, '-y', '-p', str(target), '--override-channels', '-c', CHANNEL, *specs]


def own_copy(path):
    """A program the package manager hard-linked from its package cache becomes a file of its own. macOS resolves
    @rpath (@loader_path/../lib) of a hard-linked executable from another of its names — the copy in the cache, where
    lib/ is not: CREST 2.12 first linked into another environment stops with «dyld: Library not loaded:
    @rpath/libomp.dylib … tried: '/opt/anaconda3/pkgs/crest-2.12-hd8c59f4_0/bin/../lib/libomp.dylib'».
    Returns True when the file was copied."""
    path = Path(path)
    try:
        if path.is_symlink() or not path.is_file() or os.stat(path).st_nlink < 2:
            return False
        temporary = path.with_name(path.name + '.azimuth-copy')
        shutil.copy2(path, temporary)
        os.replace(temporary, path)
        return True
    except OSError:
        return False


def platform_name():
    system, machine = platform.system(), platform.machine().lower()
    if system == 'Darwin':
        return 'osx-arm64' if machine in ('arm64', 'aarch64') else 'osx-64'
    if system == 'Linux':
        return 'linux-aarch64' if machine in ('arm64', 'aarch64') else 'linux-64'
    if system == 'Windows':
        return 'win-64'
    return None


def unpack_micromamba(archive, target):
    """bin/micromamba (Library/bin/micromamba.exe of the Windows build) of a .tar.bz2 archive (bytes) written
    to target (executable)."""
    names = ('bin/micromamba', 'Library/bin/micromamba.exe')
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:bz2') as tar:
        member = next((m for m in tar.getmembers() if m.name.lstrip('./') in names), None)
        if member is None or not member.isfile():
            raise ValueError('the archive has no bin/micromamba')
        data = tar.extractfile(member).read()
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    target.chmod(0o755)
    return target


def check_micromamba(archive, name):
    """The archive (bytes) of micromamba for the platform name, or ValueError when its SHA-256 is not the pinned one."""
    import hashlib

    digest = hashlib.sha256(archive).hexdigest()
    if digest != MICROMAMBA_SHA256.get(name):
        raise ValueError(f'micromamba {MICROMAMBA_VERSION} for {name}: the checksum {digest} is not the expected one '
                         '— the download is refused')
    return archive


def download_micromamba(root):
    import urllib.error
    import urllib.request

    name = platform_name()
    if name is None:
        raise ValueError('no micromamba build for this system')
    url = MICROMAMBA_URL.format(name)
    print(f'[tools] downloading micromamba: {url}', flush=True)
    try:
        with urllib.request.urlopen(url, timeout=120) as response:
            archive = response.read()
    except urllib.error.URLError as exc:
        if 'CERTIFICATE_VERIFY_FAILED' not in str(exc):
            raise
        # the Python of python.org on macOS has no root certificates until «Install Certificates.command»;
        # the system curl checks the certificate with the keychain of macOS (the check stays on)
        print('[tools] Python has no root certificates here — downloading with /usr/bin/curl', flush=True)
        archive = curl(url)
    check_micromamba(archive, name)
    name = 'micromamba.exe' if os.name == 'nt' else 'micromamba'
    return unpack_micromamba(archive, Path(root) / '.tools' / 'bin' / name)


def curl(url, program='/usr/bin/curl'):
    if not _executable(program):
        raise OSError('no /usr/bin/curl')
    done = subprocess.run([program, '-fsSL', '--max-time', '300', url], capture_output=True, timeout=320)
    if done.returncode != 0:
        raise OSError('curl: ' + done.stderr.decode('utf-8', 'replace').strip())
    return done.stdout


def manager_env(root):
    """The environment of the package manager: micromamba keeps its cache in .tools; conda does not ask the channel
    for its notices (the notices of a channel of the mirror in .condarc were asked even with the full address)."""
    env = dict(os.environ)
    env.setdefault('MAMBA_ROOT_PREFIX', str(Path(root) / '.tools' / 'mamba'))
    env['CONDA_NUMBER_CHANNEL_NOTICES'] = '0'
    return env


def run_manager(argv, env):
    """The package manager run with its output copied to this output (the log of the window): with an inherited
    console conda.exe of Windows opened a window of its own and its reason never reached install.log."""
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0
    try:
        process = subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, creationflags=flags)
    except OSError as exc:
        print(f'[tools] ERROR: the package manager does not start: {exc}', flush=True)
        return 1
    for line in iter(process.stdout.readline, b''):
        print(line.decode('utf-8', 'replace').rstrip(), flush=True)
    process.stdout.close()
    return process.wait()


# -- removal (0.357.0, the owner: «кнопку удалить, чтоб ненужные программы там же и удалять с компьютера») --------
# Only what Azimuth put into its own .tools: a prefix of its own is deleted whole, a package of the shared .tools/calc
# is removed by the package manager; a program of the computer (Homebrew, the user's conda, ORCA) is never touched.
SHARED_NAMES = {'openmpi': ('openmpi', 'msmpi'), 'xtb': ('xtb',), 'crest': ('crest',), 'mopac': ('mopac',)}


def _own_prefixes():
    return {'qe': qe_prefix, 'nwchem': nwchem_prefix, 'psi4': psi4_prefix, 'cp2k': cp2k_prefix, 'pyscf': pyscf_prefix,
            'dftbplus': dftb_prefix, 'sparrow': sparrow_prefix, 'veloxchem': veloxchem_prefix,
           'gpaw': gpaw_prefix, 'siesta': siesta_prefix, 'gxtb': gxtb_prefix,
           'aimnet2': aimnet2_prefix, 'mace': mace_prefix, 'critic2': critic2_prefix}


def _shared_installed(root, package):
    meta = prefix(root) / 'conda-meta'
    return [name for name in SHARED_NAMES.get(package, ()) if any(meta.glob(f'{name}-[0-9]*.json'))]


def installed_here(package, root=None):
    """The folder in .tools where Azimuth installed package (its own prefix, or .tools/calc for the small ones), or
    None — not installed by Azimuth into this folder of the program (nothing to remove here)."""
    root = Path(root or default_root())
    own = _own_prefixes().get(package)
    if own is not None:
        target = own(root)
        try:
            return target if target.is_dir() and any(target.iterdir()) else None
        except OSError:
            return None
    return prefix(root) if _shared_installed(root, package) else None


def _inside_tools(path, root):
    try:
        Path(path).resolve().relative_to((Path(root) / '.tools').resolve())
        return Path(path).resolve() != (Path(root) / '.tools').resolve()
    except (OSError, ValueError):
        return False


def remove(packages, root, tool=None):
    """Remove packages installed by Azimuth from root/.tools; every step printed, 0 when all are gone."""
    root = Path(root)
    shared = []
    for package in packages:
        where = installed_here(package, root)
        if where is None:
            print(f'[tools] {package}: not installed by Azimuth in {root / ".tools"} — nothing removed', flush=True)
            continue
        if package in _own_prefixes():
            if not _inside_tools(where, root):  # never anything outside .tools
                print(f'[tools] ERROR: {where} is not inside {root / ".tools"}', flush=True)
                return 1
            print(f'[tools] removing {package}: {where}', flush=True)
            try:
                shutil.rmtree(where)
            except OSError as exc:
                print(f'[tools] ERROR: {where} could not be removed: {exc}', flush=True)
                return 1
        else:
            shared += _shared_installed(root, package)
    if shared:
        tool = tool or manager(root)
        if tool is None:
            print('[tools] ERROR: no package manager to remove ' + ', '.join(shared), flush=True)
            return 1
        argv = [str(tool), 'remove', '-y', '-p', str(prefix(root)), *shared]
        print('[tools] ' + ' '.join(argv), flush=True)
        code = run_manager(argv, manager_env(root))
        if code != 0:
            print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
            return code
    left = [p for p in packages if installed_here(p, root) is not None]
    if left:
        print('[tools] ERROR: still installed: ' + ', '.join(left), flush=True)
        return 1
    print('[tools] removed', flush=True)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description='Install Open MPI 4.1, xtb and CREST into .tools/calc')
    parser.add_argument('packages', nargs='*', help='openmpi, xtb, crest (default: all three)')
    parser.add_argument('--root', default=str(default_root()))
    parser.add_argument('--log', default='', help='0.91.57: the log file (the .exe of the installer has no console)')
    parser.add_argument('--remove', action='store_true', help='0.357.0: remove the packages Azimuth installed')
    parser.add_argument('--sources', default='', help='0.374.2: the folder of the sources of GAMESS (for «gamess»)')
    args = parser.parse_args(argv)
    if args.remove:
        if not args.packages:
            print('[tools] ERROR: name the programs to remove', flush=True)
            return 2
        return remove(list(dict.fromkeys(args.packages)), Path(args.root))
    for stream in (sys.stdout, sys.stderr):  # a console in cp1251 (Russian Windows) cannot print «→»: UTF-8, else «?»
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, ValueError, OSError):
            pass
    root = Path(args.root)
    windows = os.name == 'nt'
    packages = list(dict.fromkeys(args.packages or (['openmpi', 'xtb'] if windows else ['openmpi', 'xtb', 'crest'])))
    if windows and 'crest' in packages:  # no CREST for Windows on conda-forge
        print('[tools] CREST has no build for Windows — skipped (it runs on macOS and Linux, or on a server).', flush=True)
        packages.remove('crest')
        if not packages:
            return 2
    if windows and 'qe' in packages:  # no Quantum ESPRESSO for Windows on conda-forge: the build of MSYS2
        from modules.sextant import qe_windows

        rest = [p for p in packages if p != 'qe']
        code = main(rest + ['--root', str(root)]) if rest else 0  # the others first: they bring the package manager
        return qe_windows.install(root, say=lambda line: print(line, flush=True)) if code == 0 else code
    if windows and 'cp2k' in packages:  # no CP2K for Windows on conda-forge either: the build of MSYS2
        from modules.sextant import qe_windows

        rest = [p for p in packages if p != 'cp2k']
        code = main(rest + ['--root', str(root)]) if rest else 0
        return qe_windows.install_cp2k(root, say=lambda line: print(line, flush=True)) if code == 0 else code
    if windows and 'nwchem' in packages:  # no NWChem for Windows on conda-forge
        print('[tools] NWChem has no build for Windows — skipped (it runs on macOS and Linux, or on a server).', flush=True)
        packages.remove('nwchem')
        if not packages:
            return 2
    if windows and 'sparrow' in packages:  # no SCINE Sparrow for Windows on conda-forge (0.362.0)
        print('[tools] Sparrow has no build for Windows — skipped (it runs on macOS and Linux, or on a server).', flush=True)
        packages.remove('sparrow')
        if not packages:
            return 2
    if windows and 'dftbplus' in packages:  # no DFTB+ for Windows on conda-forge (0.360.0)
        print('[tools] DFTB+ has no build for Windows — skipped (it runs on macOS and Linux, or on a server).', flush=True)
        packages.remove('dftbplus')
        if not packages:
            return 2
    if 'gamess' in packages:  # GAMESS: built from the sources the user downloaded (gamess_build, 0.374.2)
        from modules.sextant import gamess_build

        rest = [p for p in packages if p != 'gamess']
        code = main(rest + ['--root', str(root)]) if rest else 0
        if code != 0:
            return code
        tool = manager(root)
        if tool is None:
            try:
                tool = download_micromamba(root)
            except (OSError, ValueError) as exc:
                print(f'[tools] ERROR: no conda/mamba and micromamba could not be downloaded: {exc}', flush=True)
                return 1
        return gamess_build.build(tool, root, args.sources)
    if 'critic2' in packages:  # critic2: a build of GitHub, or built from its sources here (0.373.0)
        rest = [p for p in packages if p != 'critic2']
        code = main(rest + ['--root', str(root)]) if rest else 0
        return install_critic2(None, root) if code == 0 else code
    if 'gxtb' in packages:  # g-xTB: an archive of GitHub, no package manager (0.370.0)
        rest = [p for p in packages if p != 'gxtb']
        code = main(rest + ['--root', str(root)]) if rest else 0
        return install_gxtb(None, root) if code == 0 else code
    if 'cp2k' in packages and cp2k_by_brew():  # a Mac — the others from conda-forge, then CP2K of Homebrew
        rest = [p for p in packages if p != 'cp2k']
        code = main(rest + ['--root', str(root)]) if rest else 0
        return install_cp2k_brew() if code == 0 else code
    if 'cp2k' in packages and not cp2k_installable():
        print('[tools] CP2K has no conda-forge build for this system — on a Mac: «brew install cp2k» in the Terminal '
              '(Homebrew); on Windows: a server.', flush=True)
        packages.remove('cp2k')
        if not packages:
            return 2
    unknown = [p for p in packages if p not in PACKAGES and p not in QE_PACKAGES and p not in CP2K_PACKAGES
               and p not in NWCHEM_PACKAGES and p not in PSI4_PACKAGES and p not in PYSCF_PACKAGES
               and p not in DFTB_PACKAGES and p not in SPARROW_PACKAGES and p not in VELOXCHEM_PACKAGES
               and p not in GPAW_PACKAGES and p not in SIESTA_PACKAGES and p not in GXTB_PACKAGES and p not in AIMNET2_PACKAGES
               and p not in MACE_PACKAGES]
    if unknown:
        print('[tools] ERROR: unknown package: ' + ', '.join(unknown), flush=True)
        return 2
    print(f'[tools] 1/3 package manager ({", ".join(packages)} → {prefix(root)})', flush=True)
    tool = manager(root)
    if tool is None:
        try:
            tool = download_micromamba(root)
        except (OSError, ValueError) as exc:
            print(f'[tools] ERROR: no conda/mamba and micromamba could not be downloaded: {exc}', flush=True)
            return 1
    print(f'[tools] using {tool}', flush=True)
    qe = 'qe' in packages
    cp2k = 'cp2k' in packages
    nwchem = 'nwchem' in packages
    psi4 = 'psi4' in packages
    pyscf = 'pyscf' in packages
    dftb = 'dftbplus' in packages
    sparrow = 'sparrow' in packages
    veloxchem = 'veloxchem' in packages
    gpaw = 'gpaw' in packages
    siesta = 'siesta' in packages
    gxtb = 'gxtb' in packages
    aimnet2 = 'aimnet2' in packages
    mace = 'mace' in packages
    packages = [p for p in packages if p not in ('qe', 'cp2k', 'nwchem', 'psi4', 'pyscf', 'dftbplus', 'sparrow',
                                                 'veloxchem', 'gpaw', 'siesta', 'gxtb', 'aimnet2', 'mace')]
    if not packages:  # Quantum ESPRESSO, NWChem, Psi4, CP2K, PySCF, DFTB+, Sparrow, VeloxChem, GPAW, SIESTA — own prefixes
        return _separate(tool, root, qe, nwchem, cp2k, psi4, pyscf, dftb, sparrow, veloxchem, gpaw, siesta, gxtb, aimnet2,
                         mace)
    argv_ = command(tool, root, packages)
    print('[tools] 2/3 ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    print('[tools] 3/3 check', flush=True)
    if windows:  # the programs asked for are there (MS-MPI: mpiexec.exe and its smpd.exe)
        wanted = {'openmpi': ('mpiexec.exe', 'smpd.exe'), 'xtb': ('xtb.exe',), 'mopac': ('mopac.exe',)}
        for package in packages:
            for name in wanted.get(package, ()):
                where = next((d / name for d in bin_dirs(root, True) if (d / name).is_file()), None)
                if where is None:
                    print(f'[tools] ERROR: {name} was not installed', flush=True)
                    return 1
                print(f'[tools] {name}: {where}', flush=True)
        print('[tools] done', flush=True)
        return 0
    if 'openmpi' in packages:
        mpirun = prefix(root) / 'bin' / 'mpirun'
        if not _executable(mpirun):
            print('[tools] ERROR: mpirun was not installed', flush=True)
            return 1
        env['OPAL_PREFIX'] = str(prefix(root))
        try:
            version = subprocess.run([str(mpirun), '--version'], capture_output=True, text=True, env=env, timeout=60,
                                     encoding='utf-8', errors='replace').stdout
        except (OSError, subprocess.SubprocessError) as exc:
            print(f'[tools] ERROR: mpirun --version failed: {exc}', flush=True)
            return 1
        print('[tools] ' + (version.strip().splitlines() or [''])[0], flush=True)
        if '4.1' not in version:
            print('[tools] ERROR: ORCA needs Open MPI 4.1', flush=True)
            return 1
    for name in ('xtb', 'crest', 'mopac'):
        if name in packages and not _executable(prefix(root) / 'bin' / name):
            print(f'[tools] ERROR: {name} was not installed', flush=True)
            return 1
        if name in packages and platform.system() == 'Darwin' and own_copy(prefix(root) / 'bin' / name):
            print(f'[tools] {name}: a copy of its own instead of a hard link to the package cache', flush=True)
    if 'crest' in packages:  # it starts (its libraries load) and says its version
        try:
            said = subprocess.run([str(prefix(root) / 'bin' / 'crest'), '--version'], capture_output=True, text=True,
                                  env=env, timeout=60, encoding='utf-8', errors='replace')
            text = said.stdout + said.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
        line = next((s.strip() for s in text.splitlines() if 'Version' in s), '')
        if not line:
            print('[tools] ERROR: crest does not start: ' + ' '.join(text.split())[:300], flush=True)
            return 1
        print('[tools] crest ' + line, flush=True)
    print('[tools] done: the tools are in ' + str(prefix(root)), flush=True)
    return _separate(tool, root, qe, nwchem, cp2k, psi4, pyscf, dftb, sparrow, veloxchem, gpaw, siesta, gxtb, aimnet2,
                         mace)


def _separate(tool, root, qe, nwchem, cp2k, psi4=False, pyscf=False, dftb=False, sparrow=False, veloxchem=False,
              gpaw=False, siesta=False, gxtb=False, aimnet2=False, mace=False):
    """The programs of their own prefixes, one after another; the first failure stops."""
    for wanted, install in ((qe, install_qe), (nwchem, install_nwchem), (psi4, install_psi4), (pyscf, install_pyscf),
                            (dftb, install_dftb), (sparrow, install_sparrow), (veloxchem, install_veloxchem), (gpaw, install_gpaw), (siesta, install_siesta), (gxtb, install_gxtb), (aimnet2, install_aimnet2), (mace, install_mace),
                            (cp2k, install_cp2k)):
        if wanted:
            code = install(tool, root)
            if code != 0:
                return code
    return 0


def install_nwchem(tool, root):
    """NWChem into .tools/nwchem; checked by a helium atom in STO-3G (NWCHEM_CHECK): the program starts, finds its
    basis library and prints «Total SCF energy»."""
    import tempfile

    argv_ = command(tool, root, ['nwchem'])
    print('[tools] NWChem: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    program = nwchem_prefix(root) / 'bin' / 'nwchem'
    if not _executable(program):
        print('[tools] ERROR: nwchem was not installed', flush=True)
        return 1
    if platform.system() == 'Darwin' and own_copy(program):
        print('[tools] nwchem: a copy of its own instead of a hard link to the package cache', flush=True)
    env.update(nwchem_environment(program))
    with tempfile.TemporaryDirectory(prefix='azimuth-nwchem-') as folder:
        (Path(folder) / 'check.nw').write_text(NWCHEM_CHECK, encoding='ascii')
        try:
            said = subprocess.run([str(program), 'check.nw'], cwd=folder, capture_output=True, text=True, env=env,
                                  timeout=300, encoding='utf-8', errors='replace')
            text = said.stdout + said.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'Total SCF energy' in s), '')
    if not line:
        print('[tools] ERROR: nwchem does not start or finds no basis library: ' + ' '.join(text.split())[-300:],
              flush=True)
        return 1
    print('[tools] NWChem: ' + line, flush=True)
    print('[tools] done: NWChem is in ' + str(nwchem_prefix(root)), flush=True)
    return 0


def install_pyscf(tool, root):
    """PySCF into .tools/pyscf; checked by the RHF energy of a helium atom in STO-3G (PYSCF_CHECK): its Python and
    libraries load and compute."""
    argv_ = command(tool, root, ['pyscf'])
    print('[tools] PySCF: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    program = pyscf_program(root)
    if program is None:
        print('[tools] ERROR: the Python of PySCF was not installed', flush=True)
        return 1
    try:
        said = subprocess.run([str(program), '-c', PYSCF_CHECK], capture_output=True, text=True, timeout=300,
                              env=dict(env, PYTHONNOUSERSITE='1'), encoding='utf-8', errors='replace')
        text = said.stdout + said.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'Azimuth check' in s), '')
    if not line:
        print('[tools] ERROR: PySCF does not start: ' + ' '.join(text.split())[-300:], flush=True)
        return 1
    print('[tools] PySCF: ' + line, flush=True)
    print('[tools] done: PySCF is in ' + str(pyscf_prefix(root)), flush=True)
    return 0


def download(url, sha256):
    """The bytes of url, refused unless their SHA-256 is the one given."""
    import hashlib
    import urllib.error
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=300) as response:
            data = response.read()
    except urllib.error.URLError as exc:
        if 'CERTIFICATE_VERIFY_FAILED' not in str(exc):
            raise
        data = curl(url)  # the Python of python.org on macOS without root certificates (download_micromamba)
    digest = hashlib.sha256(data).hexdigest()
    if digest != sha256:
        raise ValueError(f'{url}: the checksum {digest} is not the expected one')
    return data


def unpack_sets(archive, top, target):
    """The skfiles of a dftbparams archive (a .tar.gz of GitHub, its folder top) into target, with its README and
    LICENSE; only plain files, by their names (no paths from the archive are trusted)."""
    import io
    import tarfile

    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    count = 0
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as tar:
        for member in tar.getmembers():
            parts = member.name.split('/')
            wanted = (len(parts) == 3 and parts[0] == top and parts[1] == 'skfiles' and parts[2].endswith('.skf')) or (
                len(parts) == 2 and parts[0] == top and parts[1] in ('README', 'LICENSE'))
            if not (wanted and member.isfile()):
                continue
            (target / parts[-1]).write_bytes(tar.extractfile(member).read())
            count += parts[-1].endswith('.skf')
    return count


def install_siesta(tool, root):
    """SIESTA into .tools/siesta and the pseudopotentials of PseudoDojo into share/azimuth-pseudos (<element>.psml);
    checked by the version of the program."""
    argv_ = command(tool, root, ['siesta'])
    print('[tools] SIESTA: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    program = siesta_prefix(root) / 'bin' / 'siesta'
    if not _executable(program):
        print('[tools] ERROR: siesta was not installed', flush=True)
        return 1
    data = siesta_pseudos()
    target = siesta_prefix(root) / 'share' / 'azimuth-pseudos'
    target.mkdir(parents=True, exist_ok=True)
    print(f"[tools] SIESTA: the pseudopotentials {data['version']} ({len(data['files'])} elements) from GitHub",
          flush=True)
    import hashlib

    for symbol, (path, sha256) in data['files'].items():
        kept = target / f'{symbol}.psml'
        if kept.is_file() and hashlib.sha256(kept.read_bytes()).hexdigest() == sha256:
            continue
        try:
            kept.write_bytes(download(SIESTA_RAW.format(repository=data['repository'], commit=data['commit'],
                                                       path=path), sha256))
        except (OSError, ValueError) as exc:
            print(f'[tools] ERROR: the pseudopotential of {symbol}: {exc}', flush=True)
            return 1
    try:
        said = subprocess.run([str(program), '--version'], capture_output=True, text=True, timeout=120,
                              stdin=subprocess.DEVNULL, env=dict(env, OMP_NUM_THREADS='1'), encoding='utf-8',
                              errors='replace')
        text = said.stdout + said.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        text = str(exc)
    line = next((s.strip() for s in text.splitlines() if s.strip().startswith('Version')), '')
    if not line:
        print('[tools] ERROR: SIESTA does not start: ' + ' '.join(text.split())[-300:], flush=True)
        return 1
    print('[tools] SIESTA: ' + ' '.join(line.split()), flush=True)
    print('[tools] done: SIESTA is in ' + str(siesta_prefix(root)), flush=True)
    return 0


def install_gpaw(tool, root):
    """GPAW into .tools/gpaw; checked by the PBE energy of H2 in LCAO dzp (GPAW_CHECK)."""
    import tempfile

    argv_ = command(tool, root, ['gpaw'])
    print('[tools] GPAW: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    program = gpaw_program(root)
    if program is None:
        print('[tools] ERROR: the Python of GPAW was not installed', flush=True)
        return 1
    with tempfile.TemporaryDirectory() as folder:
        try:
            said = subprocess.run([str(program), '-c', GPAW_CHECK], cwd=folder, capture_output=True, text=True,
                                  timeout=600, env=dict(env, PYTHONNOUSERSITE='1', OMP_NUM_THREADS='1'),
                                  encoding='utf-8', errors='replace')
            text = said.stdout + said.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'Azimuth check' in s), '')
    if not line:
        print('[tools] ERROR: GPAW does not start: ' + ' '.join(text.split())[-300:], flush=True)
        return 1
    print('[tools] GPAW: ' + line, flush=True)
    print('[tools] done: GPAW is in ' + str(gpaw_prefix(root)), flush=True)
    return 0


def install_veloxchem(tool, root):
    """VeloxChem into .tools/veloxchem; checked by the RHF energy of H2 in STO-3G (VELOXCHEM_CHECK)."""
    import tempfile

    argv_ = command(tool, root, ['veloxchem'])
    print('[tools] VeloxChem: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    program = veloxchem_program(root)
    if program is None:
        print('[tools] ERROR: the Python of VeloxChem was not installed', flush=True)
        return 1
    with tempfile.TemporaryDirectory() as folder:
        try:
            said = subprocess.run([str(program), '-c', VELOXCHEM_CHECK], cwd=folder, capture_output=True, text=True,
                                  timeout=600, env=dict(env, PYTHONNOUSERSITE='1', OMP_NUM_THREADS='1'),
                                  encoding='utf-8', errors='replace')
            text = said.stdout + said.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'Azimuth check' in s), '')
    if not line:
        print('[tools] ERROR: VeloxChem does not start: ' + ' '.join(text.split())[-300:], flush=True)
        return 1
    print('[tools] VeloxChem: ' + line, flush=True)
    print('[tools] done: VeloxChem is in ' + str(veloxchem_prefix(root)), flush=True)
    return 0


def install_sparrow(tool, root):
    """SCINE Sparrow into .tools/sparrow; checked by a PM6 energy of H2 through its Python interface (SPARROW_CHECK)."""
    import tempfile

    argv_ = command(tool, root, ['sparrow'])
    print('[tools] Sparrow: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    program = sparrow_program(root)
    if program is None:
        print('[tools] ERROR: the Python of Sparrow was not installed', flush=True)
        return 1
    with tempfile.TemporaryDirectory() as folder:
        try:
            said = subprocess.run([str(program), '-c', SPARROW_CHECK], cwd=folder, capture_output=True, text=True,
                                  timeout=300, env=dict(env, PYTHONNOUSERSITE='1'), encoding='utf-8', errors='replace')
            text = said.stdout + said.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'Azimuth check' in s), '')
    if not line:
        print('[tools] ERROR: Sparrow does not start: ' + ' '.join(text.split())[-300:], flush=True)
        return 1
    print('[tools] Sparrow: ' + line, flush=True)
    print('[tools] done: Sparrow is in ' + str(sparrow_prefix(root)), flush=True)
    return 0


def install_dftb(tool, root):
    """DFTB+ into .tools/dftbplus and its parameter sets 3ob and mio into share/slakos; checked by an energy of H2 with
    mio (DFTB_CHECK): the program starts and finds the sets."""
    import tempfile

    argv_ = command(tool, root, ['dftbplus'])
    print('[tools] DFTB+: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    program = dftb_prefix(root) / 'bin' / 'dftb+'
    if not _executable(program):
        print('[tools] ERROR: dftb+ was not installed', flush=True)
        return 1
    slakos = dftb_prefix(root) / 'share' / 'slakos'
    for name, (url, top, sha256) in DFTB_SETS.items():
        print(f'[tools] DFTB+: the parameter set {name} (CC-BY-SA 4.0): {url}', flush=True)
        try:
            count = unpack_sets(download(url, sha256), top, slakos / name)
        except (OSError, ValueError) as exc:
            print(f'[tools] ERROR: the parameter set {name}: {exc}', flush=True)
            return 1
        print(f'[tools] DFTB+: {count} files of {name}', flush=True)
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / 'dftb_in.hsd').write_text(DFTB_CHECK.replace('SKDIR', str(slakos)), encoding='utf-8')
        try:
            said = subprocess.run([str(program)], cwd=folder, capture_output=True, text=True, timeout=300,
                                  encoding='utf-8', errors='replace', env=dict(env, OMP_NUM_THREADS='1'))
            text = said.stdout + said.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
    line = next((s.strip() for s in text.splitlines() if s.startswith('Total Energy:')), '')
    if not line:
        print('[tools] ERROR: DFTB+ does not compute: ' + ' '.join(text.split())[-300:], flush=True)
        return 1
    print('[tools] DFTB+: H2 ' + line, flush=True)
    print('[tools] done: DFTB+ is in ' + str(dftb_prefix(root)), flush=True)
    return 0


DFTB_CHECK = '''Geometry = xyzFormat {
2
check
H 0 0 0
H 0 0 0.74
}
Hamiltonian = DFTB {
  SCC = Yes
  MaxAngularMomentum {
    H = "s"
  }
  SlaterKosterFiles = Type2FileNames {
    Prefix = "SKDIR/mio/"
    Separator = "-"
    Suffix = ".skf"
  }
}
ParserOptions {
  ParserVersion = 14
}
'''


def install_psi4(tool, root):
    """Psi4 into .tools/psi4; checked by a helium atom in STO-3G (PSI4_CHECK): the program starts (its Python and
    libraries load) and prints «Total Energy =»."""
    import tempfile

    argv_ = command(tool, root, ['psi4'])
    print('[tools] Psi4: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    program = psi4_program(root)  # Windows (0.361.0): Scripts\\psi4.exe of the win-64 build
    if program is None:
        print('[tools] ERROR: psi4 was not installed', flush=True)
        return 1
    if os.name == 'nt':  # its DLLs without the activation of the environment
        env['PATH'] = os.pathsep.join(conda_windows_path(program) + [env.get('PATH', '')])
    with tempfile.TemporaryDirectory(prefix='azimuth-psi4-') as folder:
        (Path(folder) / 'check.in').write_text(PSI4_CHECK, encoding='ascii')
        env['PSI_SCRATCH'] = folder
        try:
            said = subprocess.run([str(program), 'check.in', 'check.out'], cwd=folder, capture_output=True, text=True,
                                  env=env, timeout=300, encoding='utf-8', errors='replace')
            text = said.stdout + said.stderr
            out = Path(folder) / 'check.out'
            if out.is_file():
                text += out.read_text(encoding='utf-8', errors='replace')
        except (OSError, subprocess.SubprocessError) as exc:
            text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'Total Energy =' in s), '')
    if not line:
        print('[tools] ERROR: psi4 does not start: ' + ' '.join(text.split())[-300:], flush=True)
        return 1
    print('[tools] Psi4: ' + line, flush=True)
    print('[tools] done: Psi4 is in ' + str(psi4_prefix(root)), flush=True)
    return 0


def nwchem_environment(program):
    """What a NWChem of a conda prefix needs without the activation of its environment: its own MPI (OPAL_PREFIX for an
    Open MPI) and the basis library of the prefix (NWCHEM_BASIS_LIBRARY), when they are there."""
    base = Path(program).resolve().parent.parent
    env = {}
    if (base / 'conda-meta').is_dir():
        env['OPAL_PREFIX'] = str(base)
        for library in (base / 'share' / 'nwchem' / 'libraries', base / 'share' / 'nwchem' / 'data' / 'libraries'):
            if library.is_dir():
                env['NWCHEM_BASIS_LIBRARY'] = str(library) + os.sep
                break
    return env


def install_cp2k(tool, root):
    """CP2K into .tools/cp2k; checked by «cp2k --version» (it starts, its libraries load)."""
    argv_ = command(tool, root, ['cp2k'])
    print('[tools] CP2K: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    program = next((cp2k_prefix(root) / 'bin' / n for n in CP2K_NAMES if _executable(cp2k_prefix(root) / 'bin' / n)), None)
    return _cp2k_starts(program, env, cp2k_prefix(root))


def install_cp2k_brew(brew=None):
    """«brew install cp2k» (no administrator rights: Homebrew is the user's); checked by «cp2k --version».
    No Homebrew — what to do, code 1 (the installer of Homebrew asks for the password: the user runs it)."""
    brew = brew or brew_program()
    if brew is None:
        print('[tools] ERROR: Homebrew not found. Install it from https://brew.sh (the command there, in the Terminal), '
              'then choose CP2K here again — or run «brew install cp2k» yourself.', flush=True)
        return 1
    print(f'[tools] CP2K: {brew} install cp2k', flush=True)
    env = dict(os.environ)
    env.update(HOMEBREW_NO_ENV_HINTS='1', HOMEBREW_NO_INSTALL_CLEANUP='1')
    env['PATH'] = os.pathsep.join([str(Path(brew).parent), '/usr/bin', '/bin', '/usr/sbin', '/sbin', env.get('PATH', '')])
    code = subprocess.call([str(brew), 'install', 'cp2k'], env=env)
    if code != 0:
        print(f'[tools] ERROR: Homebrew ended with code {code}', flush=True)
        return code
    return _cp2k_starts(cp2k_program(), env, Path(brew).parent)


def _cp2k_starts(program, env, where):
    if program is None:
        print('[tools] ERROR: cp2k was not installed', flush=True)
        return 1
    try:
        said = subprocess.run([str(program), '--version'], capture_output=True, text=True, env=env, timeout=120,
                              encoding='utf-8', errors='replace')
        text = said.stdout + said.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'CP2K version' in s), '')
    if not line:
        print('[tools] ERROR: cp2k does not start: ' + ' '.join(text.split())[:300], flush=True)
        return 1
    print('[tools] ' + line, flush=True)
    print('[tools] done: CP2K is in ' + str(where), flush=True)
    return 0


def install_qe(tool, root):
    """Quantum ESPRESSO into .tools/qe; checked by running pw.x on an empty input: it starts (its libraries load)
    and prints «Program PWSCF v.…» before it stops for want of an input."""
    argv_ = command(tool, root, ['qe'])
    print('[tools] Quantum ESPRESSO: ' + ' '.join(argv_), flush=True)
    env = manager_env(root)
    code = run_manager(argv_, env)
    if code != 0:
        print(f'[tools] ERROR: the package manager ended with code {code}', flush=True)
        return code
    pw = qe_prefix(root) / 'bin' / 'pw.x'
    if not _executable(pw):
        print('[tools] ERROR: pw.x was not installed', flush=True)
        return 1
    if platform.system() == 'Darwin' and own_copy(pw):
        print('[tools] pw.x: a copy of its own instead of a hard link to the package cache', flush=True)
    env['OPAL_PREFIX'] = str(qe_prefix(root))  # its own Open MPI 5
    try:
        said = subprocess.run([str(pw)], input='', capture_output=True, text=True, env=env, timeout=120,
                              encoding='utf-8', errors='replace')
        text = said.stdout + said.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        text = str(exc)
    line = next((s.strip() for s in text.splitlines() if 'PWSCF' in s and 'v.' in s), '')
    if not line:
        print('[tools] ERROR: pw.x does not start: ' + ' '.join(text.split())[:300], flush=True)
        return 1
    print('[tools] ' + line, flush=True)
    from modules.sextant import qe_pseudo  # the SSSP pseudopotentials, once

    if not qe_pseudo.installed(root):
        try:
            qe_pseudo.download(root)
        except (OSError, ValueError) as exc:
            print(f'[tools] ERROR: the pseudopotentials SSSP were not downloaded: {exc}', flush=True)
            return 1
    print('[tools] done: Quantum ESPRESSO is in ' + str(qe_prefix(root)), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
