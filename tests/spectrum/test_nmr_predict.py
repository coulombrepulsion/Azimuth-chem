"""¹³C and ¹H shifts by increments (modules/compass/chemistry/nmr_predict.py) against the shifts in CDCl3 of Fulmer et
al. (2010) — tests/data/nmr/fulmer.json."""

import json
from pathlib import Path

import pytest

from modules.compass.chemistry import nmr_predict as npr
from modules.compass.chemistry.names import smiles_graph

DATA = json.loads((Path(__file__).resolve().parents[1] / 'data' / 'nmr' / 'fulmer.json').read_text(encoding='utf-8'))


def _of(smiles):
    symbols, bonds, orders = smiles_graph(smiles)
    return npr.predict(symbols, bonds, orders), bonds


def _errors():
    """{(element, how): [|error|]} over the table; the H of a carbon averaged."""
    out = {}
    for m in DATA['molecules']:
        p, bonds = _of(m['smiles'])
        on = {}
        for i, j in bonds:
            on.setdefault(i, []).append(j)
            on.setdefault(j, []).append(i)
        for element, rows in (('C', m['c']), ('H', m['h'])):
            for atoms, measured in rows:
                if element == 'C':
                    found = [p.carbon[a] for a in atoms]
                else:
                    found = [p.hydrogen[h] for a in atoms for h in on[a] if h in p.hydrogen]
                value = sum(f.value for f in found) / len(found)
                out.setdefault((element, found[0].how), []).append((abs(value - measured), m['name']))
    return out


def test_the_errors_against_fulmer():
    errors = _errors()
    mean = {k: sum(e for e, _ in v) / len(v) for k, v in errors.items()}
    # by the increments: 81 carbons within 1.9 ppm on average, 67 groups of H within 0.10 ppm (0.338.0 → 0.339.0)
    assert len(errors[('C', 'table')]) >= 80 and mean[('C', 'table')] < 2.0
    assert max(e for e, _ in errors[('C', 'table')]) < 9.0
    assert len(errors[('H', 'table')]) >= 65 and mean[('H', 'table')] < 0.12
    assert max(e for e, _ in errors[('H', 'table')]) < 0.5
    assert mean[('C', 'class')] < 1.5  # the typical values of C=O and C≡N (not an independent check: see §1)
    rough = {name for _, name in errors[('C', 'rough')]}
    assert {'carbon tetrachloride', 'chloroform', 'dichloromethane', 'dimethyl sulfoxide'} <= rough


def test_toluene_and_benzaldehyde():
    p, _ = _of('Cc1ccccc1')
    assert [round(p.carbon[k].value, 2) for k in range(5)] == [19.8, 137.27, 129.07, 128.27, 125.47]
    p, _ = _of('O=Cc1ccccc1')
    assert p.carbon[1] == npr.Shift(192.0, 'class') and round(p.carbon[5].value, 2) == 134.37
    assert p.hydrogen[8] == npr.Shift(10.0, 'class')  # the H of CHO, conjugated


def test_the_cis_and_trans_h_of_propylene_in_3d():
    from modules.compass.chemistry.formats_smiles import from_smiles

    m = from_smiles('CC=C')
    p = npr.of_molecule(m)
    terminal = next(k for k, a in enumerate(m.atoms) if a.symbol == 'C' and len(
        [h for h in range(len(m.atoms)) if m.atoms[h].symbol == 'H' and
         sum((x - y) ** 2 for x, y in zip(m.atoms[h].position, a.position)) < 1.3 ** 2]) == 2)
    near = [h for h in range(len(m.atoms)) if m.atoms[h].symbol == 'H' and
            sum((x - y) ** 2 for x, y in zip(m.atoms[h].position, m.atoms[terminal].position)) < 1.3 ** 2]
    methyl = next(k for k, a in enumerate(m.atoms) if a.symbol == 'C' and k != terminal and len(
        [h for h in range(len(m.atoms)) if m.atoms[h].symbol == 'H' and
         sum((x - y) ** 2 for x, y in zip(m.atoms[h].position, a.position)) < 1.3 ** 2]) == 3)
    distance = {h: sum((x - y) ** 2 for x, y in zip(m.atoms[h].position, m.atoms[methyl].position)) for h in near}
    cis = min(near, key=distance.get)  # the H nearer the methyl is cis to it
    assert p.hydrogen[cis].value == pytest.approx(5.25 - 0.22)
    assert p.hydrogen[max(near, key=distance.get)].value == pytest.approx(5.25 - 0.28)


def test_lines_for_the_comparison_and_the_report():
    from modules.spectrum.analysis.nmr_compare import parse

    p, _ = _of('CCO')
    carbon = parse(npr.lines(p, 'C'))
    assert [(m.atoms, m.delta) for m in carbon] == [((2,), 55.8), ((1,), 16.9)]
    hydrogen = parse(npr.lines(p, 'H'))
    assert [len(m.atoms) for m in hydrogen] == [2, 3]
    report = npr.text(p)
    assert 'C2' in report and '55.8' in report and 'по инкрементам' in report
    assert npr.csv_text(p).splitlines()[0] == 'atom,element,shift_ppm,method'
