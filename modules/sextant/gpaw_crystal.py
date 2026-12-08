"""The calculation of a crystal in GPAW (0.368.0): a Python script (ASE + GPAW) run by the Python of .tools/gpaw.

§1 THEORY
    GPAW in plane waves (PW mode, the cut-off in eV) with the PAW datasets of gpaw-data — the periodic cell of the crystal
    (pbc on every axis), the k-points of the grid of Quantum ESPRESSO (qe_inputs.grid_of: n = ⌈2π|b|/Δk⌉, one point
    along the vacuum of a layer), the Brillouin zone reduced by the symmetry of GPAW. A metal (cs.is_metal, or the
    occupations asked) — smeared occupations (Marzari–Vanderbilt, Fermi–Dirac; a Gaussian has no equivalent there and
    is Fermi–Dirac), the width of degauss (Ry → eV). The stress — the pressure P = −tr σ / 3 (kbar). The functionals of
    its datasets: PBE (and LDA); PBEsol has no datasets in gpaw-data, the hybrids are not written here.
§2 ALGORITHM
    validate the options; gpaw_script(crystal, task, options, spacing) — SETTINGS (the cell in Å, the atoms in fractions,
    the cut-off, the grid, the occupations, the spin, the charge, the task, the thresholds) and the script, which
    prints «@@AZIMUTH {json}» records: start, cell_step (the energy, the cell, the fractions, the pressure, the largest
    force — each geometry of a relaxation, the start first), result (the energy, the cell, the fractions, the pressure,
    the Fermi level or the highest occupied and lowest unoccupied levels, the magnetic moment, converged), done, error.
    «Энергия» — one SCF; «Оптимизация атомов» — BFGS of ASE on the atoms (fmax: forc_conv_thr Ry/bohr → eV/Å, else 0.05);
    «Оптимизация с ячейкой» — BFGS on FrechetCellFilter (the cell and the atoms; the external pressure of the batch).
§4 SPECIFICATION TASKS {title: 'scf' | 'relax' | 'vc-relax'}; INPUT; OUTPUT; ECUT_DEFAULT; validate(crystal, task,
    options); gpaw_script(crystal, task, options, spacing) -> str.
§7 TESTS tests/sextant/test_gpaw_crystal.py; the reader: modules/spectrum/readers/gpaw_crystal.py.
"""

from azimuth.i18n import tr

TASKS = {'Энергия': 'scf', 'Оптимизация атомов': 'relax', 'Оптимизация с ячейкой': 'vc-relax'}  # the titles of QE
INPUT, OUTPUT = 'azimuth.py', 'gpaw.out'
ECUT_DEFAULT = 500.0  # eV, when the cut-off is «auto»
RY_EV = 13.605693122994
RYBOHR_EVA = 25.71104309541616  # Ry/bohr → eV/Å
SMEARING = {'mv': 'marzari-vanderbilt', 'fd': 'fermi-dirac', 'gaussian': 'fermi-dirac'}
FUNCTIONALS = {'': 'PBE', 'lda': 'LDA'}


def validate(crystal, task, options):
    o = options
    if task not in TASKS:
        raise ValueError(tr('GPAW: задачу «{}» для кристалла Секстант пока не пишет — выберите Quantum ESPRESSO.')
                         .format(tr(task)))
    if o.functional not in FUNCTIONALS:
        raise ValueError(tr('GPAW: для кристалла здесь функционалы PBE и LDA (наборы PAW из gpaw-data).'))
    if o.vdw:
        raise ValueError(tr('GPAW: дисперсионной поправки в этой сборке нет — выберите «нет».'))
    if o.hubbard:
        raise ValueError(tr('GPAW: DFT+U здесь не пишется — выберите Quantum ESPRESSO.'))
    if o.magnetic:
        raise ValueError(tr('GPAW: антиферромагнитный порядок здесь не пишется — выберите Quantum ESPRESSO.'))
    if TASKS[task] == 'vc-relax' and o.dofree:
        raise ValueError(tr('GPAW: оптимизирует всю ячейку — выберите «вся ячейка».'))


def gpaw_script(crystal, task, options, spacing):
    import numpy as np

    from modules.compass.chemistry import crystal as cr
    from modules.compass.chemistry import crystal_symmetry as cs
    from modules.sextant import qe_inputs

    o = options
    validate(crystal, task, o)
    atoms = [a for a in cr.unit_cell(crystal) if a[0] != 'X']
    species = sorted({a[0] for a in atoms})
    metal = cs.is_metal(species)
    if o.occupations == 'fixed':
        metal = False
    elif o.occupations == 'smearing' or (o.spin and o.occupations == 'auto'):
        metal = True
    grid = tuple(int(k) for k in o.grid) if o.grid else qe_inputs.grid_of(crystal, spacing)
    rows = np.array(crystal.cell.vectors(), dtype=float)
    settings = {
        'task': TASKS[task], 'cell': [[round(float(x), 10) for x in row] for row in rows],
        'atoms': [[a[0], *[round(float(x), 10) for x in a[1:4]]] for a in atoms],
        'xc': FUNCTIONALS[o.functional], 'ecut': (o.ecutwfc * RY_EV) if o.ecutwfc else ECUT_DEFAULT,
        'kpts': list(grid), 'metal': metal, 'smearing': SMEARING.get(o.smearing, 'fermi-dirac'),
        'width': o.degauss * RY_EV, 'spin': bool(o.spin), 'magnetization': float(o.magnetization),
        'charge': float(o.charge), 'energy_tolerance': max(o.conv * RY_EV, 1e-7),  # eV per valence electron
        'fmax': (o.forces * RYBOHR_EVA) if o.forces else 0.05, 'pressure_gpa': float(o.external or 0.0),
        'steps': 200,
    }
    title = f"{crystal.title or 'crystal'} · {tr(task)}"
    return SCRIPT.format(title=' '.join(title.split()), settings=repr(settings))


SCRIPT = '''# Azimuth (Compass, crystal): a GPAW job — {title}
# The log of GPAW goes to the output; the lines «@@AZIMUTH {{json}}» are what Azimuth reads.
import json
import os

SETTINGS = {settings}
HARTREE = 27.211386245988  # eV
EV_A3_KBAR = 1602.1766208  # kbar per eV/Å³


def say(kind, **fields):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **fields)), flush=True)


def calculator():
    from gpaw import GPAW, PW

    kw = dict(mode=PW(SETTINGS['ecut']), xc=SETTINGS['xc'], kpts=SETTINGS['kpts'], charge=SETTINGS['charge'],
              txt='-', convergence={{'energy': SETTINGS['energy_tolerance']}})
    if SETTINGS['metal']:
        kw['occupations'] = {{'name': SETTINGS['smearing'], 'width': SETTINGS['width']}}
    if SETTINGS['spin']:
        kw['spinpol'] = True
    return GPAW(**kw)


def state(atoms):
    stress = atoms.get_stress(voigt=True)
    forces = atoms.get_forces()
    return {{'energy': (atoms.get_potential_energy() + atoms.calc.get_reference_energy()) / HARTREE,
             'cell': atoms.cell.tolist(),
             'atoms': [[s, *[float(x) for x in f]] for s, f in zip(atoms.get_chemical_symbols(),
                                                                   atoms.get_scaled_positions(wrap=False))],
             'pressure': float(-sum(stress[:3]) / 3 * EV_A3_KBAR),
             'fmax': float(max(((f ** 2).sum() ** 0.5 for f in forces), default=0.0))}}


def levels(atoms):
    calc = atoms.calc
    out = {{}}
    try:
        if SETTINGS['metal']:
            out['fermi'] = float(calc.get_fermi_level())
        else:
            homo, lumo = calc.get_homo_lumo()
            out['highest'], out['lowest'] = float(homo), float(lumo)
    except Exception as exc:  # noqa: BLE001 — the levels are extra
        print('levels skipped:', exc, flush=True)
    if SETTINGS['spin']:
        try:
            out['magnetization'] = float(calc.get_magnetic_moment())
        except Exception:  # noqa: BLE001
            pass
    return out


def main():
    os.environ.setdefault('OMP_NUM_THREADS', '1')
    import gpaw
    from ase import Atoms

    rows = SETTINGS['atoms']
    atoms = Atoms([r[0] for r in rows], scaled_positions=[r[1:] for r in rows], cell=SETTINGS['cell'], pbc=True)
    if SETTINGS['spin']:
        atoms.set_initial_magnetic_moments([SETTINGS['magnetization'] * 2] * len(atoms))
    say('start', program='GPAW', version=gpaw.__version__, task=SETTINGS['task'], kpts=SETTINGS['kpts'],
        ecut=SETTINGS['ecut'], xc=SETTINGS['xc'])
    atoms.calc = calculator()
    converged = True
    if SETTINGS['task'] == 'scf':
        found = state(atoms)
    else:
        from ase.optimize import BFGS

        if SETTINGS['task'] == 'vc-relax':
            from ase.filters import FrechetCellFilter

            moving = FrechetCellFilter(atoms, scalar_pressure=SETTINGS['pressure_gpa'] / 160.21766208)
        else:
            moving = atoms
        opt = BFGS(moving, logfile='-')
        found = None
        for cycle, _ in enumerate(opt.irun(fmax=SETTINGS['fmax'], steps=SETTINGS['steps']), 1):
            found = state(atoms)
            say('cell_step', cycle=cycle, **found)
        converged = opt.converged() if hasattr(opt, 'converged') else True
        found = found or state(atoms)
    say('result', converged=bool(converged), **found, **levels(atoms))
    say('done')


try:
    main()
except Exception as exc:  # noqa: BLE001 — the reason goes to the output
    say('error', type=type(exc).__name__, message=str(exc)[-1000:])
    raise
'''
