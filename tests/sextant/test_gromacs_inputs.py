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


def test_a_protein(tmp_path):
    # the chain of the tutorial of J. Lemkul (lysozyme in water): pdb2gmx → editconf → solvate → genion, the protein
    # restrained in NVT and NPT, centred in its trajectory, the RMSD of its backbone
    pdb = tmp_path / 'p.pdb'
    pdb.write_text('HEADER x\nATOM      1  N   GLY A   1       1.000   2.000   3.000  1.00  0.00           N\n'
                   'HETATM    2  O   HOH A 101       0.000   0.000   0.000  1.00  0.00           O\nTER\nEND\n')
    s = gi.Settings(system='protein', structure=str(pdb), forcefield='amber99sb-ildn', water='tip3p', margin_nm=1.2,
                    salt=0.15)
    files = gi.files(s, 'gmx')
    assert sorted(files) == ['em.mdp', 'ions.mdp', 'md.mdp', 'npt.mdp', 'nvt.mdp', 'protein.pdb', 'run.sh']
    assert files['protein.pdb'] == 'ATOM      1  N   GLY A   1       1.000   2.000   3.000  1.00  0.00           N\nTER\nEND\n'
    lines = files['run.sh'].splitlines()
    for line in ('gmx pdb2gmx -f protein.pdb -o processed.gro -p topol.top -ff amber99sb-ildn -water tip3p -ignh',
                 'gmx editconf -f processed.gro -o boxed.gro -c -d 1.2 -bt dodecahedron',
                 'gmx solvate -cp boxed.gro -cs spc216.gro -o solvated.gro -p topol.top',
                 "printf 'SOL\\n' | gmx genion -s ions.tpr -o system.gro -p topol.top -pname NA -nname CL -neutral "
                 '-conc 0.15',
                 "printf 'Protein\\nSystem\\n' | gmx trjconv -s md.tpr -f md.xtc -o md_whole.xtc -pbc mol -center",
                 "printf 'Backbone\\nBackbone\\n' | gmx rms -s md.tpr -f md_whole.xtc -o md_rmsd.xvg -tu ps"):
        assert line in lines
    assert lines.index('gmx editconf -f processed.gro -o boxed.gro -c -d 1.2 -bt dodecahedron') < lines.index(
        "echo '[azimuth] em'")
    assert 'define = -DPOSRES' in files['nvt.mdp'] and 'define = -DPOSRES' in files['npt.mdp']
    assert 'refcoord-scaling = com' in files['npt.mdp'] and 'POSRES' not in files['md.mdp']
    assert 'POSRES' not in gi.files(gi.Settings())['nvt.mdp']  # water: nothing to hold
    (tmp_path / 'ligand.pdb').write_text('HETATM    1  C   LIG A   1       0.0   0.0   0.0\n')
    from dataclasses import replace

    for change, said in ((dict(structure=''), 'нужен файл PDB'), (dict(structure=str(tmp_path / 'ligand.pdb')), 'нет строк ATOM'),
                         (dict(structure=str(tmp_path / 'missing.pdb')), 'не читается'), (dict(margin_nm=0.5), 'края ящика'),
                         (dict(salt=3.0), 'соли')):
        with pytest.raises(ValueError, match=said):
            gi.files(replace(s, **change))


ETHANOL_PDB = ''.join(
    f'HETATM{k:5d} {name:<4} MOL A   1    {x:8.3f}{y:8.3f}{z:8.3f}  1.00  0.00          {name[0]:>2}\n'
    for k, (name, x, y, z) in enumerate((('C1', -1.169, -0.401, 0.0), ('C2', 0.0, 0.568, 0.0), ('O3', 1.209, -0.187, 0.0),
                                         ('H4', -2.113, 0.149, 0.0)), 1)) + 'END\n'


def test_a_molecule_with_gaff2(tmp_path):
    # acpype -c bcc -a gaff2 (its manual), its MOL_GMX.itp after the AMBER force field and before the water and ions;
    # PATH and AMBERHOME of the prefix of conda the acpype is in
    s = gi.Settings(system='molecule', molecule_pdb=ETHANOL_PDB, forcefield='amber99sb-ildn', water='tip3p',
                    charge=-1, margin_nm=1.2, salt=0.0)
    files = gi.files(s, 'gmx', '/opt/azimuth/.tools/acpype/bin/acpype')
    assert sorted(files) == ['em.mdp', 'ions.mdp', 'md.mdp', 'molecule.pdb', 'npt.mdp', 'nvt.mdp', 'run.sh',
                             'topol.top']
    assert files['molecule.pdb'] == ETHANOL_PDB
    top = files['topol.top']
    order = [top.index(x) for x in ('amber99sb-ildn.ff/forcefield.itp', '"MOL.itp"', 'posre_MOL.itp',
                                    'amber99sb-ildn.ff/tip3p.itp', 'amber99sb-ildn.ff/ions.itp', 'MOL 1')]
    assert order == sorted(order)
    lines = files['run.sh'].splitlines()
    for line in ("PATH=/opt/azimuth/.tools/acpype/bin:\"$PATH\"; export PATH",
                 'AMBERHOME=/opt/azimuth/.tools/acpype; export AMBERHOME',
                 '/opt/azimuth/.tools/acpype/bin/acpype -i molecule.pdb -b MOL -c bcc -a gaff2 -n -1 -o gmx',
                 'gmx editconf -f MOL.acpype/MOL_GMX.gro -o boxed.gro -c -d 1.2 -bt cubic',
                 "printf 'MOL\\nSystem\\n' | gmx trjconv -s md.tpr -f md.xtc -o md_whole.xtc -pbc mol -center"):
        assert line in lines
    assert gi.stage_of('[azimuth] parameters') == 'parameters'
    assert 'POSRES' not in files['nvt.mdp']
    assert 'AMBERHOME' not in gi.script(s, 'gmx', 'acpype')  # acpype of PATH: its own environment
    from dataclasses import replace

    for change, said in ((dict(molecule_pdb=''), 'нет атомов'),
                         (dict(molecule_pdb=ETHANOL_PDB.replace('  H\n', '  C\n')), 'нет атомов водорода'),
                         (dict(forcefield='oplsaa'), 'AMBER'), (dict(charge=11), 'заряд')):
        with pytest.raises(ValueError, match=said):
            gi.files(replace(s, **change))


@pytest.mark.parametrize('change', [dict(water='tip4p'), dict(forcefield='gromos'), dict(system='membrane'),
                                    dict(box_nm=2.0), dict(dt_fs=5.0), dict(md_ps=0.0), dict(temperature=0.0),
                                    dict(threads=0)])
def test_wrong_settings_are_refused(change):
    from dataclasses import replace

    with pytest.raises(ValueError):
        gi.files(replace(gi.Settings(), **change))
