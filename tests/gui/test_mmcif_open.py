"""Opening a PDBx/mmCIF file in Compass (0.346.0): a .cif with Cartesian atoms is a structure with its residues and
chains, an ensemble of models the steps of a result; a .cif of a crystal still goes to «Кристалл»."""

from pathlib import Path

from tests.compass.test_mmcif import SMALL
from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers

DATA = Path(__file__).resolve().parents[1] / 'data'


def test_a_protein_of_the_pdb_as_mmcif(window, app, tmp_path):
    window.confirm_replace = lambda: True
    path = DATA / 'nucleic' / '1BNA.cif'
    assert window.opening_tool.file_kind(str(path)) == 'mmcif'
    assert window.opening_tool.file_kind(str(tmp_path / 'x.mmcif')) == 'mmcif'
    crystal = tmp_path / 'nacl.cif'
    crystal.write_text('data_NaCl\n_cell_length_a 5.64\nloop_\n_atom_site_label\n_atom_site_fract_x\n'
                       '_atom_site_fract_y\n_atom_site_fract_z\nNa1 0 0 0\n', encoding='utf-8')
    assert window.opening_tool.file_kind(str(crystal)) == 'cif'
    window.dirty = False
    window.opening_tool.open_path(str(path))
    molecule = window.molecule
    assert molecule.residues and {r.chain for r in molecule.residues if r and not r.hetero} == {'A', 'B'}
    assert sum(1 for a in molecule.atoms if a.symbol == 'P') == 22  # the phosphates of the two strands
    ensemble = tmp_path / 'nmr.cif'
    ensemble.write_text(SMALL, encoding='utf-8')
    window.opening_tool.open_path(str(ensemble))
    assert window.browsing and window.drawer.table.rowCount() == 2
    window.trajectory_tool.set_trajectory_open(False)
    for d in window.all_documents():
        d.dirty = False
    window.dirty = False
