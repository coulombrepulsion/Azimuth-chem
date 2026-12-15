"""The calculation of a crystal with the machine-learned potential MACE (0.377.0): a Python script (ASE + mace-torch +
Phonopy) run by the Python of .tools/mace.

§1 THEORY
    MACE (Batatia, Kovács, Simm, Ortner, Csányi, NeurIPS 2022) — an equivariant message-passing interatomic potential;
    MACE-MP-0 (Batatia et al., 2023) — its foundation model trained on the PBE (and PBE+U) relaxations of the Materials
    Project: the energy, the forces and the stress of a crystal of 89 elements in a fraction of a second, near PBE
    where the training set had structures like it (near equilibrium) and worse far from it (strong compression,
    liquids). Its energies have their own zero: only differences are compared with DFT. No electrons — no bands, no
    spin, no charge. The model «small» (MACE_MODELS of install_tools) is what the practicum 16 of the course uses.
§2 ALGORITHM
    mace_script(crystal, task, options, qpoints=None, ticks=None, model_file='') — SETTINGS (the cell in Å, the atoms
    in fractions, the task and its numbers) and the script, which prints «@@AZIMUTH {json}» records:
      start; cell_step (each geometry of a relaxation); result; done; error — as gpaw_crystal;
      «Уравнение состояния (ряд объёмов)» — the cell scaled to each of `volumes` (shares of its volume, the atoms in
        the same fractions): eos_point (scale, volume Å³, energy eV), then the fit of Birch–Murnaghan of third order
        (V₀, E₀, B₀ in GPa, B₀′) in the result and eos.csv;
      «Фононные ветви и плотность состояний» — Phonopy by finite displacements in a supercell (edges PHONON_LENGTH at
        least, or `phonon_supercell`), the frequencies along the path and the density of states in the files of
        matdyn.x (as gpaw_crystal), the frequencies at the named points of the path in THz in the result;
      «Молекулярная динамика (NVT)» — for each of `temperatures`: a supercell (edges MD_LENGTH at least, or
        `md_supercell`), the velocities of Maxwell–Boltzmann, the thermostat of Langevin (`timestep` fs, `friction`
        fs⁻¹), `equilibration` steps left out, then `production` steps with the positions kept each `every` steps:
        md_progress as it goes; md_result — the mean temperature, the radial distribution g(r) (minimum image in
        the fractions of the cell, to `rdf_max` Å, the unwrapped pairs of every kept frame), its first peak, the
        number of neighbours to its first minimum, the mean square displacement at the end; rdf_<T>K.csv.
§4 SPECIFICATION TASKS; INPUT; OUTPUT; Options; PHONON_LENGTH; MD_LENGTH; supercell(crystal, length);
    validate(crystal, task, options); mace_script(...) -> str.
§6 NOTES
    The RDF needs rdf_max below half the smallest width of the supercell: larger values are cut to it.
§7 TESTS tests/sextant/test_mace_crystal.py; the reader: modules/spectrum/readers/mace_crystal.py.
"""

from dataclasses import dataclass

from azimuth.i18n import tr

EOS_TASK = 'Уравнение состояния (ряд объёмов)'  # the titles of QE (qe_inputs)
PHONON_TASK = 'Фононные ветви и плотность состояний'
MD_TASK = 'Молекулярная динамика (NVT)'
TASKS = {'Энергия': 'scf', 'Оптимизация атомов': 'relax', 'Оптимизация с ячейкой': 'vc-relax', EOS_TASK: 'eos',
         PHONON_TASK: 'phonons', MD_TASK: 'md'}
INPUT, OUTPUT = 'azimuth.py', 'mace.out'
MODELS = ('small',)
PHONON_LENGTH = 10.0  # Å: the edges of the supercell of the phonons at least
MD_LENGTH = 10.0  # Å: the edges of the supercell of the dynamics at least
DOS_MESH = 60.0
FREQ_FILE, PHDOS_FILE = 'azimuth.freq', 'azimuth.phdos'  # as qe_inputs
# MACE-MP-0 has the 89 elements of the Materials Project: H … Pu without Po, At, Rn, Fr, Ra
ABSENT = frozenset('Po At Rn Fr Ra'.split())
LAST_Z = 94


@dataclass(frozen=True)
class Options:
    model: str = 'small'
    forces: float = 0.01  # eV/Å: the largest force a relaxation stops at
    steps: int = 300  # of a relaxation
    external: float = 0.0  # GPa: the pressure on the cell of «Оптимизация с ячейкой»
    volumes: tuple = (0.95, 0.975, 1.0, 1.025, 1.05, 1.075, 1.10)  # of the equation of state, shares of the volume
    phonon_supercell: tuple = ()  # (n, n, n); () — edges of PHONON_LENGTH at least
    displacement: float = 0.01  # Å
    temperatures: tuple = (300.0,)  # K, of the dynamics
    md_supercell: tuple = ()  # () — edges of MD_LENGTH at least
    timestep: float = 1.0  # fs
    friction: float = 0.01  # fs⁻¹, of the thermostat of Langevin
    equilibration: int = 300  # steps
    production: int = 1200  # steps
    every: int = 10  # a frame kept each … steps
    rdf_max: float = 5.0  # Å
    rdf_bins: int = 100
    seed: int = 1


def supercell(crystal, length):
    """(n_a, n_b, n_c): each edge `length` Å at least."""
    import math

    import numpy as np

    rows = np.array(crystal.cell.vectors(), dtype=float)
    return tuple(max(1, math.ceil(length / float(np.linalg.norm(r)) - 1e-6)) for r in rows)


def _triple(value, name):
    try:
        found = tuple(int(n) for n in value)
    except (TypeError, ValueError):
        raise ValueError(tr('MACE: {} — три целых числа, например [2, 2, 2].').format(name)) from None
    if len(found) != 3 or min(found) < 1:
        raise ValueError(tr('MACE: {} — три целых числа, например [2, 2, 2].').format(name))
    return found


def validate(crystal, task, options):
    from azimuth.core import SYMBOLS
    from modules.compass.chemistry import crystal as cr

    o = options
    if task not in TASKS:
        raise ValueError(tr('MACE: задачу «{}» Азимут не пишет.').format(tr(task)))
    if o.model not in MODELS:
        raise ValueError(tr('MACE: модели «{}» нет — есть: {}.').format(o.model, ', '.join(MODELS)))
    symbols = sorted({a[0] for a in cr.unit_cell(crystal) if a[0] != 'X'})
    if not symbols:
        raise ValueError(tr('MACE: в ячейке нет атомов.'))
    wrong = [s for s in symbols if s in ABSENT or s not in SYMBOLS or SYMBOLS.index(s) + 1 > LAST_Z]
    if wrong:
        raise ValueError(tr('MACE-MP-0 не обучен на элементах: {}.').format(', '.join(wrong)))
    kind = TASKS[task]
    if kind == 'eos':
        if len(o.volumes) < 5 or min(o.volumes) <= 0:
            raise ValueError(tr('MACE: для уравнения состояния нужно не меньше пяти объёмов больше нуля.'))
    if kind == 'md':
        if not o.temperatures or min(o.temperatures) <= 0:
            raise ValueError(tr('MACE: температуры динамики — числа больше нуля, К.'))
        if o.production < 10 or o.equilibration < 0 or o.every < 1 or o.timestep <= 0 or o.friction <= 0:
            raise ValueError(tr('MACE: шаги, шаг по времени и трение динамики должны быть больше нуля.'))
    if o.phonon_supercell:
        _triple(o.phonon_supercell, 'phonon_supercell')
    if o.md_supercell:
        _triple(o.md_supercell, 'md_supercell')


def mace_script(crystal, task, options, qpoints=None, ticks=None, model_file='', threads=1):
    """qpoints — the path in fractions of the reciprocal cell computed, ticks — [(index of its point, label)] (else
    those of qe_paths.path(crystal)); model_file — the file of the model (install_tools.mace_model)."""
    import numpy as np

    from modules.compass.chemistry import crystal as cr

    o = options
    validate(crystal, task, o)
    atoms = [a for a in cr.unit_cell(crystal) if a[0] != 'X']
    rows = np.array(crystal.cell.vectors(), dtype=float)
    kind = TASKS[task]
    settings = {
        'task': kind, 'cell': [[round(float(x), 10) for x in row] for row in rows],
        'atoms': [[a[0], *[round(float(x), 10) for x in a[1:4]]] for a in atoms],
        'model': o.model, 'model_file': str(model_file), 'threads': max(1, int(threads)),
        'fmax': float(o.forces), 'steps': int(o.steps), 'pressure_gpa': float(o.external or 0.0),
    }
    if kind == 'eos':
        settings['volumes'] = [float(v) for v in o.volumes]
    if kind == 'phonons':
        from modules.sextant import qe_paths

        if qpoints is None:
            found = qe_paths.path(crystal)
            qpoints, ticks = found.fractions, path_ticks(found)
        n = _triple(o.phonon_supercell, 'phonon_supercell') if o.phonon_supercell else supercell(crystal, PHONON_LENGTH)
        settings.update(supercell=list(n), displacement=float(o.displacement), dos_mesh=DOS_MESH,
                        qpoints=[[round(float(x), 8) for x in q] for q in qpoints],
                        ticks=[[int(k), str(label)] for k, label in (ticks or ())],
                        freq_file=FREQ_FILE, phdos_file=PHDOS_FILE)
    if kind == 'md':
        n = _triple(o.md_supercell, 'md_supercell') if o.md_supercell else supercell(crystal, MD_LENGTH)
        settings.update(supercell=list(n), temperatures=[float(t) for t in o.temperatures], timestep=float(o.timestep),
                        friction=float(o.friction), equilibration=int(o.equilibration), production=int(o.production),
                        every=int(o.every), rdf_max=float(o.rdf_max), rdf_bins=int(o.rdf_bins), seed=int(o.seed))
    title = f"{crystal.title or 'crystal'} · {tr(task)}"
    return SCRIPT.replace('@TITLE@', ' '.join(title.split())).replace('@SETTINGS@', repr(settings))


def path_ticks(found):
    """[(index of the point of the path, its label)] of a qe_paths.Path."""
    out = []
    for x, label in found.ticks:
        k = min(range(len(found.x)), key=lambda i: abs(found.x[i] - x))
        out.append((k, label))
    return out


SCRIPT = '''# Azimuth (Compass, crystal): a MACE job — @TITLE@
# The lines «@@AZIMUTH {json}» are what Azimuth reads.
import json
import os
import time
import warnings

SETTINGS = @SETTINGS@
THZ_CM = 33.35640951981520  # cm⁻¹ per THz
EV_A3_GPA = 160.21766208  # GPa per eV/Å³
STARTED = time.time()


def say(kind, **fields):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **fields)), flush=True)


def calculator():
    from mace.calculators import mace_mp

    return mace_mp(model=SETTINGS['model_file'] or SETTINGS['model'], device='cpu', default_dtype='float64')


def state(atoms):
    stress = atoms.get_stress(voigt=True)
    forces = atoms.get_forces()
    energy = float(atoms.get_potential_energy())
    return {'energy_ev': energy, 'energy_ev_per_atom': energy / len(atoms), 'cell': atoms.cell.tolist(),
            'volume': float(atoms.get_volume()),
            'atoms': [[s, *[float(x) for x in f]] for s, f in zip(atoms.get_chemical_symbols(),
                                                                  atoms.get_scaled_positions(wrap=False))],
            'pressure_gpa': float(-sum(stress[:3]) / 3 * EV_A3_GPA),
            'fmax': float(max(((f ** 2).sum() ** 0.5 for f in forces), default=0.0))}


def birch(v, e0, v0, b0, b1):
    x = (v0 / v) ** (2.0 / 3.0)
    return e0 + 9.0 * v0 * b0 / 16.0 * ((x - 1.0) ** 3 * b1 + (x - 1.0) ** 2 * (6.0 - 4.0 * x))


def equation_of_state(atoms, calc):
    import numpy as np
    from scipy.optimize import curve_fit

    cell, fractions = np.array(atoms.cell), atoms.get_scaled_positions()
    volumes, energies = [], []
    for n, scale in enumerate(SETTINGS['volumes'], 1):
        copy = atoms.copy()
        copy.set_cell(cell * scale ** (1.0 / 3.0))
        copy.set_scaled_positions(fractions)
        copy.calc = calc
        volumes.append(float(copy.get_volume()))
        energies.append(float(copy.get_potential_energy()))
        say('eos_point', step=n, total=len(SETTINGS['volumes']), scale=scale, volume=volumes[-1], energy_ev=energies[-1])
    v, e = np.array(volumes), np.array(energies)
    k = int(np.argmin(e))
    fit, _ = curve_fit(birch, v, e, p0=[e[k], v[k], 0.6, 4.0], maxfev=20000)
    residual = float(np.sqrt(np.mean((birch(v, *fit) - e) ** 2)))
    with open('eos.csv', 'w') as out:
        out.write('scale,volume_A3,energy_eV\\n')
        for row in zip(SETTINGS['volumes'], volumes, energies):
            out.write('{:.4f},{:.6f},{:.8f}\\n'.format(*row))
    count = len(atoms)
    return {'eos': {'points': [[float(a), float(b)] for a, b in zip(volumes, energies)], 'e0_ev': float(fit[0]),
                    'v0': float(fit[1]), 'v0_per_atom': float(fit[1]) / count, 'b0_gpa': float(fit[2]) * EV_A3_GPA,
                    'b0_prime': float(fit[3]), 'rms_ev': residual, 'inside': bool(v.min() < fit[1] < v.max()),
                    'scale_at_v0': float((fit[1] / abs(np.linalg.det(cell))) ** (1.0 / 3.0))}}


def phonons(atoms, calc):
    """Phonopy: the forces of the displaced supercells, the branches along the path and the density of states, in the
    files of matdyn.x."""
    import numpy as np
    from ase import Atoms
    from phonopy import Phonopy
    from phonopy.structure.atoms import PhonopyAtoms

    unit = PhonopyAtoms(symbols=atoms.get_chemical_symbols(), cell=np.array(atoms.cell),
                        scaled_positions=atoms.get_scaled_positions())
    phonon = Phonopy(unit, supercell_matrix=np.diag(SETTINGS['supercell']), primitive_matrix='auto')
    phonon.generate_displacements(distance=SETTINGS['displacement'])
    cells = phonon.supercells_with_displacements
    forces = []
    for n, cell in enumerate(cells, 1):
        say('displacement', step=n, total=len(cells), atoms=len(cell.symbols))
        big = Atoms(cell.symbols, cell=cell.cell, scaled_positions=cell.scaled_positions, pbc=True)
        big.calc = calc
        f = big.get_forces()
        forces.append(f - f.mean(axis=0))  # the drift
    phonon.forces = forces
    phonon.produce_force_constants()
    phonon.symmetrize_force_constants()
    q = np.array(SETTINGS['qpoints'], dtype=float) @ np.array(phonon.primitive_matrix, dtype=float)
    phonon.run_qpoints(q)
    thz = np.array(phonon.get_qpoints_dict()['frequencies'])
    nu = thz * THZ_CM
    with open(SETTINGS['freq_file'], 'w') as out:
        out.write(' &plot nbnd={:4d}, nks={:4d} /\\n'.format(nu.shape[1], nu.shape[0]))
        for point, row in zip(q, nu):
            out.write(''.join('{:10.6f}'.format(x) for x in point) + '\\n')
            out.write(''.join('{:12.4f}'.format(x) for x in row) + '\\n')
    phonon.run_mesh(SETTINGS['dos_mesh'])
    phonon.run_total_dos()
    dos = phonon.get_total_dos_dict()
    scale = len(atoms) / len(phonon.primitive.symbols) / THZ_CM  # per cm⁻¹ of the cell computed
    with open(SETTINGS['phdos_file'], 'w') as out:
        out.write('# frequency (cm-1)  DOS (states per cm-1 of the cell computed) — Phonopy\\n')
        for f, g in zip(dos['frequency_points'], dos['total_dos']):
            out.write('{:14.6f} {:16.8e}\\n'.format(f * THZ_CM, g * scale))
    at_gamma = int(np.argmin(np.linalg.norm(np.array(SETTINGS['qpoints'], dtype=float), axis=1)))
    named = [{'label': label, 'thz': [round(float(x), 4) for x in thz[k]]} for k, label in SETTINGS['ticks']]
    return {'displacements': len(cells), 'supercell': SETTINGS['supercell'],
            'supercell_atoms': len(phonon.supercell.symbols), 'gamma_cm': [float(x) for x in nu[at_gamma]],
            'gamma_thz': [float(x) for x in thz[at_gamma]], 'points_thz': named,
            'lowest_thz': float(thz.min()), 'highest_thz': float(thz.max())}


def radial(frames, cell, rmax, bins):
    """g(r) of the kept frames: the pairs by the minimum image in the fractions of the cell."""
    import numpy as np

    inverse = np.linalg.inv(cell)
    widths = abs(np.linalg.det(cell)) / np.array([np.linalg.norm(np.cross(cell[1], cell[2])),
                                                 np.linalg.norm(np.cross(cell[2], cell[0])),
                                                 np.linalg.norm(np.cross(cell[0], cell[1]))])
    rmax = min(rmax, 0.5 * float(widths.min()) - 1e-6)
    edges = np.linspace(0.0, rmax, bins + 1)
    hist = np.zeros(bins)
    count = len(frames[0])
    upper = np.triu_indices(count, 1)
    for positions in frames:
        f = positions @ inverse
        d = f[None, :, :] - f[:, None, :]
        d -= np.round(d)
        r = np.linalg.norm(d @ cell, axis=2)[upper]
        hist += np.histogram(r, edges)[0]
    centres = 0.5 * (edges[1:] + edges[:-1])
    width = edges[1] - edges[0]
    density = count / abs(np.linalg.det(cell))
    g = 2.0 * hist / (len(frames) * count * density * 4.0 * np.pi * centres ** 2 * width)
    return centres, g, density, rmax


def dynamics(atoms, calc):
    import numpy as np
    from ase import units
    from ase.md.langevin import Langevin
    from ase.md.velocitydistribution import MaxwellBoltzmannDistribution, Stationary

    out = []
    for number, temperature in enumerate(SETTINGS['temperatures'], 1):
        rng = np.random.default_rng(SETTINGS['seed'] + number)
        big = atoms.repeat(tuple(SETTINGS['supercell']))
        big.calc = calc
        MaxwellBoltzmannDistribution(big, temperature_K=temperature, rng=rng)
        Stationary(big)
        run = Langevin(big, timestep=SETTINGS['timestep'] * units.fs, temperature_K=temperature,
                       friction=SETTINGS['friction'] / units.fs, rng=rng)
        say('md_start', temperature=temperature, atoms=len(big), supercell=SETTINGS['supercell'],
            steps=SETTINGS['equilibration'] + SETTINGS['production'])
        began = time.time()
        if SETTINGS['equilibration']:
            run.run(SETTINGS['equilibration'])
        start = big.get_positions().copy()
        frames, temperatures, energies = [], [], []
        total = SETTINGS['production']
        report = max(SETTINGS['every'], total // 10)
        for step in range(1, total + 1):
            run.run(1)
            if step % SETTINGS['every'] == 0:
                frames.append(big.get_positions().copy())  # not wrapped: the displacement is kept
                temperatures.append(float(big.get_temperature()))
                energies.append(float(big.get_potential_energy()))
            if step % report == 0:
                say('md_progress', temperature=temperature, step=step, total=total, now=float(big.get_temperature()))
        cell = np.array(big.cell)
        r, g, density, rmax = radial(frames, cell, SETTINGS['rdf_max'], SETTINGS['rdf_bins'])
        peak = int(np.argmax(g))
        after = g[peak:]
        low = peak + int(np.argmin(after[:max(2, len(after))]))
        for k in range(peak + 1, len(g) - 1):  # the first minimum after the first peak
            if g[k] <= g[k - 1] and g[k] <= g[k + 1]:
                low = k
                break
        step_r = r[1] - r[0]
        neighbours = float(np.sum(4.0 * np.pi * r[:low + 1] ** 2 * g[:low + 1] * density) * step_r)
        msd = float(np.mean(np.sum((frames[-1] - start) ** 2, axis=1)))
        name = 'rdf_{:g}K.csv'.format(temperature)
        with open(name, 'w') as file:
            file.write('r_A,g\\n')
            for a, b in zip(r, g):
                file.write('{:.4f},{:.6f}\\n'.format(a, b))
        found = {'temperature': temperature, 'atoms': len(big), 'frames': len(frames),
                 'mean_temperature': float(np.mean(temperatures)), 'mean_energy_ev_per_atom': float(np.mean(energies)) / len(big),
                 'rdf_max': float(rmax), 'first_peak_r': float(r[peak]), 'first_peak_g': float(g[peak]),
                 'first_minimum_r': float(r[low]), 'first_minimum_g': float(g[low]), 'neighbours': neighbours,
                 'msd_a2': msd, 'rdf_file': name, 'seconds': round(time.time() - began, 1),
                 'r': [round(float(x), 4) for x in r], 'g': [round(float(x), 5) for x in g]}
        say('md_result', **found)
        out.append({k: v for k, v in found.items() if k not in ('r', 'g')})
    return {'md': out}


def main():
    os.environ.setdefault('OMP_NUM_THREADS', str(SETTINGS['threads']))
    warnings.filterwarnings('ignore')
    import mace
    import torch
    from ase import Atoms

    torch.set_num_threads(SETTINGS['threads'])
    rows = SETTINGS['atoms']
    atoms = Atoms([r[0] for r in rows], scaled_positions=[r[1:] for r in rows], cell=SETTINGS['cell'], pbc=True)
    say('start', program='MACE', version=getattr(mace, '__version__', ''), model=SETTINGS['model'], task=SETTINGS['task'],
        atoms=len(atoms), threads=SETTINGS['threads'])
    calc = calculator()
    atoms.calc = calc
    converged = True
    extra = {}
    task = SETTINGS['task']
    if task in ('scf', 'eos', 'phonons', 'md'):
        found = state(atoms)
        if task == 'eos':
            extra = equation_of_state(atoms, calc)
        elif task == 'phonons':
            extra = phonons(atoms, calc)
        elif task == 'md':
            extra = dynamics(atoms, calc)
    else:
        from ase.optimize import BFGS

        if task == 'vc-relax':
            from ase.filters import FrechetCellFilter

            moving = FrechetCellFilter(atoms, scalar_pressure=SETTINGS['pressure_gpa'] / EV_A3_GPA)
        else:
            moving = atoms
        opt = BFGS(moving, logfile='-')
        found = None
        for cycle, _ in enumerate(opt.irun(fmax=SETTINGS['fmax'], steps=SETTINGS['steps']), 1):
            found = state(atoms)
            say('cell_step', cycle=cycle, **found)
        found = found or state(atoms)
        left = moving.get_forces()  # of the atoms, and of the cell with the filter
        converged = float((left ** 2).sum(axis=1).max() ** 0.5) <= SETTINGS['fmax'] * 1.0001
    say('result', converged=bool(converged), seconds=round(time.time() - STARTED, 1), **found, **extra)
    say('done')


try:
    main()
except Exception as exc:  # noqa: BLE001 — the reason goes to the output
    say('error', type=type(exc).__name__, message=str(exc)[-1000:])
    raise
'''
