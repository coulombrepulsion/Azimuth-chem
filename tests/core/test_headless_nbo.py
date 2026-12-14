"""NBO as data for the MCP server (azimuth/headless_nbo.py, the tool azimuth_nbo)."""
import json
import shutil
from pathlib import Path

import pytest

from azimuth import headless_nbo

DATA = Path(__file__).parents[1] / 'data'
FORMAMIDE = DATA / 'nbo' / 'formamide_rhf_321g.molden.input'
PRINTED = DATA / 'nbo' / 'dvb_sp.out'  # an ORCA output with the analysis of the NBO program


def test_own_analysis_of_formamide(tmp_path):
    found = headless_nbo.analyse(FORMAMIDE, out=tmp_path, top=5, resonance=True)
    assert found['source'] == 'own' and found['version'] == 'Азимут'
    atoms = found['atoms']
    assert [a['symbol'] for a in atoms].count('N') == 1 and abs(sum(a['natural_charge'] for a in atoms)) < 1e-3
    oxygen = next(a for a in atoms if a['symbol'] == 'O')
    assert oxygen['natural_charge'] < -0.4 and oxygen['configuration']
    part, = found['parts']
    assert part['spin'] == 'all' and part['lewis_percent'] > 95
    assert len(part['interactions']) == 5 and part['interactions_total'] >= 5
    strongest = part['interactions'][0]
    # the lone pair of the nitrogen into the π* of C=O: the resonance of the amide, tens of kcal/mol
    assert strongest['donor'].startswith('LP') and 'N' in strongest['donor'] and strongest['acceptor'].startswith('BD*')
    assert strongest['e2_kcal_mol'] > 40
    assert all(a['e2_kcal_mol'] >= b['e2_kcal_mol'] for a, b in zip(part['interactions'], part['interactions'][1:]))
    bonds = [o for o in part['orbitals'] if o['kind'] == 'BD']
    assert bonds and all(len(o['centers']) == 2 and o['centers'][0]['hybrid'] for o in bonds)
    assert found['wiberg']['pairs'][0]['index'] > 1.2 and len(found['wiberg']['valencies']) == len(atoms)
    resonance, = found['resonance']
    assert resonance['structures'][0]['weight_percent'] > 50 and len(resonance['structures']) >= 2
    whole = json.loads(Path(found['file']).read_text(encoding='utf-8'))
    assert Path(found['file']).parent == tmp_path and Path(found['file']).name.endswith('_nbo.json')
    assert len(whole['parts'][0]['interactions']) == part['interactions_total']
    assert len(whole['parts'][0]['orbitals']) == part['orbitals_total'] >= len(part['orbitals'])
    again = headless_nbo.analyse(FORMAMIDE, out=tmp_path)  # never over a file
    assert again['file'] != found['file']


def test_pure_p_is_named_p_and_bonds_say_sigma_or_pi(tmp_path):
    # the owner (2026-12-14): a lone pair of O with 0.01 % s was named «sp11341»; BD(1) of C=O of formamide is the π
    # bond (by the occupancy, as NBO 7 numbers them: tests/spectrum/test_nlmo.MANUAL) — the answer says which is which
    import re

    found = headless_nbo.analyse(FORMAMIDE, out=tmp_path)
    orbitals = found['parts'][0]['orbitals']
    double = [o for o in orbitals if o['kind'] == 'BD' and {c['symbol'] for c in o['centers']} == {'C', 'O'}]
    assert [(o['label'].split()[0], o['bond']) for o in double] == [('BD(1)', 'π'), ('BD(2)', 'σ')]
    assert [c['hybrid'] for c in double[0]['centers']] == ['p', 'p']
    assert all(o['bond'] == 'σ' for o in orbitals if o['kind'] == 'BD' and 'H' in o['label'])
    for o in orbitals:
        for c in o['centers']:
            ratio = re.match(r'sp(\d+(?:\.\d+)?)', c['hybrid'] or '')
            assert c['s_percent'] >= 0.5 or c['hybrid'] in ('p', 'd'), (o['label'], c)
            assert ratio is None or float(ratio[1]) <= 200, (o['label'], c)
    strongest = found['parts'][0]['interactions'][0]
    star = next(o for o in orbitals if o['label'] == strongest['acceptor'])
    assert star['kind'] == 'BD*' and star['bond'] == 'π'  # n(N) → π*(C=O)


def test_printed_analysis_is_read_and_own_can_be_forced(tmp_path):
    copy = tmp_path / PRINTED.name
    shutil.copy(PRINTED, copy)
    found = headless_nbo.analyse(copy, threshold=5.0, resonance=True)
    assert found['source'] == 'output' and found['version'] and found['threshold_kcal_mol'] == 5.0
    assert Path(found['file']).parent == tmp_path / 'Анализ'
    part = found['parts'][0]
    assert part['interactions'] and all(i['e2_kcal_mol'] >= 5.0 for i in part['interactions'])
    assert 'note' in found['resonance'] and 'wiberg' not in found
    folder = tmp_path / 'calculation'  # the folder of a calculation: its wavefunction, «Анализ» inside it
    folder.mkdir()
    shutil.copy(FORMAMIDE, folder / FORMAMIDE.name)
    inside = headless_nbo.analyse(folder)
    assert inside['source'] == 'own' and Path(inside['file']).parent == folder / 'Анализ'
    with pytest.raises(ValueError, match='no NBO analysis'):
        headless_nbo.analyse(FORMAMIDE, source='output', out=tmp_path)
    with pytest.raises(ValueError, match='source'):
        headless_nbo.analyse(FORMAMIDE, source='nbo7', out=tmp_path)


def test_the_tool_of_the_server(tmp_path):
    import sys

    sys.path.insert(0, str(Path(__file__).parents[2] / 'tools'))
    import azimuth_mcp

    assert 'azimuth_nbo' in {t['name'] for t in azimuth_mcp.TOOLS}
    server = azimuth_mcp.Server(journal=None)
    found = server.call('azimuth_nbo', {'path': str(FORMAMIDE), 'out': str(tmp_path), 'top': 3, 'threshold': 1})
    assert found['source'] == 'own' and len(found['parts'][0]['interactions']) == 3
    assert found['threshold_kcal_mol'] == 1.0 and 'resonance' not in found
