"""Molecular dynamics in GROMACS: the settings, the parameter files (.mdp), the topology and the script of the chain.

§1 THEORY
    Classical molecular dynamics: Newton's equations for the atoms of a force field (bonds, angles, torsions, Lennard-
    Jones and Coulomb), integrated with a step dt (leap-frog «md»; 2 fs with the bonds to hydrogen held by LINCS).
    Periodic box; Coulomb by particle-mesh Ewald (PME), cut-offs 1.0 nm. The chain of a usual simulation (the GROMACS
    tutorial of J. Lemkul): the system made — a box of water (gmx solvate with the equilibrated box spc216.gro of
    three-site water: SPC/E, TIP3P) or a protein of a PDB file (0.320.0: «gmx pdb2gmx» gives its topology in the force
    field — the hydrogens of the file ignored and added again; «gmx editconf» a rhombic dodecahedron margin_nm around
    it; the water; «gmx genion» replaces waters by Na⁺ and Cl⁻ — the charge neutralised and salt of `salt` mol/L),
    or (0.321.0) an organic molecule of the tab in water: GAFF2 of AmberTools through acpype (antechamber types the
    atoms, sqm gives AM1-BCC charges — Jakalian, Jack, Bayly 2002; parmchk2 the missing parameters), with the water and
    ions of AMBER99SB-ILDN (GAFF is of the AMBER family), a cubic box margin_nm around it; minimisation of the energy
    (steepest descent with flexible water, until the largest force is below 1000 kJ/mol/nm); NVT — the temperature brought to T by the
    thermostat v-rescale (Bussi; τ 0.1 ps); NPT — the pressure brought to P by the barostat C-rescale (Bernetti, Bussi
    2020; τ 1 ps, compressibility of water 4.5e-5 bar⁻¹), the density settles; the production run, the frames written
    every frame_ps (XTC, precision 1000) and the energies every 0.1 ps. A protein is held at its place by the position
    restraints of pdb2gmx (posre.itp, «define = -DPOSRES», 1000 kJ/mol/nm²) during NVT and NPT only — the water settles
    around it first; its trajectory is centred on it (trjconv -center) and the RMSD of the backbone from the start of
    the production run is written (gmx rms → md_rmsd.xvg; a folded protein stays within about 0.1–0.2 nm). Water SPC/E at 300 K and 1 bar: density about
    0.997–1.00 g/cm³ (Berendsen et al. 1987 and later checks); TIP3P about 0.98–1.00.
§2 ALGORITHM
    Settings → files(settings) → {name: text}: the .mdp of each stage, topol.top, run.sh. run.sh (sh, set -e) runs the
    stages in order — each «gmx grompp» then «gmx mdrun -deffnm <stage> -nt <threads>» — and at the end «gmx energy»
    (Potential, Kinetic-En., Total-Energy, Temperature, Pressure, Density → md_energy.xvg) and «gmx trjconv -pbc mol»
    (the molecules whole across the box → md_whole.xtc, with md_whole.gro for the atoms). The answers that gmx asks on
    its input are given by printf. gmx solvate adds the number of waters to topol.top itself.
§4 SPECIFICATION
    Settings(system='water', water='spce', forcefield='oplsaa', box_nm=3.0, temperature=300.0, pressure=1.0,
    dt_fs=2.0, em_steps=5000, nvt_ps=20.0, npt_ps=20.0, md_ps=100.0, frame_ps=1.0, threads=4, structure='',
    margin_nm=1.0, salt=0.15, molecule_pdb='', charge=0); SYSTEMS ('water', 'protein': structure — the PDB file,
    'molecule': molecule_pdb — the text of a PDB of one molecule with its hydrogens, charge — its net charge);
    WATERS, FORCEFIELDS;
    validate(settings); mdp(stage, settings) -> text; topology(settings) -> text; script(settings, gmx='gmx') -> text;
    files(settings, gmx='gmx', acpype='acpype') -> {name: text} (a protein: protein.pdb and ions.mdp, no topol.top;
    a molecule: molecule.pdb, ions.mdp and topol.top of MOL.itp); script(settings, gmx, acpype);
    protein_text(path) -> the ATOM lines of a PDB file; steps_of(settings) -> number of steps of each stage; STAGES;
    stage_of(line) -> the stage that line of the output of run.sh starts (MARK), else None.
§7 TESTS tests/sextant/test_gromacs_inputs.py; a real run: tests/data/gromacs (GROMACS 2026.3).
§8' ROBUSTNESS
    ValueError: an unknown water, force field or system; a box smaller than twice the cut-off; a time step above 4 fs;
    stages of no length; a protein without its PDB file (or one that cannot be read, or holds no ATOM lines), a margin
    outside 0.7–3 nm, a salt outside 0–2 mol/L; a molecule without atoms or hydrogens, of a force field not of AMBER,
    a charge beyond ±10.
"""

from dataclasses import dataclass

STAGES = ('em', 'nvt', 'npt', 'md')
SYSTEMS = ('water', 'protein', 'molecule')
WATERS = {'spce': 'SPC/E', 'tip3p': 'TIP3P'}  # three-site waters: spc216.gro is their equilibrated box
FORCEFIELDS = {'oplsaa': 'OPLS-AA/L', 'amber99sb-ildn': 'AMBER99SB-ILDN', 'charmm27': 'CHARMM27'}
CUTOFF = 1.0  # nm, Coulomb and Lennard-Jones
WATER_COMPRESSIBILITY = 4.5e-5  # bar⁻¹


@dataclass(frozen=True)
class Settings:
    system: str = 'water'
    water: str = 'spce'
    forcefield: str = 'oplsaa'
    box_nm: float = 3.0
    temperature: float = 300.0  # K
    pressure: float = 1.0  # bar
    dt_fs: float = 2.0
    em_steps: int = 5000
    nvt_ps: float = 20.0
    npt_ps: float = 20.0
    md_ps: float = 100.0
    frame_ps: float = 1.0
    threads: int = 4
    structure: str = ''  # the PDB file of a protein
    margin_nm: float = 1.0  # protein — the edge of the box: at least this far from it
    salt: float = 0.15  # mol/L of NaCl, besides the ions that neutralise the protein
    molecule_pdb: str = ''  # molecule — the PDB text of it (residue MOL, with its hydrogens)
    charge: int = 0  # molecule — its net charge (for the AM1-BCC charges)


def validate(s):
    if s.system not in SYSTEMS:
        raise ValueError(f'система «{s.system}» пока не поддерживается')
    if s.water not in WATERS or s.forcefield not in FORCEFIELDS:
        raise ValueError('неизвестная модель воды или силовое поле')
    if s.box_nm < 2 * CUTOFF + 0.2:
        raise ValueError(f'ребро ящика должно быть не меньше {2 * CUTOFF + 0.2:g} нм (два радиуса обрезания)')
    if not 0.1 <= s.dt_fs <= 4.0:
        raise ValueError('шаг по времени — от 0,1 до 4 фс')
    if s.em_steps < 1 or min(s.nvt_ps, s.npt_ps, s.md_ps) <= 0 or s.frame_ps <= 0:
        raise ValueError('у каждого этапа должна быть длина')
    if s.temperature <= 0 or s.pressure <= 0 or s.threads < 1:
        raise ValueError('температура, давление и число потоков должны быть положительными')
    if s.system == 'protein':
        if not s.structure:
            raise ValueError('для белка нужен файл PDB')
        if not 0.7 <= s.margin_nm <= 3.0:
            raise ValueError('расстояние от белка до края ящика — от 0,7 до 3 нм')
        if not 0.0 <= s.salt <= 2.0:
            raise ValueError('концентрация соли — от 0 до 2 моль/л')
    if s.system == 'molecule':
        atoms = [line for line in s.molecule_pdb.splitlines() if line.startswith(('ATOM  ', 'HETATM'))]
        if not atoms:
            raise ValueError('у молекулы нет атомов')
        if not any(line[76:78].strip() == 'H' for line in atoms):
            raise ValueError('у молекулы нет атомов водорода — добавьте их (GAFF2 их не достраивает)')
        if not s.forcefield.startswith('amber'):
            raise ValueError('GAFF2 — из семейства AMBER: выберите силовое поле AMBER для воды и ионов')
        if abs(s.charge) > 10:
            raise ValueError('заряд молекулы — от −10 до +10')
        if not 0.7 <= s.margin_nm <= 3.0:
            raise ValueError('расстояние от молекулы до края ящика — от 0,7 до 3 нм')
        if not 0.0 <= s.salt <= 2.0:
            raise ValueError('концентрация соли — от 0 до 2 моль/л')
    return s


def protein_text(path):
    """The lines of a PDB file that pdb2gmx is given: ATOM (and TER, END) — no HETATM: ligands, water and ions of the
    crystal are not in a force field of proteins."""
    from pathlib import Path

    try:
        text = Path(path).read_text(encoding='utf-8', errors='replace')
    except OSError as exc:
        raise ValueError(f'файл PDB не читается: {exc}') from None
    kept = [line for line in text.splitlines() if line.startswith(('ATOM  ', 'TER'))]
    if not any(line.startswith('ATOM  ') for line in kept):
        raise ValueError('в файле PDB нет строк ATOM — это не белок')
    return '\n'.join(kept + ['END']) + '\n'


def steps_of(s):
    dt = s.dt_fs / 1000.0  # ps
    return {'em': int(s.em_steps), 'nvt': max(1, round(s.nvt_ps / dt)), 'npt': max(1, round(s.npt_ps / dt)),
            'md': max(1, round(s.md_ps / dt))}


def mdp(stage, s):
    """The parameter file of a stage (§1)."""
    common = [
        'cutoff-scheme = Verlet', 'nstlist = 10', 'pbc = xyz', 'coulombtype = PME', f'rcoulomb = {CUTOFF}',
        f'rvdw = {CUTOFF}', 'DispCorr = EnerPres',
    ]
    n = steps_of(s)[stage]
    if stage == 'em':
        # flexible water while minimising: SETTLE of rigid water fails on the first long steps of steepest descent
        # («One or more water molecules can not be settled», GROMACS 2026.3, a box of SPC/E)
        return '\n'.join(['; minimisation of the energy', 'define = -DFLEXIBLE', 'integrator = steep',
                          'emtol = 1000.0', 'emstep = 0.01', f'nsteps = {n}', *common]) + '\n'
    dt = s.dt_fs / 1000.0
    every = max(1, round(s.frame_ps / dt)) if stage == 'md' else max(1, round(1.0 / dt))
    energy = max(1, round(0.1 / dt))
    lines = [f'; {"NVT" if stage == "nvt" else "NPT" if stage == "npt" else "production run"}', 'integrator = md',
             f'dt = {dt:g}', f'nsteps = {n}', f'nstxout-compressed = {every}', 'compressed-x-precision = 1000',
             f'nstenergy = {energy}', f'nstlog = {every}', *common, 'constraints = h-bonds',
             'constraint-algorithm = lincs', 'tcoupl = V-rescale', 'tc-grps = System', 'tau-t = 0.1',
             f'ref-t = {s.temperature:g}']
    if s.system == 'protein' and stage in ('nvt', 'npt'):
        lines.insert(1, 'define = -DPOSRES')  # the protein held while the water settles (§1)
        if stage == 'npt':
            lines.append('refcoord-scaling = com')  # the restraints follow the box scaled by the barostat
    if stage == 'nvt':
        lines += ['pcoupl = no', 'gen-vel = yes', f'gen-temp = {s.temperature:g}', 'gen-seed = -1',
                  'continuation = no']
    else:
        lines += ['pcoupl = C-rescale', 'pcoupltype = isotropic', 'tau-p = 1.0', f'ref-p = {s.pressure:g}',
                  f'compressibility = {WATER_COMPRESSIBILITY:g}', 'gen-vel = no', 'continuation = yes']
    return '\n'.join(lines) + '\n'


def topology(s):
    """topol.top of a box of water; [ molecules ] gets «SOL n» from gmx solvate (and «NA n», «CL n» from genion)."""
    if s.system == 'molecule':  # the types and parameters of GAFF2 (MOL.itp of acpype) after the force field
        return (f'; a molecule (GAFF2, acpype) in {WATERS[s.water]} water, force field {FORCEFIELDS[s.forcefield]} '
                '(Azimuth)\n'
                f'#include "{s.forcefield}.ff/forcefield.itp"\n#include "MOL.itp"\n'
                '#ifdef POSRES\n#include "posre_MOL.itp"\n#endif\n'
                f'#include "{s.forcefield}.ff/{s.water}.itp"\n#include "{s.forcefield}.ff/ions.itp"\n\n'
                '[ system ]\nmolecule in water\n\n[ molecules ]\nMOL 1\n')
    return (f'; a box of {WATERS[s.water]} water, force field {FORCEFIELDS[s.forcefield]} (Azimuth)\n'
            f'#include "{s.forcefield}.ff/forcefield.itp"\n#include "{s.forcefield}.ff/{s.water}.itp"\n\n'
            '[ system ]\nwater\n\n[ molecules ]\n')


MARK = '[azimuth]'  # run.sh says each stage it starts: «[azimuth] em» … «[azimuth] analysis», «[azimuth] done»
ENERGY_TERMS = ('Potential', 'Kinetic-En.', 'Total-Energy', 'Temperature', 'Pressure', 'Density')


def script(s, gmx='gmx', acpype='acpype'):
    """run.sh of the chain (§2)."""
    import shlex
    from pathlib import PurePath

    g = shlex.quote(str(gmx))
    box = f'{s.box_nm:g}'
    lines = ['#!/bin/sh', 'set -e', f'# Azimuth: GROMACS, {WATERS[s.water]} in {FORCEFIELDS[s.forcefield]}']
    protein = s.system == 'protein'
    if s.system == 'molecule':
        a = shlex.quote(str(acpype))
        if PurePath(str(acpype)).parent.name == 'bin':  # a prefix of conda: its AmberTools and their data
            prefix = PurePath(str(acpype)).parent.parent
            lines += [f'PATH={shlex.quote(str(prefix / "bin"))}:"$PATH"; export PATH',
                      f'AMBERHOME={shlex.quote(str(prefix))}; export AMBERHOME']
        lines += ["echo '[azimuth] parameters'",
                  f'{a} -i molecule.pdb -b MOL -c bcc -a gaff2 -n {int(s.charge)} -o gmx',
                  'cp MOL.acpype/MOL_GMX.itp MOL.itp', 'cp MOL.acpype/posre_MOL.itp posre_MOL.itp',
                  f'{g} editconf -f MOL.acpype/MOL_GMX.gro -o boxed.gro -c -d {s.margin_nm:g} -bt cubic',
                  f'{g} solvate -cp boxed.gro -cs spc216.gro -o solvated.gro -p topol.top',
                  f'{g} grompp -f ions.mdp -c solvated.gro -p topol.top -o ions.tpr -maxwarn 1',
                  f"printf 'SOL\\n' | {g} genion -s ions.tpr -o system.gro -p topol.top -pname NA -nname CL "
                  f'-neutral -conc {s.salt:g}']
    elif protein:
        lines += [f'{g} pdb2gmx -f protein.pdb -o processed.gro -p topol.top -ff {s.forcefield} -water {s.water} -ignh',
                  f'{g} editconf -f processed.gro -o boxed.gro -c -d {s.margin_nm:g} -bt dodecahedron',
                  f'{g} solvate -cp boxed.gro -cs spc216.gro -o solvated.gro -p topol.top',
                  f'{g} grompp -f ions.mdp -c solvated.gro -p topol.top -o ions.tpr -maxwarn 1',
                  f"printf 'SOL\\n' | {g} genion -s ions.tpr -o system.gro -p topol.top -pname NA -nname CL "
                  f'-neutral -conc {s.salt:g}']
    else:
        lines.append(f'{g} solvate -cs spc216.gro -box {box} {box} {box} -o system.gro -p topol.top')
    previous = 'system.gro'
    for stage in STAGES:
        lines.append(f"echo '{MARK} {stage}'")
        checkpoint = f' -t {stage_before(stage)}.cpt' if stage in ('npt', 'md') else ''
        lines.append(f'{g} grompp -f {stage}.mdp -c {previous} -r {previous} -p topol.top -o {stage}.tpr'
                     f'{checkpoint} -maxwarn 1')
        lines.append(f'{g} mdrun -deffnm {stage} -nt {int(s.threads)}')
        previous = f'{stage}.gro'
    terms = '\\n'.join(ENERGY_TERMS) + '\\n\\n'
    lines.append(f"echo '{MARK} analysis'")
    lines.append(f"printf '{terms}' | {g} energy -f md.edr -o md_energy.xvg")
    if s.system == 'molecule':  # centred on the molecule
        lines.append(f"printf 'MOL\\nSystem\\n' | {g} trjconv -s md.tpr -f md.xtc -o md_whole.xtc -pbc mol -center")
        lines.append(f"printf 'MOL\\nSystem\\n' | {g} trjconv -s md.tpr -f md.gro -o md_whole.gro -pbc mol -center")
    elif protein:  # centred on the protein; the RMSD of its backbone
        lines.append(f"printf 'Protein\\nSystem\\n' | {g} trjconv -s md.tpr -f md.xtc -o md_whole.xtc -pbc mol -center")
        lines.append(f"printf 'Protein\\nSystem\\n' | {g} trjconv -s md.tpr -f md.gro -o md_whole.gro -pbc mol -center")
        lines.append(f"printf 'Backbone\\nBackbone\\n' | {g} rms -s md.tpr -f md_whole.xtc -o md_rmsd.xvg -tu ps")
    else:
        lines.append(f"printf 'System\\n' | {g} trjconv -s md.tpr -f md.xtc -o md_whole.xtc -pbc mol")
        lines.append(f"printf 'System\\n' | {g} trjconv -s md.tpr -f md.gro -o md_whole.gro -pbc mol")
    lines.append(f"echo '{MARK} done'")
    return '\n'.join(lines) + '\n'


def stage_of(line):
    """The stage a line of the output of run.sh starts («[azimuth] nvt» → 'nvt'), else None."""
    line = (line or '').strip()
    if not line.startswith(MARK + ' '):
        return None
    stage = line[len(MARK) + 1:].strip()
    return stage if stage in ('parameters',) + STAGES + ('analysis', 'done') else None


def stage_before(stage):
    return STAGES[STAGES.index(stage) - 1]


def files(s, gmx='gmx', acpype='acpype'):
    validate(s)
    out = {f'{stage}.mdp': mdp(stage, s) for stage in STAGES}
    if s.system == 'protein':  # topol.top is written by pdb2gmx; ions.mdp — the run file genion reads the atoms of
        out['protein.pdb'] = protein_text(s.structure)
        out['ions.mdp'] = mdp('em', s)
    else:
        out['topol.top'] = topology(s)
    if s.system == 'molecule':
        out['molecule.pdb'] = s.molecule_pdb
        out['ions.mdp'] = mdp('em', s)
    out['run.sh'] = script(s, gmx, acpype)
    return out
