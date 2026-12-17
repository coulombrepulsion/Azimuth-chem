"""The input files of ORCA (moved from azimuth/core.py, 0.316.1 — the split of large files): orca_input and its blocks
— the intrinsic reaction coordinate (irc_block), the nudged elastic band (neb_block), GFN2-xTB through ORCA
(orca_xtb_input), molecular dynamics (md_steps, md_block), two layers QM/QM2 (qm_layers, qm_block), COSMO-RS
(orca_cosmors_input), the coordinate lines with isotopes (coordinate_lines), the NMR couplings (nmr_couplings_block)
and the hyperfine couplings (hyperfine_block).
The names stay importable from azimuth.core (its module __getattr__), where Calculation and the tables are.
"""

import re

from azimuth.core import (  # noqa: F401 — the tables of the calculation stay in core
    calculation_title,
    CAS_METHODS,
    DISPERSIONS,
    EXCITED_OPT_TASK,
    GUESS_FILE,
    IRC_TASK,
    isotope_masses,
    MD_FRAMES,
    MD_TASK,
    NBO_HERE_MARK,
    NEB_TASK,
    orca_bases,
    program_names,
    QM_TASKS,
    scan_plan,
    scan_plan2,
    SCAN_TASK,
    SOLVENTS,
    TASKS,
    task_keywords,
    custom_extras,
    TDDFT_TASK,
    TDDFT_TASKS,
    validate_constraints,
    WAVEFUNCTION,
    XTB_ORCA,
    XTB_ORCA_TASKS,
    Z,
)
from azimuth.i18n import tr


def irc_block(c):
    """%irc of ORCA: both directions from the transition state, the Hessian computed at the start (numerically for the
    correlated wave-function methods and with «Численные частоты»), MaxIter — steps in each direction (the limit of cycles)."""
    hessian = 'calc_numfreq' if c.num_freq or c.method in WAVEFUNCTION and c.method != 'HF' else 'calc_anfreq'
    rows = '  Direction both\n' + f'  InitHess {hessian}\n'
    rows += f'  MaxIter {c.max_cycles}\n' if c.max_cycles else ''
    return '%irc\n' + rows + 'end\n'


def neb_block(molecule, end, images, guess=None):
    """%neb of ORCA: the product in end.xyz (the same atoms in the same order), the number of images; guess — a
    structure near the saddle (guess.xyz), through which ORCA lays the first path (NEB_TS_XYZFile; 0.378.0: without it
    the path between linear HCN and HNC goes through the atoms — ORCA 6.0.1 stopped, artifacts of 2026-12-15)."""
    if end is None:
        raise ValueError(tr('Для пути реакции задайте конечную структуру: Компас → «Правка → Путь между структурами…».'))
    if [a.symbol for a in end.atoms] != [a.symbol for a in molecule.atoms]:
        raise ValueError(tr('Конечная структура пути — другие атомы или другой порядок; постройте путь заново.'))
    if type(images) is not int or not 1 <= images <= 50:
        raise ValueError(tr('Промежуточных структур — от 1 до 50.'))
    if guess is not None and [a.symbol for a in guess.atoms] != [a.symbol for a in molecule.atoms]:
        raise ValueError(tr('Конечная структура пути — другие атомы или другой порядок; постройте путь заново.'))
    middle = '  neb_ts_xyzfile "guess.xyz"\n' if guess is not None else ''
    return f'%neb\n  neb_end_xyzfile "end.xyz"\n{middle}  nimages {images}\nend\n'


META_GGA = frozenset(('TPSS', 'r2SCAN', 'TPSSh', 'M06-2X'))  # meta-GGA and meta-hybrid functionals


def orca_xtb_input(molecule, c, constraints, neb_end, neb_images, neb_guess=None):
    """«! XTB2 …»: GFN2-xTB of the program xtb driven by ORCA — no basis set, no RI, no grid; the solvent is ALPB
    of xtb. ORCA 6.0.1 ran «! XTB2 NEB-CI» with XTBEXE set (tests/data/orca601/xtb_neb_hcn)."""
    if c.task not in XTB_ORCA_TASKS:
        raise ValueError(tr('GFN2-xTB в ORCA здесь — для энергии, оптимизации, частот, переходного состояния, пути '
                            'реакции (NEB-CI) и молекулярной динамики: остальное считайте функционалом DFT.'))
    if c.element_basis.strip() or c.relativistic or getattr(c, 'hyperfine', False):
        raise ValueError(tr('С GFN2-xTB свои базисы элементов, релятивистский гамильтониан и сверхтонкое '
                            'взаимодействие не сочетаются — уберите их.'))
    if c.solvent and SOLVENTS[c.solvent][3] is None:
        raise ValueError(tr(f'Для растворителя «{SOLVENTS[c.solvent][0]}» в модели ALPB метода GFN2-xTB нет '
                            'параметров — выберите другой растворитель или газовую фазу.'))
    task = TASKS[c.task]
    optimizing = 'Opt' in task
    saddle = c.is_ts and optimizing
    if saddle:  # 0.378.0: the saddle point by ORCA's optimizer on the gradients of xtb
        task = task.replace('Opt', 'OptTS', 1)
    # xtb gives ORCA energies and gradients only: the Hessian is numerical (ORCA 6.0.1 stops at «! XTB2 Freq» —
    # «analytic frequencies are not available»; tests/data/orca601/xtb_ts_hcn ran with NumFreq)
    task = re.sub(r'\bFreq\b', 'NumFreq', task)
    solvent = f'ALPB({SOLVENTS[c.solvent][3]})' if c.solvent else ''
    keywords = ' '.join(filter(None, ('XTB2', task, 'TightOpt' if optimizing and c.opt_conv == 'tight' else '', solvent)))
    rows = ''
    if optimizing:
        fixed = validate_constraints(constraints, len(molecule.atoms))
        if fixed:
            rows += '  Constraints\n' + ''.join(f'    {{ {kind} {" ".join(map(str, atoms))} C }}\n' for kind, atoms in fixed) + '  end\n'
        if c.max_cycles:
            rows += f'  MaxIter {c.max_cycles}\n'
        if c.calc_hessian or saddle:  # the mode to follow uphill is taken from a computed Hessian
            rows += '  Calc_Hess true\n  NumHess true\n'
    blocks = '%geom\n' + rows + 'end\n' if rows else ''
    if 'Freq' in task and c.thermo_changed():
        blocks += f'%freq\n  Temp {c.temperature:g}\n  Pressure {c.pressure:g}\nend\n'
    if c.task == NEB_TASK:
        blocks += neb_block(molecule, neb_end, neb_images, neb_guess)
    if c.task == MD_TASK:
        blocks += md_block(c)
    if c.extra.strip():
        blocks += c.extra.strip() + '\n'
    return (
        f'# {calculation_title(molecule, c)}\n! {keywords}\n'
        f'%pal nprocs {c.cores} end\n%maxcore {c.memory_mb}\n' + (blocks and '\n' + blocks) + '\n'
        f'* xyz {c.charge} {c.multiplicity}\n' + coordinate_lines(molecule, c) + '\n*\n'
    )


def md_steps(c):
    """(the number of steps, the stride of the frames written) of a molecular dynamics run of c."""
    steps = max(1, round(c.md_time * 1000 / c.md_step))
    return steps, max(1, -(-steps // MD_FRAMES))


def md_block(c):
    """The %md block of ORCA (its manual, «Ab initio Molecular Dynamics»; ORCA 6.0.1 ran it on water,
    tests/data/orca_md): velocities of the temperature, the step, the CSVR thermostat of that temperature (10 fs), the
    positions every stride steps into trajectory.xyz (E_Pot on its comment lines), the steps."""
    steps, stride = md_steps(c)
    return (f'%md\n  initvel {c.temperature:g}_K\n  timestep {c.md_step:g}_fs\n'
            f'  thermostat CSVR {c.temperature:g}_K timecon 10.0_fs\n'
            f'  dump position stride {stride} filename "trajectory.xyz"\n  run {steps}\nend\n')


def qm_layers(molecule, c):
    """The 0-based atoms of the high level of ORCA QM/QM2 (c.qm_atoms), checked: some atoms but not all, a task of
    QM_TASKS, an electron count of the high level that its multiplicity allows; () when there are no layers."""
    from azimuth import atom_labels

    if not c.qm_atoms.strip():
        return ()
    if c.task not in QM_TASKS:
        raise ValueError(tr('QM/QM2 — для энергии, оптимизации и частот; задача «{}» — без слоёв.').format(tr(c.task)))
    if c.method == XTB_ORCA:
        raise ValueError(tr('QM/QM2: высокий уровень — метод с базисом (DFT, HF), не GFN2-xTB.'))
    symbols = [a.symbol for a in molecule.atoms]
    chosen = [n - 1 for n in atom_labels.parse(c.qm_atoms, len(symbols), symbols)]
    if not chosen or len(chosen) == len(symbols):
        raise ValueError(tr('QM/QM2: в высоком уровне должны быть одни атомы, а в низком — другие.'))
    electrons = sum(Z[symbols[i]] for i in chosen) - c.qm_charge
    if electrons < 0 or (electrons + c.qm_mult - 1) % 2:
        raise ValueError(tr('QM/QM2: у высокого уровня {} электронов — мультиплетность {} невозможна; проверьте его '
                            'заряд.').format(electrons, c.qm_mult))
    return tuple(chosen)


def qm_block(chosen, c):
    """%qmmm of ORCA: QMAtoms {0:4 7} (0-based ranges), the charge and multiplicity of the whole system."""
    parts, start = [], None
    for k, i in enumerate(chosen):
        if start is None:
            start = i
        if k + 1 == len(chosen) or chosen[k + 1] != i + 1:
            parts.append(f'{start}:{i}' if i > start else str(i))
            start = None
    return (f'%qmmm\n  QMAtoms {{{" ".join(parts)}}} end\n  Charge_Total {c.charge}\n  Mult_Total {c.multiplicity}\n'
            'end\n')


def orca_input(molecule, calculation, constraints=(), neb_end=None, neb_images=8, neb_guess=None):
    calculation.validate(molecule)
    c = calculation
    if c.solvent and c.solvent_model == 'cosmors':
        return orca_cosmors_input(molecule, c)
    if c.method == XTB_ORCA:
        return orca_xtb_input(molecule, c, constraints, neb_end, neb_images, neb_guess)
    if getattr(c, 'pre_basis', '') and c.pre_basis != c.basis:
        return orca_two_stage(molecule, c, constraints, neb_end, neb_images, neb_guess)
    beyond = sorted({a.symbol for a in molecule.atoms if Z.get(a.symbol, 0) > 94}, key=Z.get)
    if beyond and c.dispersion.startswith('D3'):
        # ORCA 6.0.1 stops at once — «No D3 parameters available for elements with Z > 94» (AmF₃, 2026-12-17); D4 of
        # the same ORCA ran it (DFTD4 3.4.0)
        raise ValueError(tr('У поправки D3 нет параметров для элементов тяжелее плутония ({}) — выберите D4 или '
                            'расчёт без дисперсии.').format(', '.join(beyond)))
    if c.task == EXCITED_OPT_TASK and c.method in META_GGA:
        # ORCA 6.0.1 stops at once — «Meta-GGA functionals can only be used in combination with the
        # excited-state gradient if the functional is defined via the %method block» (the user's run, TPSSh)
        raise ValueError(tr(f'ORCA не считает градиенты возбуждённых состояний с мета-GGA функционалом {c.method} — '
                            'для «Оптимизации возбуждённого состояния» возьмите CAM-B3LYP, PBE0 или B3LYP.'))
    solvent = f'CPCM({SOLVENTS[c.solvent][1]})' if c.solvent else ''
    method, _ = program_names('orca', c)
    if c.method == 'CASSCF':  # the %casscf block alone; «NEVPT2» stays a keyword
        method = ''
    if c.task == EXCITED_OPT_TASK and method == 'B3LYP' and c.dispersion in ('', 'D3BJ'):
        # ORCA 6.1.1 has no native third derivative of B88 exchange for the TD-DFT gradient (code 55);
        # its LibXC B3LYP is the same functional (VWN5) — formaldehyde S1, 7 cycles each: ORCA 6.0.1 native −114.218015,
        # LibXC −114.218016, ORCA 6.1.1 LibXC −114.218020 hartree; with D3BJ ORCA 6.0.1 took the B3LYP parameters
        # (s8 1.9889, a1 0.3981, a2 4.4211). D3(0) and D4 under the LibXC name were not run: those keep «B3LYP».
        method = 'LibXC(B3LYP)'
    # the RI-MP2 part of a double hybrid and the pair approximations of DLPNO need an auxiliary basis
    aux = 'AutoAux' if c.method in ('B2PLYP', 'DLPNO-CCSD(T)') or c.auto_aux else ''
    # the recontracted basis, and the SARC/J fitting basis of DKH- and ZORA-def2; SARC for the heavy
    # atoms; the own basis sets of elements
    basis, fitting, heavy = orca_bases(c, molecule)
    fitting = '' if aux == 'AutoAux' or c.no_ri else fitting
    task = task_keywords(c)
    optimizing = 'Opt' in task
    if c.is_ts and optimizing:  # 0.48.0; or the task «Переходное состояние + частоты»
        task = task.replace('Opt', 'OptTS', 1)
    if (c.num_freq or c.raman) and 'Freq' in task:  # 0.73.0; ORCA 6.0.1 prints Raman only with NumFreq
        task = re.sub(r'\bFreq\b', 'NumFreq', task)
    scf = {'normal': 'NormalSCF', 'tight': 'TightSCF', 'verytight': 'VeryTightSCF'}[c.scf]
    more = [
        'TightOpt' if optimizing and c.opt_conv == 'tight' else '',
        'DefGrid3' if c.grid == 'fine' and c.method not in WAVEFUNCTION else '',
        'NoRI' if c.no_ri else '',
        # RIJCOSX asked for (it is ORCA's default for hybrid DFT anyway); a basis outside def2 gets the universal
        # Coulomb-fitting basis def2/J (a def2 basis gets it from ORCA by itself)
        'RIJCOSX' if c.rijcosx and not c.no_ri else '',
        'def2/J' if c.rijcosx and not c.no_ri and not c.basis.lower().startswith('def2') and aux != 'AutoAux' else '',
        fitting,
        'NBO' if c.population == 'nbo' else '',
        c.relativistic,  # DKH, ZORA, X2C
        c.slow_conv,
        'UseSym' if getattr(c, 'use_symmetry', False) else '',  # the orbitals labelled by their representations
    ]
    # the orbitals of an earlier calculation as the start, or another start of the SCF (practicum 9 of the course)
    more.append('MORead' if c.guess else c.scf_guess)
    couplings = c.couplings and task == 'NMR'
    hyperfine = getattr(c, 'hyperfine', False) and c.task == 'Энергия'  # a property of a single point, as «polar»
    if hyperfine and c.multiplicity == 1 and not c.broken_sym:
        raise ValueError(tr('Сверхтонкое взаимодействие — для открытой оболочки: у синглета нет спиновой плотности. '
                            'Задайте мультиплетность радикала или снимите галочку.'))
    if couplings:  # the form verified on ORCA 6.0.1 (tests/data/nmr_j) — %eprnmr after the geometry, no «NMR»
        task = ''
    layers = qm_layers(molecule, c)
    if layers:
        more.append(f'QM/{c.qm2_method}')
    keywords = ' '.join(filter(None, (method, DISPERSIONS[c.dispersion], basis, aux, task, scf, solvent, *more)))
    # frozen atoms and internal coordinates, only for an optimization; MaxIter, Calc_Hess
    rows = ''
    if c.task == SCAN_TASK:  # the scanned coordinate in Scan, the others stay constraints
        second = scan_plan2(molecule, c, constraints)  # a two-dimensional scan, verified on ORCA 6.0.1
        kind, atoms, start, end, steps, constraints = scan_plan(molecule, c, constraints)
        lines = ''
        for kind, atoms, start, end, steps in ((kind, atoms, start, end, steps),) + ((second,) if second else ()):
            digits = 4 if kind == 'B' else 2
            lines += f'    {kind} {" ".join(map(str, atoms))} = {start:.{digits}f}, {end:.{digits}f}, {steps}\n'
        rows += '  Scan\n' + lines + '  end\n'
    if optimizing:
        fixed = validate_constraints(constraints, len(molecule.atoms))
        if fixed:
            rows += '  Constraints\n' + ''.join(f'    {{ {kind} {" ".join(map(str, atoms))} C }}\n' for kind, atoms in fixed) + '  end\n'
        if c.max_cycles:
            rows += f'  MaxIter {c.max_cycles}\n'
        if c.calc_hessian or c.is_ts:
            rows += '  Calc_Hess true\n'
    blocks = '%geom\n' + rows + 'end\n' if rows else ''
    blocks += heavy
    extras = custom_extras(c)  # «Своя» (0.353.0): its TD-DFT spectrum, polarizability, stability
    spectrum = c.task == TDDFT_TASK or 'tddft' in extras
    if c.task in TDDFT_TASKS or spectrum:  # 0.37.0; TDA or not, triplets, the root of an excited-state optimization
        rows = f'  nroots {c.states}\n'
        rows += {'tda': '  tda true\n', 'full': '  tda false\n'}.get(c.tddft_mode, '')
        rows += '  triplets true\n' if c.triplets else ''
        rows += f'  iroot {c.root}\n' if c.task == EXCITED_OPT_TASK else ''
        rows += '  DoNTO true\n' if c.nto and spectrum else ''  # NTOStates empty — every state
        blocks += '%tddft\n' + rows + 'end\n'
    output = ('  Print[P_Hirshfeld] 1\n' if c.population == 'hirshfeld' else '') + (
        '  Print[P_MOs] 1\n  Print[P_Basis] 2\n' if c.orbitals else ''
    )
    if output:
        blocks += '%output\n' + output + 'end\n'
    if 'Freq' in task and c.thermo_changed():
        blocks += f'%freq\n  Temp {c.temperature:g}\n  Pressure {c.pressure:g}\nend\n'
    if c.raman and 'Freq' in task or c.polar and c.task == 'Энергия' or 'polar' in extras:  # the polarizability (and its derivatives)
        blocks += '%elprop\n  Polar 1\nend\n'
    if c.task == NEB_TASK:
        blocks += neb_block(molecule, neb_end, neb_images, neb_guess)
    if c.task == IRC_TASK:
        blocks += irc_block(c)
    if c.task == MD_TASK:
        blocks += md_block(c)
    if c.solvent and c.solvent_model == 'smd':  # SMD on the CPCM cavity, the same solvent name
        blocks += f'%cpcm\n  smd true\n  SMDsolvent "{SOLVENTS[c.solvent][1]}"\nend\n'
    if c.method in CAS_METHODS:  # the active space; the multiplicity of the state is that of the calculation
        blocks += f'%casscf\n  nel {c.cas_electrons}\n  norb {c.cas_orbitals}\n  mult {c.multiplicity}\nend\n'
    if c.broken_sym:  # the high-spin state first, then the spins of N electrons turned (ORCA switches to UHF/UKS)
        blocks += f'%scf\n  BrokenSym {c.broken_sym}\nend\n'
    if c.stability and c.task == 'Энергия' or 'stability' in extras:  # the SCF solution checked (and followed) for instabilities
        blocks += '%scf\n  STABPerform true\nend\n'
    if c.guess:  # the copy in the job folder (runner.prepare)
        blocks += f'%moinp "{GUESS_FILE}"\n'
    if layers:  # verified on ORCA 6.0.1: * xyz is the high level, Charge_Total the whole (tests/data/orca_qmqm2)
        blocks += qm_block(layers, c)
    if c.extra.strip():  # as written by the user
        blocks += c.extra.strip() + '\n'
    charge, mult = (c.qm_charge, c.qm_mult) if layers else (c.charge, c.multiplicity)
    return (
        f'# {calculation_title(molecule, c)}\n! {keywords}\n'
        + (f'# {NBO_HERE_MARK} (the natural bond orbitals computed by Azimuth from the orbitals)\n'
           if c.population == 'nbo_azimuth' else '') +
        f'%pal nprocs {c.cores} end\n%maxcore {c.memory_mb}\n' + (blocks and '\n' + blocks) + '\n'
        f'* xyz {charge} {mult}\n' + coordinate_lines(molecule, c) + '\n*\n'
    ) + (nmr_couplings_block(molecule) if couplings else '') + (hyperfine_block(molecule) if hyperfine else '')


PRE_BASE = 'pre-basis'  # the files of the first stage of orca_two_stage


def orca_two_stage(molecule, c, constraints=(), neb_end=None, neb_images=8, neb_guess=None):
    """Two jobs in one input (0.386.0; the owner, 2026-12-17: «двухступенчатый режим „сначала малый базис, потом
    большой“. Сейчас трудные SCF идут по 4–9 часов»): a single point in c.pre_basis — the same method, charge and
    multiplicity, from the orbitals of c.guess when given — its files named PRE_BASE; then, after «$new_job», the
    calculation itself with MORead of PRE_BASE.gbw (ORCA projects the orbitals onto the larger basis) and its files
    named as those of a one-job input (%base: else ORCA would call them <name>_job2). ORCA 6.0.1 ran it
    (tests/data/orca601/two_stage)."""
    from dataclasses import replace

    from azimuth.core import file_base

    first = orca_input(molecule, replace(c, pre_basis='', basis=c.pre_basis, task='Энергия', element_basis='',
                                         orbitals=False, polar=False, hyperfine=False, stability=False))
    second = orca_input(molecule, replace(c, pre_basis='', guess=PRE_BASE + '.gbw'), constraints, neb_end, neb_images,
                        neb_guess)
    second = second.replace(f'%moinp "{GUESS_FILE}"', f'%moinp "{PRE_BASE}.gbw"')
    named = lambda text, base: re.sub(r'^(%maxcore .*)$', lambda m: f'{m[1]}\n%base "{base}"', text, count=1, flags=re.M)
    return (named(first, PRE_BASE).rstrip('\n') + '\n\n$new_job\n'
            + named(second, file_base(molecule, c, 'orca')))


def orca_cosmors_input(molecule, c):
    """«! COSMORS(solvent)» of ORCA 6 alone: its BP86/def2-TZVPD single points of the solute (gas, CPCM) and of the
    solvent, the surfaces <name>.solute.orcacosmo, <name>.solvent.orcacosmo and the job <name>.json for openCOSMORS
    (ORCA 6.0.1, artifacts of 2026-12-04: acetic acid, water). The method and basis of the form are not used."""
    return (f'# {calculation_title(molecule, c)}\n! COSMORS({SOLVENTS[c.solvent][1]})\n'
            f'%pal nprocs {c.cores} end\n%maxcore {c.memory_mb}\n\n'
            f'* xyz {c.charge} {c.multiplicity}\n' + coordinate_lines(molecule, c) + '\n*\n')


def coordinate_lines(molecule, c=None):
    """The lines of the coordinates of an ORCA input; an atom with an isotope gets «M = mass»."""
    masses = isotope_masses(getattr(c, 'isotopes', ''), molecule)
    lines = molecule.xyz().splitlines()[2:]
    return '\n'.join(line + (f'  M = {masses[k]:.6f}' if k in masses else '') for k, line in enumerate(lines))


def nmr_couplings_block(molecule):
    """σ and every J of the H, C, F and P of the molecule (ORCA wants the block after the coordinates)."""
    present = [e for e in ('H', 'C', 'F', 'P') if any(a.symbol == e for a in molecule.atoms)]
    return '%eprnmr\n' + ''.join(f'  Nuclei = all {e} {{ shift, ssall }}\n' for e in present) + 'end\n'


def hyperfine_block(molecule):
    """The isotropic hyperfine coupling constant A_iso of every nucleus of the molecule (ORCA wants the block after
    the coordinates; ORCA 6.0.1 ran it on the H atom — tests/data/orca601/hyperfine_h)."""
    present = list(dict.fromkeys(a.symbol for a in molecule.atoms))
    return '%eprnmr\n' + ''.join(f'  Nuclei = all {e} {{ aiso }}\n' for e in present) + 'end\n'
