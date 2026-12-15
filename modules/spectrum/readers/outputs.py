"""One entry for the outputs of all supported programs.

read_any(text, path=None) -> orca.Output: Gaussian (gaussian.py), xtb (xtb.py; path: the output file, whose neighbours
xtbopt.xyz, g98.out, charges, wbo are read), Psi4 (psi4.py), NWChem (nwchem.py), Q-Chem (qchem.py), GAMESS (US) and
Firefly (gamess.py), MOPAC (mopac.py, with the .aux next to the output), PySCF (pyscf_out.py: the jobs of Sextant, 0.359.0); GROMACS (0.349.0: said not read; was gromacs.py: md.log of mdrun with the
energies and the trajectory beside it), else ORCA (orca.py, which raises ValueError for
text it does not recognize). program(text) -> 'GROMACS' | 'Gaussian' | 'xtb' | 'Psi4' | 'NWChem' | 'Q-Chem' | 'GAMESS' | 'ORCA'.
Recognition uses the banners of the first 20000 characters: «Entering Gaussian System» / «Gaussian, Inc.» / «Gaussian
09|16:», «xtb version», «Psi4: An Open-Source Ab Initio Electronic Structure Package», «Northwest Computational
Chemistry Package (NWChem)», «Welcome to Q-Chem», «GAMESS VERSION =» / «Firefly version», «MOPAC v<version>» with
«CALCULATION RESULTS». The extensions .nwout, .qcout, .gamout are results too (modules/compass/workspace.file_kind).
Tests: tests/spectrum/test_outputs.py.
"""

import re

from azimuth.i18n import tr
from modules.spectrum.readers.dftb_out import is_dftb, read_dftb
from modules.spectrum.readers.cfour import is_cfour, read_cfour
from modules.spectrum.readers.dalton import is_dalton, read_dalton
from modules.spectrum.readers.gamess import is_gamess, read_gamess
from modules.spectrum.readers.gaussian import is_gaussian, read_gaussian
from modules.spectrum.readers.molcas import is_molcas, read_molcas
from modules.spectrum.readers.mopac import is_mopac, read_mopac
from modules.spectrum.readers.nwchem import is_nwchem, read_nwchem
from modules.spectrum.readers.orca import read_output
from modules.spectrum.readers.results import MAX_BYTES
from modules.spectrum.readers.psi4 import is_psi4, read_psi4
from modules.spectrum.readers.pyscf_out import is_pyscf, read_pyscf
from modules.spectrum.readers.sparrow_out import is_sparrow, read_sparrow
from modules.spectrum.readers.gpaw_out import is_gpaw, read_gpaw
from modules.spectrum.readers.siesta_out import is_siesta, read_siesta
from modules.spectrum.readers.aimnet2_out import is_aimnet2, read_aimnet2
from modules.spectrum.readers.veloxchem_out import is_veloxchem, read_veloxchem
from modules.spectrum.readers.qchem import is_qchem, read_qchem
from modules.spectrum.readers.xtb import is_xtb, read_xtb

GROMACS = re.compile(r':-\) GROMACS - gmx mdrun, (\S+) \(-:')  # the banner of md.log


ORCA_BANNER = re.compile(r'\*\s*O\s+R\s+C\s+A\s*\*')  # the head of every output of ORCA


def program(text):
    if GROMACS.search(text[:5000]):
        return 'GROMACS'
    if is_pyscf(text):  # first: the log of PySCF inside may look like nothing else (0.359.0)
        return 'PySCF'
    if is_dftb(text):  # the job of DFTB+ of Sextant (0.360.0)
        return 'DFTB+'
    if is_sparrow(text):  # the script of SCINE Sparrow of Sextant (0.362.0)
        return 'Sparrow'
    if is_siesta(text):  # the script of SIESTA of Sextant (0.367.0)
        return 'SIESTA'
    if is_aimnet2(text):  # the script of AIMNet2 of Sextant (0.371.0)
        return 'AIMNet2'
    if is_gpaw(text):  # the script of GPAW of Sextant (0.366.0)
        return 'GPAW'
    if is_veloxchem(text):  # the script of VeloxChem of Sextant (0.363.0)
        return 'VeloxChem'
    if is_molcas(text):  # OpenMolcas — its outputs only (0.364.0)
        return 'OpenMolcas'
    if is_dalton(text):  # Dalton — its outputs only (0.364.0)
        return 'Dalton'
    if is_cfour(text):  # CFOUR — its outputs only (0.364.0)
        return 'CFOUR'
    if is_gaussian(text):
        return 'Gaussian'
    if is_xtb(text) and not ORCA_BANNER.search(text[:4000]):
        # 0.378.0: «! XTB2 … NumFreq» of ORCA carries the whole output of xtb inside (tests/data/orca601/xtb_ts_hcn)
        return 'xtb'
    if is_psi4(text):
        return 'Psi4'
    if is_nwchem(text):
        return 'NWChem'
    if is_qchem(text):
        return 'Q-Chem'
    if is_gamess(text):
        return 'GAMESS'
    if is_mopac(text):
        return 'MOPAC'
    return 'ORCA'


READERS = {'NWChem': read_nwchem, 'Q-Chem': read_qchem, 'GAMESS': read_gamess, 'PySCF': read_pyscf,
           'DFTB+': read_dftb, 'Sparrow': read_sparrow,
           'VeloxChem': read_veloxchem, 'GPAW': read_gpaw, 'SIESTA': read_siesta, 'AIMNet2': read_aimnet2, 'OpenMolcas': read_molcas,
           'Dalton': read_dalton, 'CFOUR': read_cfour}
FILTER = 'ORCA, Gaussian, xtb, Psi4, NWChem, Q-Chem, GAMESS, MOPAC (*.out *.log *.nwout *.qcout *.gamout);;Все файлы (*)'


def read_any(text, path=None):
    from modules.spectrum.readers import dynamics

    return dynamics.attach(_read_any(text, path), text, path)


def _read_any(text, path=None):
    if len(text) > MAX_BYTES:
        return read_output(text)  # raises the size message
    found = program(text)
    if found == 'Gaussian':
        return read_gaussian(text)
    if found == 'xtb':
        return read_xtb(text, path)
    if found == 'Psi4':
        return read_psi4(text)
    if found == 'MOPAC':  # the .aux next to the output is read too
        return read_mopac(text, path)
    if found == 'GROMACS':  # 0.349.0: the runs of GROMACS are no more read (their window is gone too)
        raise ValueError(tr('Результаты GROMACS «Азимут» больше не читает (убрано в 0.349.0); траектории .gro, .xtc '
                            'и .trr по-прежнему открываются в Компасе.'))
    if found in READERS:
        return READERS[found](text)
    return read_output(text)
