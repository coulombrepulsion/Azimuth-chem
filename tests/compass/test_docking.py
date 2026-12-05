"""Docking with AutoDock Vina (modules/compass/chemistry/docking.py): the types, the PDBQT files, the poses back."""

import json
import os
import stat
import sys
from pathlib import Path

import pytest

from modules.compass.chemistry import docking as dk
from modules.compass.chemistry.formats import read_pdb
from modules.compass.chemistry.formats_smiles import from_smiles

DATA = Path(__file__).resolve().parents[1] / 'data' / 'protein'
# a fake Python of Vina: the task read, two poses written — the ligand as it is (−7.1) and shifted by 1 Å (−6.4)
FAKE = """#!{python}
import json, sys
task = json.loads(open(sys.argv[-1]).read())
lines = open(task['ligand']).read().splitlines()
out = []
for n, (energy, dx) in enumerate(((-7.1, 0.0), (-6.4, 1.0)), 1):
    out += ['MODEL %d' % n, 'REMARK VINA RESULT:    %.1f      0.000      0.000' % energy]
    for line in lines:
        if line.startswith(('ATOM', 'HETATM')):
            x = float(line[30:38]) + dx
            line = line[:30] + '%8.3f' % x + line[38:]
        out.append(line)
    out.append('ENDMDL')
open(task['out'], 'w').write('\\n'.join(out) + '\\n')
print('done')
"""


def fake_python(folder):
    path = folder / 'python'
    path.write_text(FAKE.format(python=sys.executable))
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def test_the_types_of_a_protein_and_its_pdbqt():
    m = read_pdb((DATA / '1ubq.pdb').read_text())
    text, kept = dk.receptor_pdbqt(m)
    lines = text.splitlines()
    assert len(lines) == len(kept) == 602  # 660 atoms less 58 waters
    kinds = {}
    for line in lines:
        kinds[line[77:79].strip()] = kinds.get(line[77:79].strip(), 0) + 1
        assert line[70:76] == '+0.000' and len(line) == 79
    assert kinds == {'C': 360, 'A': 18, 'N': 97, 'NA': 8, 'OA': 118, 'SA': 1}  # NA: the N end and 7 NZ of Lys
    named = {line[12:16].strip() + line[17:20]: line[77:79].strip() for line in lines}
    assert named['NMET'] == 'NA' and named['NZLYS'] == 'NA' and named['NGLN'] == 'N'  # the free N end, an amine
    assert named['CGPHE'] == 'A' and named['OD1ASP'] == 'OA' and named['SDMET'] == 'SA'


def test_the_torsion_tree_of_ibuprofen():
    lig = from_smiles('CC(C)Cc1ccc(cc1)C(C)C(=O)O')
    text, kept, torsions = dk.ligand_pdbqt(lig)
    assert torsions == 4 and len(kept) == 16  # 15 heavy atoms and the H of COOH
    rows = text.splitlines()
    assert rows[0] == 'ROOT' and rows[-1] == 'TORSDOF 4'
    assert sum(r.startswith('BRANCH') for r in rows) == sum(r.startswith('ENDBRANCH') for r in rows) == 4
    assert [r[77:79].strip() for r in rows if r.startswith('HETATM')].count('A') == 6
    assert [r[77:79].strip() for r in rows if r.startswith('HETATM')][-1] == 'HD'
    # every BRANCH names an atom written before it and the first atom after it
    serials = []
    for r in rows:
        if r.startswith('HETATM'):
            serials.append(int(r[6:11]))
        if r.startswith('BRANCH'):
            parent, child = map(int, r.split()[1:])
            assert parent in serials and child == len(serials) + 1


def test_rotatable_bonds():
    g = dk._graph(from_smiles('CC(=O)NCc1ccccc1'))  # an amide C–N stays: CH2–N and CH2–ring rotate
    assert len(dk.rotatable(g)) == 2


def test_the_box():
    centre, size = dk.box([(0, 0, 0), (4, 2, 0)], margin=5)
    assert centre == (2.0, 1.0, 0.0) and size == (14.0, 12.0, 12.0)
    with pytest.raises(ValueError):
        dk.box([])


@pytest.mark.skipif(os.name == 'nt', reason='the fake Python is a POSIX script')
def test_a_run_with_a_fake_vina(tmp_path):
    m = read_pdb((DATA / '1ubq.pdb').read_text())
    lig = from_smiles('CC(C)Cc1ccc(cc1)C(C)C(=O)O')
    found, receptor, ligand = dk.run(fake_python(tmp_path), m, lig, (30, 30, 15), (20, 20, 20))
    assert [e for e, _ in found] == [-7.1, -6.4]
    first, second = found[0][1], found[1][1]
    assert all(abs(a.x - b.x) < 2e-3 for a, b in zip(first.atoms, lig.atoms))
    # the second pose: every atom 1 Å along x — the non-polar H brought along with their carbons
    assert all(abs(b.x - a.x - 1.0) < 2e-3 and abs(b.y - a.y) < 2e-3 for a, b in zip(lig.atoms, second.atoms))
    assert receptor.count('\n') == 602 and 'TORSDOF 4' in ligand
