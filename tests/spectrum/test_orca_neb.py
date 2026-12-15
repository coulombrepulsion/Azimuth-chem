"""The reaction path of ORCA NEB-CI (modules/spectrum/readers/orca_neb.py) and the path asked through the headless
entry (azimuth/headless.py: settings neb_end, neb_images).

Oracles: the table «PATH SUMMARY» of the real run of ORCA 6.0.1 with xtb 6.7.1 (tests/data/orca601/xtb_neb_hcn, HCN →
HNC, 6 images between the ends) read by eye — 8 rows, «<= CI» at image 3, 72.40 and 19.54 kcal/mol; the energies of
its file _MEP_trj.xyz (−5.502752393780 and −5.387375022970 Eh: 302.92 kJ/mol by hand); the input ORCA ran.
"""

from pathlib import Path

import pytest

from azimuth import headless
from modules.spectrum.readers import orca_neb

RUN = Path(__file__).resolve().parents[1] / 'data' / 'orca601' / 'xtb_neb_hcn'
HCN = {'xyz': '3\nHCN\nC 0.000 0.000 0.000\nN 1.156 0.000 0.000\nH -1.064 0.120 0.000'}
HNC = {'xyz': '3\nHNC\nC 0.000 0.000 0.000\nN 1.170 0.000 0.000\nH 2.165 0.120 0.000'}
NEB = {'method': 'GFN2-xTB', 'task': 'Путь реакции (NEB-CI)', 'cores': 1}


def test_the_table_of_the_path():
    path = orca_neb.read_path((RUN / 'hcn_xtb_neb.out').read_text(encoding='utf-8', errors='replace'))
    assert len(path['images']) == 8 and path['climbing_image'] == 3 and path['converged']
    assert path['barrier_kj'] == pytest.approx(72.40 * 4.184, abs=0.01)
    assert path['reaction_kj'] == pytest.approx(19.54 * 4.184, abs=0.01)
    assert path['images'][3] == {'image': 3, 'distance_angstrom': 0.998, 'energy_hartree': -5.38737,
                                 'relative_kj': pytest.approx(302.92, abs=0.01), 'climbing': True}
    assert path['saddle_xyz'].splitlines()[0] == '3' and 'N 0.696980 0.268458' in path['saddle_xyz']
    assert orca_neb.read_path((RUN / 'hcn_xtb_neb_no_xtb.out').read_text(encoding='utf-8', errors='replace')) is None
    assert orca_neb.read_path('IRC PATH SUMMARY\nStep E(Eh) dE(kcal/mol) max(|G|) RMS(G)\n 1 -1.0 0.0 0.1 0.1\n') is None


def test_the_energies_and_the_frames_of_the_path_file():
    path = orca_neb.read_path((RUN / 'hcn_xtb_neb.out').read_text(encoding='utf-8', errors='replace'))
    band = (RUN / 'hcn_xtb_neb_MEP_trj.xyz').read_text(encoding='utf-8')
    whole = orca_neb.with_trajectory(path, band)
    assert whole['images'][3]['energy_hartree'] == -5.387375022970 and whole['images'][0]['energy_hartree'] == -5.502752393780
    assert whole['barrier_kj'] == pytest.approx((-5.387375022970 + 5.502752393780) * 2625.4996, abs=0.01)
    assert whole['images'][3]['xyz'].splitlines()[2].split()[0] == 'C' and len(whole['images']) == 8
    assert orca_neb.with_trajectory(path, '\n'.join(band.splitlines()[:10])) is path  # not a frame per image


def test_the_path_asked_without_the_window():
    text = headless.preview('orca', HCN, {**NEB, 'neb_end': HNC, 'neb_images': 6})
    ran = (RUN / 'hcn_xtb_neb.inp').read_text(encoding='utf-8').splitlines()
    assert text.splitlines()[1:len(ran)] == ran[1:] and 'end.xyz' in text and '2.165' in text  # the input, then end.xyz
    assert 'nimages 8' in headless.preview('orca', HCN, {**NEB, 'neb_end': HNC})
    for wrong, word in (({**NEB}, 'neb_end'), ({**NEB, 'neb_end': {'xyz': '3\nx\nN 0 0 0\nC 1.17 0 0\nH 2.1 0 0'}}, 'order'),
                        ({**NEB, 'neb_end': HNC, 'neb_images': 2}, 'neb_images'),
                        ({'task': 'Энергия', 'neb_end': HNC}, 'neb_end')):
        with pytest.raises(ValueError, match=word):
            headless.preview('orca', HCN, wrong)
    with pytest.raises(ValueError, match='ORCA'):
        headless.preview('xtb', HCN, {**NEB, 'neb_end': HNC})


def test_linear_ends_need_a_guess_of_the_saddle():
    """Linear HCN and HNC on one axis: the first path would carry H through C and N (ORCA 6.0.1 stopped at image 1,
    2026-12-15) — refused with the way out; with neb_guess ORCA reads guess.xyz (NEB_TS_XYZFile of its manual)."""
    start = {'xyz': '3\nHCN\nC 0.004 0 0\nN 1.142 0 0\nH -1.054 0 0'}
    end = {'xyz': '3\nHNC\nC 0.007 0 0\nN 1.165 0 0\nH 2.163 0 0'}
    bent = {'xyz': '3\nguess\nC 0 0 0\nN 1.19 0 0\nH 0.55 1.10 0'}
    with pytest.raises(ValueError, match='neb_guess'):
        headless.preview('orca', start, {**NEB, 'neb_end': end})
    text = headless.preview('orca', start, {**NEB, 'neb_end': end, 'neb_guess': bent, 'neb_images': 5})
    assert '%neb\n  neb_end_xyzfile "end.xyz"\n  neb_ts_xyzfile "guess.xyz"\n  nimages 5\nend\n' in text
    assert '# guess.xyz\n3\n' in text and text.index('# end.xyz') < text.index('# guess.xyz')
    with pytest.raises(ValueError, match='neb_guess'):
        headless.preview('orca', start, {**NEB, 'neb_end': end, 'neb_guess': {'xyz': '2\nx\nC 0 0 0\nN 1.1 0 0'}})
    with pytest.raises(ValueError, match='neb_guess'):
        headless.preview('orca', start, {'task': 'Энергия', 'neb_guess': bent})


def test_the_result_holds_the_path(tmp_path):
    for name in ('hcn_xtb_neb.out', 'hcn_xtb_neb_MEP_trj.xyz'):
        (tmp_path / name).write_bytes((RUN / name).read_bytes())
    found = headless.result(tmp_path / 'hcn_xtb_neb.out', 'orca', {**NEB, 'neb_end': HNC, 'neb_images': 6})
    path = found['reaction_path']
    assert path['climbing_image'] == 3 and path['barrier_kj'] == pytest.approx(302.92, abs=0.01)
    assert path['trajectory_file'].endswith('hcn_xtb_neb_MEP_trj.xyz') and 'xyz' in path['images'][0]
