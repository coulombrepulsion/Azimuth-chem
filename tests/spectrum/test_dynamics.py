"""Molecular dynamics of water as the steps of its result (modules/spectrum/readers/dynamics.py): xtb 6.7.1 «--md»
(tests/data/xtb_md: the output, the first 40 frames of xtb.trj) and ORCA 6.0.1 B3LYP/def2-SVP «! MD», 20 steps of
0.5 fs (tests/data/orca_md: the output, trajectory.xyz, md-ener.csv). The numbers are those printed by the programs."""

from pathlib import Path

from azimuth.core import MD_TASK, Calculation, md_block, md_steps, orca_input, read_xyz
from modules.compass.chemistry.formats import xyz_trajectory
from modules.spectrum.readers.outputs import read_any

DATA = Path(__file__).resolve().parents[1] / 'data'


def read(folder, name):
    path = DATA / folder / name
    return read_any(path.read_text(encoding='utf-8'), str(path))


def test_the_frames_of_xtb():
    out = read('xtb_md', 'md_water_xtb.out')
    assert out.dynamics and len(out.steps) == 40 and out.normal_exit
    assert abs(out.steps[0].energy - -5.070373608369) < 1e-12 and abs(out.steps[1].energy - -5.070231366101) < 1e-12
    assert abs(out.steps[1].geometry.atoms[0].x - 0.01351128264782) < 1e-12
    assert 'optimization_unconverged' not in out.facts and 'optimization_unconfirmed' not in out.facts
    assert out.notes[0].startswith('Молекулярная динамика: 40 кадров') and '419 K' in out.notes[0]


def test_the_frames_and_the_temperature_of_orca():
    out = read('orca_md', 'md_water_orca.out')
    assert out.dynamics and len(out.steps) == 21 and out.normal_exit
    assert abs(out.steps[0].energy - -76.32104586) < 1e-9 and abs(out.steps[1].energy - -76.32097828) < 1e-9
    assert '10 фс' in out.notes[0]  # the time of the last frame, t=10.00 fs
    assert 'optimization_unconverged' not in out.facts
    # the same file opened in Compass: E_Pot read from the comment lines
    trajectory = xyz_trajectory((DATA / 'orca_md' / 'trajectory.xyz').read_text(encoding='utf-8'))
    assert len(trajectory.steps) == 21 and abs(trajectory.steps[1].energy - -76.32097828) < 1e-9


def test_the_input_of_the_run():
    # the %md block as ORCA 6.0.1 ran it (tests/data/orca_md/md_water_orca.inp): 20 steps of 0.5 fs at 300 K
    water = read_xyz('3\nw\nO 0 0 0.117\nH 0 0.757 -0.468\nH 0 -0.757 -0.468\n')
    calc = Calculation(task=MD_TASK, temperature=300.0, md_time=0.01, md_step=0.5)
    assert md_steps(calc) == (20, 1)
    block = md_block(calc)
    ran = (DATA / 'orca_md' / 'md_water_orca.inp').read_text(encoding='utf-8')
    for line in ('initvel 300_K', 'timestep 0.5_fs', 'thermostat CSVR 300_K timecon 10.0_fs',
                 'dump position stride 1 filename "trajectory.xyz"', 'run 20'):
        assert line in block and line in ran
    assert ' MD ' in orca_input(water, calc).split('\n')[1] + ' '
    assert md_steps(Calculation(task=MD_TASK, md_time=10.0, md_step=1.0)) == (10000, 5)  # at most 2000 frames
