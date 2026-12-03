"""The model as a POV-Ray scene (modules/compass/view/povray.py). Oracles counted by hand: two atoms and one bond are
two spheres and two half-cylinders meeting in the middle; a turn of 90° about y (the view puts x along z, towards the
eye) puts the atom at x = 1 at POV-Ray z = −1 (POV-Ray is left-handed); the camera takes the atoms with their radii."""

import re

from modules.compass.view import povray


def test_two_atoms_and_a_bond():
    atoms = [('O', (0.0, 0.0, 0.0)), ('H', (1.0, 0.0, 0.0))]
    text = povray.scene(atoms, [(0, 1)], {'O': '#ff0000', 'H': '#ffffff'}, [0.24, 0.17], lambda p: p)
    assert text.count('sphere {') == 2 and text.count('cylinder {') == 2
    assert 'sphere { <0.00000, 0.00000, -0.00000>, 0.2400 pigment { rgb <1.0000, 0.0000, 0.0000> }' in text
    assert text.count('<0.50000, 0.00000, -0.00000>') == 2  # both halves end in the middle
    assert 'orthographic' in text and 'background { rgb <1.0000, 1.0000, 1.0000> }' in text


def test_the_turn_the_centre_and_the_frame():
    turn = lambda p: (-p[2], p[1], p[0])  # noqa: E731 — x goes towards the eye
    atoms = [('C', (1.0, 0.0, 0.0)), ('C', (3.0, 0.0, 0.0))]
    text = povray.scene(atoms, [], {}, [0.5, 0.5], turn, centre=(2.0, 0.0, 0.0), background=None, size=(800, 400))
    assert 'sphere { <-0.00000, 0.00000, 1.00000>' in text and 'sphere { <-0.00000, 0.00000, -1.00000>' in text
    up = float(re.search(r'up <0, ([\d.]+), 0>', text).group(1))
    right = float(re.search(r'right <([\d.]+), 0, 0>', text).group(1))
    assert abs(right / up - 2.0) < 1e-6 and up >= 2 * 0.5  # the proportions of the picture, the atoms inside
    assert 'rgbt <1, 1, 1, 1>' in text and '+UA' in text


def test_the_cell_in_the_inks_of_the_model():
    cell = [((0, 0, 0), (5, 0, 0)), ((0, 0, 0), (0, 5, 0)), ((0, 0, 0), (0, 0, 5)), ((5, 0, 0), (5, 5, 0))]
    text = povray.scene([('Na', (0.0, 0.0, 0.0))], [], {}, [0.3], lambda p: p, cell=cell)
    assert text.count('cylinder {') == 4 and 'rgb <0.8392, 0.3294, 0.3294>' in text  # a in red
