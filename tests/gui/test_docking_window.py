"""«Расчёт → Докинг (AutoDock Vina)…» (modules/compass/actions/docking_window.py) with a fake Python of Vina."""

import os

import pytest

from tests.compass.test_docking import fake_python
from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers

pytestmark = pytest.mark.skipif(os.name == 'nt', reason='the fake Python is a POSIX script')


def test_redocking_a_ligand_of_the_pdb(window, app, tmp_path):
    from azimuth.core import Atom, AtomInfo, Molecule
    from modules.compass.actions import docking_window as dw
    from modules.compass.chemistry.formats_smiles import from_smiles
    from tests.compass.test_protein_align import ubiquitin

    protein = ubiquitin()
    drug = from_smiles('CC(C)Cc1ccc(cc1)C(C)C(=O)O')
    near = protein.atoms[100].position
    drug_atoms = tuple(Atom(a.symbol, a.x + near[0] + 6, a.y + near[1], a.z + near[2]) for a in drug.atoms)
    named = tuple(protein.residues) + tuple(AtomInfo(f'{a.symbol}{k}', 'IBP', 'A', 201, '', True)
                                            for k, a in enumerate(drug_atoms))
    window.load_molecule(Molecule('1UBQ', protein.atoms + drug_atoms, None, named))
    window.new_document('ligand', from_smiles('c1ccccc1O'))
    window.switch_document(0)
    tool = window.docking_tool
    shown = tool.open_window()
    shown.python = fake_python(tmp_path)
    shown.refresh()
    assert shown.receptor.count() == 1 and shown.start_button.isEnabled()
    texts = [shown.ligand.itemText(k) for k in range(shown.ligand.count())]
    assert texts == ['из PDB: IBP A201', 'вкладка «ligand»']
    assert shown.area.itemText(0) == 'вокруг IBP A201 из PDB'
    found = shown.start()
    assert [e for e, _ in found] == [-7.1, -6.4]
    assert shown.table.item(0, 2).text() == '0.00' and shown.table.item(1, 2).text() == '1.00'  # RMSD to the crystal
    before = len(window.documents)
    frames = tool.show_poses(*shown.chosen[:2], shown.found, 'IBP')
    assert len(window.documents) == before + 1 and len(frames) == 2
    assert len(window.molecule.atoms) == 602 + len(drug_atoms)  # no water, the crystal ligand replaced by the pose
    assert window.molecule.residues[-1].residue == 'LIG'
    shown.close()
    assert dw.groups(protein) == []  # ubiquitin itself has no ligand
