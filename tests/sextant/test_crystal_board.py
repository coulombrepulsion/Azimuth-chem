"""The sign of the left panel for a calculation of a crystal in Sextant (modules/sextant/crystal_mode.tell_board).
The owner, 2026-12-03: «при расчете кристала и переходе в другой раздел не появляется в левой панели значка
секстанта». The oracle: the board of the long work (azimuth/activities.py) — shown while away, with its end."""

from types import SimpleNamespace

from azimuth.activities import Board
from modules.sextant.crystal_mode import CrystalModeTool


def tool(here):
    from azimuth.window_port import WindowPort

    # through the port of the tool, as in the window: a name not in its PORT was refused there and the sign never came
    window = SimpleNamespace(activities=Board(), sextant_shown=lambda: here[0])
    return SimpleNamespace(w=WindowPort(window, CrystalModeTool.PORT), BOARD_KEY=CrystalModeTool.BOARD_KEY)


def panel(done=True):
    result = SimpleNamespace(done=done, error='')
    return SimpleNamespace(program='qe', name='NaCl', result=result, job=SimpleNamespace(stopped=False))


def test_the_calculation_of_a_crystal_shows_its_sign_away_from_sextant():
    here = [True]
    t, p = tool(here), panel()
    tell = lambda event: CrystalModeTool.tell_board(t, event, p)  # noqa: E731
    tell('start')
    board = t.w.activities
    assert board.shown() == [] and board.running()  # in Sextant: the card shows it
    here[0] = False
    tell('progress')
    shown = board.shown()
    assert len(shown) == 1 and shown[0].title == 'Quantum ESPRESSO · NaCl' and shown[0].section == 'sextant'
    tell('end')
    assert board.shown()[0].state == 'done'  # the end stays until it is opened


def test_a_calculation_that_ends_in_sextant_leaves_no_sign():
    here = [False]
    t, p = tool(here), panel(done=False)
    CrystalModeTool.tell_board(t, 'start', p)
    here[0] = True
    CrystalModeTool.tell_board(t, 'end', p)
    assert t.w.activities.get(CrystalModeTool.BOARD_KEY) is None
