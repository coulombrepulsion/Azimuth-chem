"""The water-dimer BSSE data of the Atlas (core/data/bsse_water_dimer.json, computed with PySCF) against an
independent program, and two lessons of the course on the AIM and TS pages; no Qt, no browser.

Oracle — ORCA 6.0.1: conventional MP2 and MDCI CCSD(T) (frozen O 1s), TightSCF, the counterpoise correction by
ghost atoms (the dimer, each monomer in the dimer basis, each monomer alone). Geometry: rigid monomers r(OH) =
0.9572 A, HOH = 104.52 deg, a linear O-H...O bond along x, R(O...O) = 2.91 A, the acceptor HOH bisector at 57 deg
to the O...O axis (Cs; the free H of the donor on the other side). The data script is not in the repository; the
tilt was recovered from HF/6-31G and HF/6-31G* of the data and then checked by every other number below.
Values: kcal/mol, (raw, cp); the data are rounded to 0.01, so the bound is 0.006.
"""

import sys
from pathlib import Path

import pytest

from modules.atlas.paths import ATLAS_HOME

if str(ATLAS_HOME) not in sys.path:
    sys.path.insert(0, str(ATLAS_HOME))

from quas_atlas.core import bsse  # noqa: E402

ORCA = {
    '6-31G': {'HF': (-7.433, -6.389), 'MP2': (-7.977, -6.131), 'CCSD(T)': (-7.812, -5.827)},
    '6-31G*': {'HF': (-5.732, -4.635), 'MP2': (-7.066, -5.144), 'CCSD(T)': (-6.789, -4.792)},
    '6-31G**': {'HF': (-5.607, -4.482), 'MP2': (-6.829, -4.860), 'CCSD(T)': (-6.583, -4.588)},
    '6-31+G*': {'HF': (-5.445, -4.207), 'MP2': (-6.743, -4.700), 'CCSD(T)': (-6.601, -4.471)},
    'cc-pVDZ': {'HF': (-5.729, -3.602), 'MP2': (-7.337, -3.848), 'CCSD(T)': (-7.040, -3.624)},
    'aug-cc-pVDZ': {'HF': (-3.710, -3.460), 'MP2': (-5.086, -4.237), 'CCSD(T)': (-5.138, -4.217)},
    'cc-pVTZ': {'HF': (-4.319, -3.462), 'MP2': (-6.022, -4.321), 'CCSD(T)': (-5.854, -4.247)},
    'aug-cc-pVTZ': {'HF': (-3.517, -3.439), 'MP2': (-5.029, -4.555)},
}

WEB = Path(bsse.__file__).resolve().parents[1] / 'web'


@pytest.mark.parametrize('basis', sorted(ORCA))
def test_the_bsse_data_agree_with_orca(basis):
    for method, (raw, cp) in ORCA[basis].items():
        row = bsse.D['bas'][basis][method]
        assert row['raw'] == pytest.approx(raw, abs=0.006), (basis, method)
        assert row['cp'] == pytest.approx(cp, abs=0.006), (basis, method)


def test_the_counterpoise_correction_shrinks_with_the_basis():
    # the BSSE = raw - cp of MP2 falls from 1.8 kcal/mol in 6-31G to under 0.5 in aug-cc-pVTZ (ORCA and the data)
    b = {k: ORCA[k]['MP2'][1] - ORCA[k]['MP2'][0] for k in ('6-31G', 'aug-cc-pVTZ')}
    assert b['6-31G'] > 1.8 and b['aug-cc-pVTZ'] < 0.5


@pytest.mark.parametrize('lang', ['ru', 'en', 'zh'])
def test_the_two_lessons_are_on_the_pages(lang):
    aim = (WEB / lang / 'aim.html').read_text(encoding='utf-8')
    neb = (WEB / lang / 'tsneb.html').read_text(encoding='utf-8')
    bss = (WEB / lang / 'bsse.html').read_text(encoding='utf-8')
    assert aim.count('id="aimInterp"') == 1 and 'ln ρ' in aim and 'Multiwfn' in aim
    assert neb.count('id="nebLinear"') == 1 and 'HCN → HNC' in neb and 'NEB-CI' in neb
    assert bss.count('id="bsseOrca"') == 1 and 'ORCA 6.0.1' in bss and '57°' in bss
