"""The job of AIMNet2 Sextant writes (0.371.0): a Python script that runs the neural-network potential AIMNet2.

§1 THEORY
    AIMNet2 (Anstine, Zubatyuk, Isayev, Chem. Sci. 2025) — a machine-learned interatomic potential trained on DFT:
    the energy, the forces, the atomic charges and the dipole of a molecule in milliseconds, near the accuracy of its
    reference functional — ωB97M-D3 («AIMNet2») or B97-3c («AIMNet2 (B97-3c)»); open shells by AIMNet2-NSE (ωB97M,
    the multiplicity given). The elements H, B, C, N, O, F, Si, P, S, Cl, As, Se, Br, I; neutral molecules and ions.
    No solvent, no excited states: the gas phase of the reference. The package aimnet of isayevlab (MIT) with its ASE
    calculator; the weights from its registry, kept in share/aimnet of its prefix (AIMNET_CACHE_DIR).
§2 ALGORITHM
    validate: AIMNET2_TASKS, AIMNET2_METHODS, the elements of ELEMENTS, no solvent; fixed atoms only.
    aimnet2_script: SETTINGS and ATOMS (Å) at its top; the records «@@AZIMUTH {json}» of the PySCF script: start,
    geometry, step (each geometry of BFGS of ASE: the energy in Eh, the atoms), optimized, energy, dipole (au),
    charges (aimnet2), frequencies (central differences of the forces and of the dipole, ±DISPLACEMENT Å; the Hessian
    mass-weighted, the translations and rotations projected out — as siesta_inputs; IR = 974.864·|dμ/dQ|² km/mol),
    done, error.
§4 SPECIFICATION AIMNET2_TASKS; ELEMENTS; MODELS; DISPLACEMENT; validate(molecule, calculation, constraints=());
    aimnet2_script(molecule, calculation, constraints=()) -> str.
§7 TESTS tests/sextant/test_aimnet2_inputs.py.
"""

from azimuth.core import FREQ_TASK, file_base, task_keywords
from azimuth.i18n import tr

AIMNET2_TASKS = ('Энергия', 'Оптимизация', 'Оптимизация + частоты', FREQ_TASK)
ELEMENTS = frozenset('H B C N O F Si P S Cl As Se Br I'.split())
# the method of the form → the model of the registry of aimnet (an open shell: AIMNet2-NSE of ωB97M)
MODELS = {'AIMNet2': 'aimnet2', 'AIMNet2 (B97-3c)': 'aimnet2-b973c'}
OPEN_SHELL = 'aimnet2-nse'
DISPLACEMENT = 0.005  # Å, the step of the central differences of the frequencies


def validate(molecule, calculation, constraints=()):
    c = calculation
    c.validate(molecule)
    if c.task not in AIMNET2_TASKS:
        raise ValueError(tr('Эту задачу для AIMNet2 Секстант не пишет — выберите ORCA.'))
    if c.method not in MODELS:
        raise ValueError(tr(f'В AIMNet2 нет метода {c.method} — выберите другой.'))
    missing = sorted({a.symbol for a in molecule.atoms if a.symbol != 'X'} - ELEMENTS)
    if missing:
        raise ValueError(tr('AIMNet2 обучен на H, B, C, N, O, F, Si, P, S, Cl, As, Se, Br, I — нет: ') + ', '.join(missing))
    if c.multiplicity > 1 and c.method != 'AIMNet2':
        raise ValueError(tr('Открытую оболочку считает только AIMNet2 (ωB97M, модель NSE) — выберите «AIMNet2».'))
    if c.solvent:
        raise ValueError(tr('AIMNet2 не учитывает растворитель: молекула считается в газе — выберите «Газовая фаза».'))
    if c.dispersion:
        raise ValueError(tr('Дисперсия уже входит в AIMNet2 (D3) — выберите «нет».'))
    if getattr(c, 'relativistic', ''):
        raise ValueError(tr('Релятивистские поправки здесь пишутся для ORCA, не для AIMNet2.'))
    if c.extra.strip():
        raise ValueError(tr('Свои ключевые слова к AIMNet2 не добавляются: это скрипт Python — правьте его прямо в окне '
                            'входного файла.'))
    if getattr(c, 'ts', False):
        raise ValueError(tr('Переходное состояние AIMNet2 здесь не ищет — выберите ORCA.'))
    if constraints and 'Opt' in task_keywords(c):
        if any(kind != 'C' for kind, _ in constraints):
            raise ValueError(tr('В AIMNet2 здесь закрепляются только атомы, не связи и углы.'))


def aimnet2_script(molecule, calculation, constraints=()):
    from modules.spectrum.analysis.thermo import MASSES, _mass

    c = calculation
    validate(molecule, c, constraints)
    keywords = task_keywords(c)
    optimize = 'Opt' in keywords
    atoms = [a for a in molecule.atoms if a.symbol != 'X']
    settings = {
        'method': c.method, 'model': OPEN_SHELL if c.multiplicity > 1 else MODELS[c.method],
        'charge': c.charge, 'multiplicity': c.multiplicity, 'cores': max(1, int(c.cores)), 'optimize': optimize,
        'frequencies': 'Freq' in keywords, 'max_cycles': int(c.max_cycles) or 500,
        'fmax': 0.005 if c.opt_conv == 'tight' else 0.02, 'step': DISPLACEMENT,
        'fixed': sorted({a for kind, group in constraints if kind == 'C' for a in group}) if optimize else [],
        'masses': [MASSES[a.symbol] if a.symbol in MASSES else _mass(a.symbol, []) for a in atoms],
        'base': file_base(molecule, c, 'aimnet2'),
    }
    lines = '\n'.join(f'{a.symbol} {a.x:.8f} {a.y:.8f} {a.z:.8f}' for a in atoms)
    title = f"{settings['base']} · {c.task}"
    return SCRIPT.format(title=title.replace('\n', ' '), settings=repr(settings), atoms=lines)


SCRIPT = '''# Azimuth (Sextant): an AIMNet2 job — {title}
# The script runs the potential AIMNet2 (aimnet, ASE); the lines «@@AZIMUTH {{json}}» are what Spectrum reads.
import json
import os
import sys
from pathlib import Path

SETTINGS = {settings}
ATOMS = """
{atoms}
"""
HARTREE = 27.211386245988  # eV
BOHR = 0.529177210903  # Å
AMU_ME = 1822.888486
HARTREE_CM = 219474.6313705
IR_FACTOR = 974.864  # km/mol per (e amu^-1/2)²


def say(kind, **fields):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **fields)), flush=True)


def calculator():
    from aimnet.calculators import AIMNet2ASE

    return AIMNet2ASE(SETTINGS['model'], charge=SETTINGS['charge'], mult=SETTINGS['multiplicity'])


def harmonic(xyz, hessian, born):
    import numpy as np

    n = len(xyz)
    masses = np.array(SETTINGS['masses'])
    m3 = np.repeat(masses, 3)
    h = (hessian + hessian.T) / 2 / np.sqrt(np.outer(m3, m3))
    r = np.asarray(xyz) / BOHR
    r = r - (masses[:, None] * r).sum(0) / masses.sum()
    vectors = []
    for a in range(3):
        t = np.zeros((n, 3))
        t[:, a] = 1.0
        vectors.append((t * np.sqrt(masses)[:, None]).ravel())
    for a in range(3):
        e = np.zeros(3)
        e[a] = 1.0
        vectors.append((np.cross(e, r) * np.sqrt(masses)[:, None]).ravel())
    basis, values, _ = np.linalg.svd(np.array(vectors).T, full_matrices=False)
    basis = basis[:, values > 1e-6 * values.max()]
    keep = 3 * n - basis.shape[1]
    projector = np.eye(3 * n) - basis @ basis.T
    eigenvalues, modes = np.linalg.eigh(projector @ h @ projector)
    outside = np.linalg.norm(basis.T @ modes, axis=0)
    chosen = np.sort(np.argsort(outside)[:keep])
    eigenvalues, modes = eigenvalues[chosen], modes[:, chosen]
    frequencies = HARTREE_CM * np.sign(eigenvalues) * np.sqrt(np.abs(eigenvalues) / AMU_ME)
    cartesian = modes / np.sqrt(m3)[:, None]
    intensities = IR_FACTOR * ((cartesian.T @ born) ** 2).sum(1)
    cartesian = cartesian / np.linalg.norm(cartesian, axis=0)
    order = np.argsort(frequencies)
    return [(float(frequencies[k]), float(intensities[k]), cartesian[:, k].reshape(n, 3).tolist()) for k in order]


def vibrations(atoms):
    """Central differences of the forces (eV/Å) and of the dipole (e·Å): the Hessian (Eh/bohr²) and dμ/dx (e)."""
    import numpy as np

    n, step = len(atoms), SETTINGS['step']
    hessian, born = np.zeros((3 * n, 3 * n)), np.zeros((3 * n, 3))
    start = atoms.get_positions().copy()
    for i in range(n):
        for a in range(3):
            found = []
            for sign in (1, -1):
                moved = start.copy()
                moved[i, a] += sign * step
                atoms.set_positions(moved)
                found.append((atoms.get_forces().ravel().copy(), np.array(atoms.get_dipole_moment()) / BOHR))
            (f_plus, d_plus), (f_minus, d_minus) = found
            hessian[:, 3 * i + a] = -(f_plus - f_minus) / (2 * step) * BOHR ** 2 / HARTREE
            born[3 * i + a] = (d_plus - d_minus) / (2 * step / BOHR)
    atoms.set_positions(start)
    return harmonic(start, hessian, born)


def main():
    os.environ.setdefault('OMP_NUM_THREADS', str(SETTINGS['cores']))
    prefix = Path(sys.executable).resolve().parent.parent
    os.environ.setdefault('AIMNET_CACHE_DIR', str(prefix / 'share' / 'aimnet'))  # the weights of the installation
    import aimnet
    import torch
    from ase import Atoms

    torch.set_num_threads(SETTINGS['cores'])
    rows = [line.split() for line in ATOMS.strip().splitlines()]
    symbols, xyz = [r[0] for r in rows], [[float(x) for x in r[1:4]] for r in rows]
    say('start', program='AIMNet2', version=getattr(aimnet, '__version__', ''), method=SETTINGS['method'],
        basis='', model=SETTINGS['model'])
    say('geometry', atoms=[[s, *p] for s, p in zip(symbols, xyz)])
    atoms = Atoms(symbols, positions=xyz)
    atoms.calc = calculator()

    def frame():
        return [[s, *[round(float(x), 8) for x in p]] for s, p in zip(symbols, atoms.get_positions())]

    if SETTINGS['optimize']:
        from ase.optimize import BFGS

        if SETTINGS['fixed']:
            from ase.constraints import FixAtoms

            atoms.set_constraint(FixAtoms(indices=SETTINGS['fixed']))
        opt = BFGS(atoms, logfile='-')
        cycle = 0
        for _ in opt.irun(fmax=SETTINGS['fmax'], steps=SETTINGS['max_cycles']):
            cycle += 1
            say('step', cycle=cycle, energy=atoms.get_potential_energy() / HARTREE, atoms=frame())
        if opt.converged():
            say('optimized', cycles=cycle)
        atoms.set_constraint()
    energy = atoms.get_potential_energy() / HARTREE
    say('energy', energy=energy, atoms=frame())
    say('dipole', au=[float(x) / BOHR for x in atoms.get_dipole_moment()])
    say('charges', aimnet2=[float(q) for q in atoms.get_charges()])
    if SETTINGS['frequencies']:
        modes = vibrations(atoms)
        say('frequencies', atoms=frame(), modes=[{{'frequency': f, 'ir': i, 'vector': v}} for f, i, v in modes])
    say('done')


try:
    main()
except Exception as exc:  # noqa: BLE001 — the reason goes to the output for Spectrum and the doctor
    say('error', type=type(exc).__name__, message=str(exc)[-1000:])
    raise
'''
