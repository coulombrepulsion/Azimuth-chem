"""PDBx/mmCIF — formats.read_mmcif, mmcif_models, mmcif_model_count, is_mmcif (0.346.0).

Oracles: tests/data/protein/1crn.cif and tests/data/nucleic/1BNA.cif — the _atom_site of the PDB files beside them
written in the layout of the wwPDB (label_* and auth_* of their own: the waters of 1BNA are label_asym_id C and D,
auth_asym_id A and B; label_seq_id «.» for HETATM; the primed names of DNA in double quotes): the same atoms,
coordinates, residues and chains as read_pdb gives for the PDB file. A model ensemble and alternative positions
written by hand: two models of a three-atom fragment (the second moved by 1 Å), an atom with altloc A and B (A kept).
"""

from pathlib import Path

import pytest

from modules.compass.chemistry import formats

DATA = Path(__file__).resolve().parents[1] / 'data'

SMALL = '''data_TEST
_entry.id TEST
loop_
_atom_site.group_PDB
_atom_site.id
_atom_site.type_symbol
_atom_site.label_atom_id
_atom_site.label_alt_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_seq_id
_atom_site.pdbx_PDB_ins_code
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
_atom_site.auth_seq_id
_atom_site.auth_asym_id
_atom_site.pdbx_PDB_model_num
ATOM 1 N N . GLY A 1 ? 0.000 0.000 0.000 10 X 1
ATOM 2 C CA A GLY A 1 ? 1.450 0.000 0.000 10 X 1
ATOM 3 C CA B GLY A 1 ? 1.450 0.500 0.000 10 X 1
ATOM 4 C C . GLY A 1 A 2.000 1.400 0.000 11 X 1
ATOM 5 N N . GLY A 1 ? 1.000 0.000 0.000 10 X 2
ATOM 6 C CA . GLY A 1 ? 2.450 0.000 0.000 10 X 2
ATOM 7 C C . GLY A 1 A 3.000 1.400 0.000 11 X 2
#
'''


@pytest.mark.parametrize('cif,pdb', [('protein/1crn.cif', 'protein/1crn.pdb'), ('nucleic/1BNA.cif', 'nucleic/1BNA.pdb')])
def test_mmcif_reads_as_the_pdb_file_of_the_same_entry(cif, pdb):
    text = (DATA / cif).read_text(encoding='utf-8')
    assert formats.is_mmcif(text) and formats.mmcif_model_count(text) == 1
    molecule = formats.read_mmcif(text)
    same = formats.read_pdb((DATA / pdb).read_text(encoding='utf-8'))
    assert [a.symbol for a in molecule.atoms] == [a.symbol for a in same.atoms]
    assert [a.position for a in molecule.atoms] == [a.position for a in same.atoms]
    fields = lambda m: [(r.name, r.residue, r.chain, r.number, r.hetero) for r in m.residues]  # noqa: E731
    assert fields(molecule) == fields(same)
    assert molecule.title.startswith(Path(cif).stem.upper())


def test_the_chains_of_dna_are_those_of_the_authors():
    molecule = formats.read_mmcif((DATA / 'nucleic' / '1BNA.cif').read_text(encoding='utf-8'))
    chains = {}
    for r in molecule.residues:
        chains.setdefault((r.chain, r.hetero), set()).add(r.number)
    assert set(chains) == {('A', False), ('B', False), ('A', True), ('B', True)}  # waters: auth A, B (label C, D)
    assert chains[('A', False)] == set(range(1, 13)) and chains[('B', False)] == set(range(13, 25))


def test_models_and_alternative_positions():
    assert formats.is_mmcif(SMALL) and formats.mmcif_model_count(SMALL) == 2
    first, second = formats.mmcif_models(SMALL)
    assert len(first.atoms) == len(second.atoms) == 3  # CA of altloc B left out
    assert first.atoms[1].position == (1.45, 0.0, 0.0)
    assert second.atoms[0].x - first.atoms[0].x == pytest.approx(1.0)
    assert first.residues[2].insertion == 'A' and first.residues[2].number == 11 and first.residues[0].chain == 'X'
    assert first.residues[0].residue == 'GLY' and first.title == 'TEST'
    trajectory = formats.mmcif_trajectory(SMALL)
    assert len(trajectory.steps) == 2


def test_a_crystal_is_not_mmcif():
    text = (DATA.parent.parent / 'examples' / '10-crystals' / 'NaCl_rock_salt.cif')
    if text.is_file():
        assert not formats.is_mmcif(text.read_text(encoding='utf-8'))
    with pytest.raises(ValueError, match='Cartn_x'):
        formats.read_mmcif('data_X\n_cell.length_a 5.0\n')
