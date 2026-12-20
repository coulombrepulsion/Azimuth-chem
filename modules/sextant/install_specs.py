"""The tables of «Установить программы для расчёта»: the conda packages of each program, the archives fetched with their
SHA-256, the short inputs that check an installation, where CP2K, conda and micromamba are looked for.

§1 PURPOSE
    Data, not procedure, taken out of modules/sextant/install_tools.py (2000 lines): a new version of a program or of
    micromamba is a line here. install_tools imports every name, so install_tools.CP2K_DIRS and the rest are as
    before — tests that put another value there keep working.
§6 NOTES
    The hashes and the versions say where and when they were taken, beside each.
§7 TESTS
    tests/sextant/test_install_tools.py (through install_tools).
"""

from pathlib import Path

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
