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
    «Фононные ветви и плотность состояний» (0.372.0) — Phonopy: the force constants by finite displacements (±0.01 Å,
    those the symmetry leaves) in a supercell n_i = ⌈PHONON_LENGTH / |a_i|⌉ of the cell computed (its k-grid divided
    by n_i and centred on Γ — the shifted even grid gave wrong forces), the forces of GPAW with their drift taken away; the frequencies along the path of qe_paths (the q in
    fractions of the reciprocal cell computed → of the primitive cell of Phonopy: q_p = q·P) and the density of
    states on a mesh of Phonopy (DOS_MESH Å), written as matdyn.x writes them (azimuth.freq — flfrq, azimuth.phdos —
    ν cm⁻¹ and g per cm⁻¹ of the cell computed): the window shows them as those of Quantum ESPRESSO. No LO–TO splitting
    (no Born charges). Records «displacement» (n of total) as it goes.
§4 SPECIFICATION TASKS {title: 'scf' | 'relax' | 'vc-relax' | 'phonons'}; INPUT; OUTPUT; ECUT_DEFAULT; PHONON_LENGTH;
    validate(crystal, task, options); gpaw_script(crystal, task, options, spacing, qpoints=None) -> str — qpoints:
    the path in fractions of the reciprocal cell computed (else that of qe_paths.path(crystal)); supercell(crystal).
§7 TESTS tests/sextant/test_gpaw_crystal.py; the reader: modules/spectrum/readers/gpaw_crystal.py.
"""

from azimuth.i18n import tr

TASKS = {'Энергия': 'scf', 'Оптимизация атомов': 'relax', 'Оптимизация с ячейкой': 'vc-relax',
         'Фононные ветви и плотность состояний': 'phonons'}  # the titles of QE (qe_inputs.DISPERSION_TASK)
INPUT, OUTPUT = 'azimuth.py', 'gpaw.out'
ECUT_DEFAULT = 500.0  # eV, when the cut-off is «auto»
RY_EV = 13.605693122994
RYBOHR_EVA = 25.71104309541616  # Ry/bohr → eV/Å
SMEARING = {'mv': 'marzari-vanderbilt', 'fd': 'fermi-dirac', 'gaussian': 'fermi-dirac'}
FUNCTIONALS = {'': 'PBE', 'lda': 'LDA'}
PHONON_LENGTH = 10.0  # Å: the edges of the supercell of the phonons at least
DISPLACEMENT = 0.01  # Å
DOS_MESH = 60.0  # Å: the length of the mesh of Phonopy for the density of states


def supercell(crystal):
    """(n_a, n_b, n_c) of the supercell of the phonons: each edge PHONON_LENGTH at least."""
    import math

    import numpy as np

    rows = np.array(crystal.cell.vectors(), dtype=float)
    return tuple(max(1, math.ceil(PHONON_LENGTH / float(np.linalg.norm(r)) - 1e-6)) for r in rows)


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


def gpaw_script(crystal, task, options, spacing, qpoints=None):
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
    if TASKS[task] == 'phonons':
        import math

        from modules.sextant import qe_paths

        n = supercell(crystal)
        if qpoints is None:
            qpoints = qe_paths.path(crystal).fractions
        settings.update(supercell=list(n), supercell_kpts=[max(1, math.ceil(k / m)) for k, m in zip(grid, n)],
                        displacement=DISPLACEMENT, dos_mesh=DOS_MESH,
                        qpoints=[[round(float(x), 8) for x in q] for q in qpoints],
                        freq_file=qe_inputs.FREQ_FILE, phdos_file=qe_inputs.PHDOS_FILE)
    title = f"{crystal.title or 'crystal'} · {tr(task)}"
    return SCRIPT.format(title=' '.join(title.split()), settings=repr(settings))


SCRIPT = '''# Azimuth (Compass, crystal): a GPAW job — {title}
# The log of GPAW goes to the output; the lines «@@AZIMUTH {{json}}» are what Azimuth reads.
import json
import os

SETTINGS = {settings}
HARTREE = 27.211386245988  # eV
THZ_CM = 33.35640951981520  # cm⁻¹ per THz
EV_A3_KBAR = 1602.1766208  # kbar per eV/Å³


def say(kind, **fields):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **fields)), flush=True)


def calculator(kpts=None):
    from gpaw import GPAW, PW

    convergence = {{'energy': SETTINGS['energy_tolerance']}}
    if SETTINGS['task'] == 'phonons':
        convergence['forces'] = 1e-4  # eV/Å: the forces of a displacement of 0.01 Å are ~0.1 eV/Å
    kw = dict(mode=PW(SETTINGS['ecut']), xc=SETTINGS['xc'], kpts=kpts or SETTINGS['kpts'], charge=SETTINGS['charge'],
              txt='-', convergence=convergence)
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


def phonons(atoms):
    """Phonopy: the forces of the displaced supercells, the branches along the path and the density of states, in
    the files of matdyn.x."""
    import numpy as np
    from ase import Atoms

    try:
        from phonopy import Phonopy
        from phonopy.structure.atoms import PhonopyAtoms
    except ImportError:
        raise RuntimeError('Phonopy is not in this GPAW build: install GPAW again (it brings Phonopy)') from None
    unit = PhonopyAtoms(symbols=atoms.get_chemical_symbols(), cell=np.array(atoms.cell),
                        scaled_positions=atoms.get_scaled_positions())
    phonon = Phonopy(unit, supercell_matrix=np.diag(SETTINGS['supercell']), primitive_matrix='auto')
    phonon.generate_displacements(distance=SETTINGS['displacement'])
    cells = phonon.supercells_with_displacements
    moments = atoms.get_initial_magnetic_moments()
    forces = []
    for n, cell in enumerate(cells, 1):
        say('displacement', step=n, total=len(cells), atoms=len(cell.symbols))
        big = Atoms(cell.symbols, cell=cell.cell, scaled_positions=cell.scaled_positions, pbc=True)
        if SETTINGS['spin']:
            big.set_initial_magnetic_moments(np.tile(moments, len(big) // len(atoms)))
        # a grid centred on Γ: the shifted grid of Monkhorst–Pack (even) gave the forces of one displaced atom
        # of the wrong sign of their sum (Si, 2×2×2 — the optical mode at Γ imaginary)
        big.calc = calculator({{'size': SETTINGS['supercell_kpts'], 'gamma': True}})
        f = big.get_forces()
        forces.append(f - f.mean(axis=0))  # the drift
    phonon.forces = forces
    phonon.produce_force_constants()
    phonon.symmetrize_force_constants()
    q = np.array(SETTINGS['qpoints'], dtype=float) @ np.array(phonon.primitive_matrix, dtype=float)
    phonon.run_qpoints(q)
    nu = np.array(phonon.get_qpoints_dict()['frequencies']) * THZ_CM
    with open(SETTINGS['freq_file'], 'w') as out:
        out.write(' &plot nbnd={{:4d}}, nks={{:4d}} /\\n'.format(nu.shape[1], nu.shape[0]))
        for point, row in zip(q, nu):
            out.write(''.join('{{:10.6f}}'.format(x) for x in point) + '\\n')
            out.write(''.join('{{:12.4f}}'.format(x) for x in row) + '\\n')
    phonon.run_mesh(SETTINGS['dos_mesh'])
    phonon.run_total_dos()
    dos = phonon.get_total_dos_dict()
    scale = len(atoms) / len(phonon.primitive.symbols) / THZ_CM  # per cm⁻¹ of the cell computed
    with open(SETTINGS['phdos_file'], 'w') as out:
        out.write('# frequency (cm-1)  DOS (states per cm-1 of the cell computed) — Phonopy\\n')
        for f, g in zip(dos['frequency_points'], dos['total_dos']):
            out.write('{{:14.6f}} {{:16.8e}}\\n'.format(f * THZ_CM, g * scale))
    gamma = [float(x) for x in nu[int(np.argmin(np.linalg.norm(q, axis=1)))]]
    return {{'displacements': len(cells), 'supercell': SETTINGS['supercell'], 'supercell_atoms': len(phonon.supercell.symbols),
             'gamma_cm': gamma}}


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
    extra = {{}}
    if SETTINGS['task'] == 'scf':
        found = state(atoms)
    elif SETTINGS['task'] == 'phonons':
        found = state(atoms)
        extra = phonons(atoms)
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
    say('result', converged=bool(converged), **found, **levels(atoms), **extra)
    say('done')


try:
    main()
except Exception as exc:  # noqa: BLE001 — the reason goes to the output
    say('error', type=type(exc).__name__, message=str(exc)[-1000:])
    raise
'''
