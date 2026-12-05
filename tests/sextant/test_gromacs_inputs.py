"""The files of a GROMACS run of Azimuth (modules/sextant/gromacs_inputs.py).

Oracles: the parameters of the GROMACS manual («Molecular dynamics parameters (.mdp options)») written out by hand for
the default settings — 2 fs, 20 ps of NVT and NPT, 100 ps of MD (10 000, 10 000, 50 000 steps), frames every ps (500
steps); the chain of the tutorial of J. Lemkul (grompp → mdrun for each stage, the checkpoint of the stage before for
NPT and MD). The chain itself ran with GROMACS 2026.3 (tests/data/gromacs/NOTICE.md).
"""

import pytest

from modules.sextant import gromacs_inputs as gi


def test_the_stages_of_the_default_run():
    s = gi.Settings()
    assert gi.steps_of(s) == {'em': 5000, 'nvt': 10000, 'npt': 10000, 'md': 50000}
    em = gi.mdp('em', s)
    assert 'integrator = steep' in em and 'define = -DFLEXIBLE' in em and 'emtol = 1000.0' in em
    nvt = gi.mdp('nvt', s).splitlines()
    for line in ('integrator = md', 'dt = 0.002', 'nsteps = 10000', 'tcoupl = V-rescale', 'ref-t = 300',
                 'pcoupl = no', 'gen-vel = yes', 'continuation = no', 'coulombtype = PME', 'rcoulomb = 1.0',
                 'constraints = h-bonds'):
        assert line in nvt
    md = gi.mdp('md', s).splitlines()
    for line in ('nsteps = 50000', 'nstxout-compressed = 500', 'nstenergy = 50', 'pcoupl = C-rescale',
                 'ref-p = 1', 'compressibility = 4.5e-05', 'gen-vel = no', 'continuation = yes'):
        assert line in md


def test_the_chain_of_run_sh():
    text = gi.script(gi.Settings(threads=7), '/opt/gromacs/bin/gmx')
    lines = text.splitlines()
    assert lines[:2] == ['#!/bin/sh', 'set -e']
    assert '/opt/gromacs/bin/gmx solvate -cs spc216.gro -box 3 3 3 -o system.gro -p topol.top' in lines
    assert ('/opt/gromacs/bin/gmx grompp -f npt.mdp -c nvt.gro -r nvt.gro -p topol.top -o npt.tpr -t nvt.cpt '
            '-maxwarn 1') in lines
    assert '/opt/gromacs/bin/gmx mdrun -deffnm md -nt 7' in lines
    said = [line[len("echo '"):-1] for line in lines if line.startswith("echo '")]  # what run.sh prints
    stages = [gi.stage_of(line) for line in said]
    assert stages == ['em', 'nvt', 'npt', 'md', 'analysis', 'done']
    assert gi.stage_of('[azimuth] somewhere') is None and gi.stage_of('step 10') is None
    assert "-o md_whole.xtc -pbc mol" in text and 'gmx energy -f md.edr -o md_energy.xvg' in text
    assert "'/opt/my gmx/gmx' solvate" in gi.script(gi.Settings(), '/opt/my gmx/gmx')  # a path with a space quoted


def test_the_topology_and_the_files():
    files = gi.files(gi.Settings(water='tip3p', forcefield='amber99sb-ildn'))
    assert sorted(files) == ['em.mdp', 'md.mdp', 'npt.mdp', 'nvt.mdp', 'run.sh', 'topol.top']
    assert '#include "amber99sb-ildn.ff/forcefield.itp"\n#include "amber99sb-ildn.ff/tip3p.itp"' in files['topol.top']
    assert files['topol.top'].endswith('[ molecules ]\n')  # «SOL n» is added by gmx solvate


@pytest.mark.parametrize('change', [dict(water='tip4p'), dict(forcefield='gromos'), dict(system='protein'),
                                    dict(box_nm=2.0), dict(dt_fs=5.0), dict(md_ps=0.0), dict(temperature=0.0),
                                    dict(threads=0)])
def test_wrong_settings_are_refused(change):
    from dataclasses import replace

    with pytest.raises(ValueError):
        gi.files(replace(gi.Settings(), **change))
