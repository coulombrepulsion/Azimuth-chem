"""«Выравнивать по UFF» and «Выравнивать по MMFF94 (RDKit)» of Compass (0.326.0): one of the two fields or neither,
kept in the settings; without a Python with RDKit the simple field tidies and it is said once."""

from tests.gui_support import *  # noqa: F401,F403


def test_one_field_or_neither(window, monkeypatch):
    uff, mmff = window.tidy_uff_action, window.tidy_mmff_action
    uff.setChecked(True)
    mmff.setChecked(True)
    assert mmff.isChecked() and not uff.isChecked()
    assert str(window.preferences.value('tidy_mmff')).lower() in ('true', '1')
    mmff.setChecked(False)
    assert not mmff.isChecked() and not uff.isChecked()  # neither: the simple field
    from modules.compass import workspace_building
    from modules.compass.chemistry import embed3d

    monkeypatch.setattr(embed3d, 'find_python', lambda settings=None: None)
    said = []
    monkeypatch.setattr(window, 'notify', lambda text, *a: said.append(text))
    window.tidy_live_action.setChecked(True)
    mmff.setChecked(True)
    window._mmff_live_said = False
    window.opening_tool.load_smiles('CC')
    said.clear()  # what the SMILES said
    before = window.molecule
    after = workspace_building.tidy_added(window, before, before)
    assert after is not None and len(said) == 1 and 'Python с RDKit не найден' in said[0]
    workspace_building.tidy_added(window, before, before)
    assert len(said) == 1  # said once
    mmff.setChecked(False)
