"""«Инструменты → Скрипты Python» of Compass (modules/compass/actions/script_actions.py): the folder made with its
example, the menu listing the scripts, a script run on the structure of the tab — the example moves the centre of
mass of water (O 15.999, H 1.008) to the origin; a script returning a text or a Molecule; errors said, not raised.
"""

from pathlib import Path

import pytest

from tests.gui_support import *  # noqa: F401,F403


def test_scripts_of_the_user(window, tmp_path, monkeypatch):
    from modules.compass.actions import script_actions

    tool = window.script_tool
    monkeypatch.setattr(tool, 'folder', lambda: tmp_path / 'Scripts')
    found = tool.scripts()
    assert [p.name for p in found] == [script_actions.EXAMPLE_NAME]  # made the first time, with its example
    assert tool.tip(found[0]).startswith('Центр масс — в начало координат')
    texts = tool.menu() and tool.fill()
    assert texts[0] == Path(script_actions.EXAMPLE_NAME).stem and texts[-1] == 'Открыть папку скриптов'
    window.opening_tool.load_smiles('O')
    window.dirty = False
    done, said = tool.run(found[0])
    assert done and 'теперь в начале координат' in said
    atoms = window.molecule.atoms
    masses = {'O': 15.999, 'H': 1.008}
    total = sum(masses[a.symbol] for a in atoms)
    for k in 'xyz':
        assert sum(masses[a.symbol] * getattr(a, k) for a in atoms) / total == pytest.approx(0.0, abs=1e-3)
    # a text returned and the selected atoms; a Molecule returned is shown
    (tmp_path / 'Scripts' / 'count.py').write_text(
        'def run(azimuth):\n    return f"{len(azimuth.molecule.atoms)} атома, выделено {len(azimuth.selected)}"\n',
        encoding='utf-8')
    window.viewer.set_selection([0])
    assert tool.run(tmp_path / 'Scripts' / 'count.py') == (True, '3 атома, выделено 1')
    (tmp_path / 'Scripts' / 'neon.py').write_text(
        'from azimuth.core import Atom, Molecule\n\n\ndef run(azimuth):\n    azimuth.message("неон")\n'
        '    return Molecule("Ne", (Atom("Ne", 0.0, 0.0, 0.0),))\n', encoding='utf-8')
    assert tool.run(tmp_path / 'Scripts' / 'neon.py') == (True, 'неон')
    assert [a.symbol for a in window.molecule.atoms] == ['Ne']
    # errors: no run, an exception, a syntax error — said, the structure kept
    for name, text, said in (('empty.py', 'x = 1\n', 'нет функции run'),
                             ('broken.py', 'def run(azimuth):\n    return 1 / 0\n', 'ZeroDivisionError'),
                             ('syntax.py', 'def run(:\n', 'SyntaxError')):
        (tmp_path / 'Scripts' / name).write_text(text, encoding='utf-8')
        done, message = tool.run(tmp_path / 'Scripts' / name)
        assert not done and said in message
    assert [a.symbol for a in window.molecule.atoms] == ['Ne']
    errors = []
    monkeypatch.setattr(window, 'error', lambda exc: errors.append(str(exc)))
    assert tool.run_and_say(tmp_path / 'Scripts' / 'broken.py') is False and 'ZeroDivisionError' in errors[0]
    assert '_hidden.py' not in [p.name for p in tool.scripts()]
