"""The job of GPAW Sextant writes (0.366.0): a Python script (ASE + GPAW) run by the Python of its prefix.

§1 THEORY
    GPAW (DTU and others; GPL) — DFT with the projector augmented-wave method (PAW): the valence electrons on a real-space
    grid (FD), in plane waves (PW) or in atomic orbitals (LCAO, the dzp basis of GPAW), the cores frozen in the PAW
    datasets of gpaw-data. Here — a molecule in a box of vacuum (VACUUM Å on every side); in PW the box is periodic.
    The functionals are those of its datasets (LDA, PBE, RPBE, revPBE; on the owner's machine, gpaw 26.11.0 from
    conda-forge, 2026-12-07: BLYP and PBEsol have no datasets, TPSS fails in LCAO, B3LYP in LCAO gives a wrong energy);
    PBE0 — in PW only. The energy is the total one: GPAW reports it relative to the isolated reference atoms, the script
    adds calc.get_reference_energy() back.
§2 ALGORITHM
    validate: GPAW_TASKS; the methods and «bases» (modes) of GPAW_METHODS, GPAW_BASES (core_bases); no solvent, no
    dispersion (its build has no DFT-D3/D4), no TD-DFT here; constraints — fixed atoms (FixAtoms) and bond lengths
    (FixBondLengths). gpaw_script: SETTINGS and ATOMS (Å) at its top; the records «@@AZIMUTH {json}» of the PySCF script
    (start, geometry, step, optimized, energy, charges — Hirshfeld, by a legacy GPAW single point, dipole, frequencies,
    error, done): the optimization by ASE BFGS (fmax 0.05 eV/Å, «tight» 0.01), the frequencies by ASE Infrared (central
    differences of 0.01 Å; IR from the dipole, km/mol = 42.2561 × (D/Å)²/amu) — in PW (periodic: no dipole) by
    Vibrations without IR. The positions are reported as given (the shift of centring taken off). symmetry 'off' (the
    displacements of the frequencies break it).
§4 SPECIFICATION
    GPAW_TASKS; VACUUM; validate(molecule, calculation, constraints=()); gpaw_script(molecule, calculation,
    constraints=()) -> str.
§6 CHECKS on gpaw 26.11.0 + gpaw-data 1.0.1 (conda-forge, linux-aarch64, 2026-12-07): water PBE in LCAO dzp, FD 0.2 Å
    and PW 400 eV; the optimization and IR of water in LCAO (tests/data/gpaw).
§7 TESTS tests/sextant/test_gpaw_inputs.py; the reader: tests/spectrum/test_gpaw_out.py.
"""

from azimuth.core import FREQ_TASK, file_base, task_keywords
from azimuth.core_bases import GPAW_BASES, GPAW_METHODS
from azimuth.i18n import tr

GPAW_TASKS = ('Энергия', 'Оптимизация', 'Оптимизация + частоты', FREQ_TASK)
VACUUM = 5.0  # Å of vacuum on every side of the molecule
PW_ONLY = ('PBE0',)  # hybrids: plane waves only


def validate(molecule, calculation, constraints=()):
    c = calculation
    c.validate(molecule)
    if c.task not in GPAW_TASKS:
        raise ValueError(tr('Эту задачу для GPAW Секстант пока не пишет — выберите ORCA.'))
    if c.method not in GPAW_METHODS:
        raise ValueError(tr(f'В GPAW нет метода {c.method} — выберите другой.'))
    if c.basis not in GPAW_BASES:
        raise ValueError(tr(f'В GPAW нет базиса {c.basis} — выберите другой.'))
    if c.method in PW_ONLY and GPAW_BASES[c.basis][0] != 'pw':
        raise ValueError(tr('Гибридный функционал в GPAW — только с плоскими волнами (PW).'))
    if c.method in PW_ONLY and 'Freq' in task_keywords(c):
        raise ValueError(tr('Частоты с гибридным функционалом GPAW считает слишком долго — выберите PBE.'))
    if c.solvent:
        raise ValueError(tr('Для GPAW растворитель здесь не пишется — расчёт в газе.'))
    if c.dispersion:
        raise ValueError(tr('Дисперсионной поправки в этой сборке GPAW нет — выберите «нет».'))
    if getattr(c, 'relativistic', ''):
        raise ValueError(tr('Релятивистские поправки здесь пишутся для ORCA, не для GPAW.'))
    if getattr(c, 'element_basis', ''):
        raise ValueError(tr('Свои базисы элементов здесь пишутся для ORCA и Psi4, не для GPAW.'))
    if getattr(c, 'isotopes', ''):
        raise ValueError(tr('Изотопы здесь пишутся для ORCA и Psi4, не для GPAW.'))
    if c.extra.strip():
        raise ValueError(tr('Свои ключевые слова к GPAW не добавляются: это скрипт Python — правьте его прямо в окне '
                            'входного файла.'))
    if getattr(c, 'ts', False):
        raise ValueError(tr('Переходное состояние GPAW здесь не ищет — выберите ORCA.'))
    if constraints and 'Opt' in task_keywords(c):
        for kind, _ in constraints:
            if kind not in ('C', 'B'):
                raise ValueError(tr('В GPAW (ASE) здесь закрепляются атомы и длины связей, не углы.'))


def gpaw_script(molecule, calculation, constraints=()):
    c = calculation
    validate(molecule, c, constraints)
    keywords = task_keywords(c)
    optimize = 'Opt' in keywords
    atoms = [a for a in molecule.atoms if a.symbol != 'X']
    mode, size = GPAW_BASES[c.basis]
    settings = {
        'method': c.method, 'xc': GPAW_METHODS[c.method], 'basis': c.basis, 'mode': mode, 'size': size,
        'charge': c.charge, 'multiplicity': c.multiplicity, 'cores': max(1, int(c.cores)), 'vacuum': VACUUM,
        'optimize': optimize, 'frequencies': 'Freq' in keywords, 'max_cycles': int(c.max_cycles) or 300,
        'fmax': 0.01 if c.opt_conv == 'tight' else 0.05,
        'fixed': sorted({a for kind, group in constraints if kind == 'C' for a in group}) if optimize else [],
        'bonds': [list(group) for kind, group in constraints if kind == 'B'] if optimize else [],
        'base': file_base(molecule, c, 'gpaw'),
    }
    lines = '\n'.join(f'{a.symbol} {a.x:.8f} {a.y:.8f} {a.z:.8f}' for a in atoms)
    title = f"{settings['base']} · {c.task}"
    return SCRIPT.format(title=title.replace('\n', ' '), settings=repr(settings), atoms=lines, count=len(atoms))


SCRIPT = '''# Azimuth (Sextant): a GPAW job — {title}
# The log of GPAW goes to the output; the lines «@@AZIMUTH {{json}}» are what Spectrum reads.
import io
import json
import os
import shutil

SETTINGS = {settings}
ATOMS = """{count}
Azimuth
{atoms}
"""
HARTREE = 27.211386245988  # eV
BOHR = 0.529177210903  # Å
KM_MOL = 42.2561  # km/mol per (D/Å)²/amu


def say(kind, **fields):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **fields)), flush=True)


def calculator(legacy=False):
    from gpaw import GPAW, PW

    kw = dict(xc=SETTINGS['xc'], charge=SETTINGS['charge'], symmetry='off', txt=None if legacy else '-')
    if SETTINGS['mode'] == 'lcao':
        kw.update(mode='lcao', basis=SETTINGS['size'], h=0.2)
    elif SETTINGS['mode'] == 'fd':
        kw.update(mode='fd', h=SETTINGS['size'])
    else:
        kw.update(mode=PW(SETTINGS['size']))
    if SETTINGS['multiplicity'] > 1:
        kw.update(spinpol=True, occupations={{'name': 'fermi-dirac', 'width': 0.0, 'fixmagmom': True}})
    if legacy:
        kw['legacy_gpaw'] = True
    return GPAW(**kw)


def prepared(atoms):
    from ase.constraints import FixAtoms, FixBondLengths

    atoms.center(vacuum=SETTINGS['vacuum'])
    atoms.pbc = SETTINGS['mode'] == 'pw'
    if SETTINGS['multiplicity'] > 1:  # the unpaired electrons on the heaviest atom to start
        moments = [0.0] * len(atoms)
        moments[max(range(len(atoms)), key=lambda k: atoms.numbers[k])] = SETTINGS['multiplicity'] - 1.0
        atoms.set_initial_magnetic_moments(moments)
    fixes = []
    if SETTINGS['fixed']:
        fixes.append(FixAtoms(indices=SETTINGS['fixed']))
    if SETTINGS['bonds']:
        fixes.append(FixBondLengths(SETTINGS['bonds']))
    atoms.set_constraint(fixes)
    return atoms


def atoms_of(atoms, shift):
    return [[s, *[round(float(x), 8) for x in p]] for s, p in zip(atoms.get_chemical_symbols(), atoms.positions - shift)]


def total(atoms):
    return (atoms.get_potential_energy() + atoms.calc.get_reference_energy()) / HARTREE


def linear(atoms):
    if len(atoms) < 3:
        return True
    moments = sorted(atoms.get_moments_of_inertia())
    return moments[0] < 1e-3 * moments[-1]


def frequencies(atoms, shift):
    import numpy as np
    from ase.vibrations import Infrared, Vibrations

    name = SETTINGS['base'] + '_vib'
    shutil.rmtree(name, ignore_errors=True)  # a cache of an earlier run is not reused
    periodic = SETTINGS['mode'] == 'pw'
    vib = Vibrations(atoms, name=name, delta=0.01, nfree=2) if periodic else Infrared(
        atoms, name=name, delta=0.01, nfree=2)
    vib.run()
    raw = vib.get_frequencies()
    values = [float(-f.imag) if abs(f.imag) > abs(f.real) else float(f.real) for f in raw]
    drop = 5 if linear(atoms) else 6
    order = sorted(range(len(values)), key=lambda k: abs(values[k]))[drop:]
    order.sort(key=lambda k: values[k])
    modes = []
    for k in order:
        vector = np.real(vib.get_mode(k))
        norm = float(np.linalg.norm(vector)) or 1.0
        ir = None if periodic else float(vib.intensities[k]) * KM_MOL
        modes.append({{'frequency': values[k], 'ir': ir,
                      'vector': [[float(x) / norm for x in row] for row in vector]}})
    say('frequencies', atoms=atoms_of(atoms, shift), modes=modes)
    shutil.rmtree(name, ignore_errors=True)  # the displaced runs are not kept in the folder of the job


def main():
    os.environ.setdefault('OMP_NUM_THREADS', str(SETTINGS['cores']))
    from ase.io import read
    import gpaw

    say('start', program='GPAW', version=gpaw.__version__, method=SETTINGS['method'], basis=SETTINGS['basis'])
    atoms = read(io.StringIO(ATOMS), format='xyz')
    given = atoms.positions.copy()
    atoms = prepared(atoms)
    shift = atoms.positions[0] - given[0]
    say('geometry', atoms=atoms_of(atoms, shift))
    atoms.calc = calculator()
    if SETTINGS['optimize']:
        from ase.optimize import BFGS

        opt = BFGS(atoms, logfile='-')
        cycles = 0
        for cycles, _ in enumerate(opt.irun(fmax=SETTINGS['fmax'], steps=SETTINGS['max_cycles']), 1):
            say('step', cycle=cycles, energy=total(atoms), atoms=atoms_of(atoms, shift))
        forces = atoms.get_forces()  # with the constraints applied
        if max((sum(f * f for f in row) ** 0.5 for row in forces), default=0.0) <= SETTINGS['fmax']:
            say('optimized', cycles=cycles)
    energy = total(atoms)
    say('energy', energy=energy, atoms=atoms_of(atoms, shift))
    if SETTINGS['mode'] != 'pw':
        say('dipole', au=[float(x) / BOHR for x in atoms.get_dipole_moment()])
        try:  # the Hirshfeld charges — by a legacy GPAW single point (the new one has no partitioning yet)
            from gpaw.analyse.hirshfeld import HirshfeldPartitioning

            copy = atoms.copy()
            copy.set_constraint()
            copy.calc = calculator(legacy=True)
            copy.get_potential_energy()
            say('charges', hirshfeld=[float(q) for q in HirshfeldPartitioning(copy.calc).get_charges()])
        except Exception as exc:  # noqa: BLE001 — the charges are extra
            print('Hirshfeld charges skipped:', exc, flush=True)
    if SETTINGS['frequencies']:
        atoms.set_constraint()
        frequencies(atoms, shift)
    say('done')


try:
    main()
except Exception as exc:  # noqa: BLE001 — the reason goes to the output for Spectrum and the doctor
    say('error', type=type(exc).__name__, message=str(exc)[-1000:])
    raise
'''
