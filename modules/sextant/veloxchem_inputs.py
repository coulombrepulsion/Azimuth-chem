"""The job of VeloxChem Sextant writes (0.363.0): a Python script run by the Python of its prefix.

§1 THEORY
    VeloxChem (KTH, Stockholm; LGPL) — HF and DFT with RI-J, C-PCM, D4 (dftd4-python), geometry optimization by
    geomeTRIC, analytic Hessians with IR intensities, TD-DFT and TDA with oscillator and rotatory strengths (UV-Vis and
    ECD). Its functionals are those of its library: available_functionals() of VeloxChem 1.0rc4 (osx-arm64, the
    owner's Mac, 2026-12-07); an unknown name aborts the process (no exception) — so only VELOXCHEM_METHODS are written.
§2 ALGORITHM
    validate: VELOXCHEM_TASKS; the methods of VELOXCHEM_METHODS (core_bases); the basis sets of its library
    (VELOXCHEM_BASES); C-PCM with ε of pyscf_inputs.EPSILON; D4 only (its dispersion); constraints of geomeTRIC
    (xyz, distance, angle, dihedral: «freeze …» lines); no TS, relativistic, isotopes, «Дополнительно».
    veloxchem_script: SETTINGS and ATOMS (Å) at its top; the script prints «@@AZIMUTH {json}» records — start,
    geometry, step (from opt_energies and opt_geometries after the optimization), optimized, energy, charges (none: its
    dipole only), dipole, frequencies (cm⁻¹, IR km/mol and normal modes of VeloxChem itself), excitations (eV,
    oscillator and rotatory strengths), error, done.
§4 SPECIFICATION
    VELOXCHEM_TASKS; validate(molecule, calculation, constraints=()); veloxchem_script(molecule, calculation,
    constraints=()) -> str.
§6 CHECKS on VeloxChem 1.0rc4 (osx-arm64, 2026-12-07): the functionals of VELOXCHEM_METHODS compute water (ωB97X-D/
    D3/V, B2PLYP and «lda» abort); the basis sets def2-SVP/TZVP, 6-31G*, 6-311G**, cc-pVDZ, aug-cc-pVDZ, pcseg-1 read.
§7 TESTS tests/sextant/test_veloxchem_inputs.py; the reader: tests/spectrum/test_veloxchem_out.py.
"""

from azimuth.core import FREQ_TASK, TDDFT_TASK, file_base, task_keywords
from azimuth.core_bases import VELOXCHEM_BASES, VELOXCHEM_METHODS
from azimuth.i18n import tr
from modules.sextant.pyscf_inputs import EPSILON

VELOXCHEM_TASKS = ('Энергия', 'Оптимизация', 'Оптимизация + частоты', FREQ_TASK, TDDFT_TASK)


def validate(molecule, calculation, constraints=()):
    c = calculation
    c.validate(molecule)
    if c.task not in VELOXCHEM_TASKS:
        raise ValueError(tr('Эту задачу для VeloxChem Секстант пока не пишет — выберите ORCA.'))
    if c.method not in VELOXCHEM_METHODS:
        raise ValueError(tr(f'В VeloxChem нет метода {c.method} — выберите другой.'))
    if c.basis not in VELOXCHEM_BASES:
        raise ValueError(tr(f'В VeloxChem нет базиса {c.basis} — выберите другой.'))
    if c.solvent and c.solvent not in EPSILON:
        raise ValueError(tr('Для VeloxChem здесь есть растворители: вода, метанол, этанол, ацетонитрил, ДМСО, ацетон, '
                            'хлороформ, дихлорметан, ТГФ, толуол, бензол, гексан.'))
    if c.solvent and getattr(c, 'solvent_model', 'cpcm') != 'cpcm':
        raise ValueError(tr('В VeloxChem здесь растворитель — только C-PCM.'))
    if c.dispersion and c.dispersion != 'D4':
        raise ValueError(tr('В VeloxChem дисперсия — D4 (через dftd4); выберите D4 или «нет».'))
    if c.dispersion and c.method == 'HF':
        raise ValueError(tr('Дисперсионная поправка — к функционалу DFT.'))
    if getattr(c, 'relativistic', ''):
        raise ValueError(tr('Релятивистские поправки здесь пишутся для ORCA, не для VeloxChem.'))
    if getattr(c, 'element_basis', ''):
        raise ValueError(tr('Свои базисы элементов здесь пишутся для ORCA и Psi4, не для VeloxChem.'))
    if getattr(c, 'isotopes', ''):
        raise ValueError(tr('Изотопы здесь пишутся для ORCA и Psi4, не для VeloxChem.'))
    if c.extra.strip():
        raise ValueError(tr('Свои ключевые слова к VeloxChem не добавляются: это скрипт Python — правьте его прямо в '
                            'окне входного файла.'))
    if getattr(c, 'ts', False):
        raise ValueError(tr('Переходное состояние VeloxChem здесь не ищет — выберите ORCA.'))
    if c.task == TDDFT_TASK and c.multiplicity != 1:
        raise ValueError(tr('TD-DFT в VeloxChem здесь — для синглетного основного состояния.'))
    if constraints and 'Opt' in task_keywords(c):
        for kind, _ in constraints:
            if kind not in ('C', 'B', 'A', 'D'):
                raise ValueError(tr('Ограничение этого вида VeloxChem (geomeTRIC) не понимает.'))


def _constraints(constraints):
    names = {'C': 'xyz', 'B': 'distance', 'A': 'angle', 'D': 'dihedral'}
    return [f'freeze {names[kind]} ' + ' '.join(str(a + 1) for a in atoms) for kind, atoms in constraints]


def veloxchem_script(molecule, calculation, constraints=()):
    c = calculation
    validate(molecule, c, constraints)
    keywords = task_keywords(c)
    optimize = 'Opt' in keywords
    atoms = [a for a in molecule.atoms if a.symbol != 'X']
    settings = {
        'method': c.method, 'xc': VELOXCHEM_METHODS[c.method], 'basis': VELOXCHEM_BASES[c.basis],
        'charge': c.charge, 'multiplicity': c.multiplicity, 'cores': max(1, int(c.cores)),
        'dispersion': c.dispersion == 'D4', 'epsilon': EPSILON.get(c.solvent, 0.0), 'optimize': optimize,
        'frequencies': 'Freq' in keywords, 'tddft': c.task == TDDFT_TASK, 'states': int(c.states),
        'tda': c.tddft_mode != 'full', 'max_cycles': int(c.max_cycles) or 300, 'tight': c.opt_conv == 'tight',
        'constraints': _constraints(constraints) if optimize else [], 'temperature': float(c.temperature),
        'base': file_base(molecule, c, 'veloxchem'),
    }
    lines = '\n'.join(f'{a.symbol} {a.x:.8f} {a.y:.8f} {a.z:.8f}' for a in atoms)
    title = f"{settings['base']} · {c.task}"
    return SCRIPT.format(title=title.replace('\n', ' '), settings=repr(settings), atoms=lines, count=len(atoms))


SCRIPT = '''# Azimuth (Sextant): a VeloxChem job — {title}
# The log of VeloxChem goes to the output; the lines «@@AZIMUTH {{json}}» are what Spectrum reads.
import json
import os

SETTINGS = {settings}
ATOMS = """{count}
Azimuth
{atoms}
"""


def say(kind, **fields):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **fields)), flush=True)


def atoms_of(molecule):
    labels = molecule.get_labels()
    xyz = molecule.get_coordinates_in_angstrom()
    return [[str(s), *[round(float(x), 8) for x in p]] for s, p in zip(labels, xyz)]


def scf_driver(vlx):
    scf = vlx.ScfRestrictedDriver() if SETTINGS['multiplicity'] == 1 else vlx.ScfUnrestrictedDriver()
    if SETTINGS['xc'] != 'hf':
        scf.xcfun = SETTINGS['xc']
    if SETTINGS['dispersion']:
        scf.dispersion = True
    if SETTINGS['epsilon']:
        scf.solvation_model = 'cpcm'
        scf.cpcm_epsilon = SETTINGS['epsilon']
    # the gradient of a UKS stalls near 1e-5 (the grid; OH B3LYP/def2-SVP, 2026-12-07): its default 1e-6 there
    scf.conv_thresh = 1.0e-8 if SETTINGS['multiplicity'] == 1 else 1.0e-6
    scf.max_iter = 300
    return scf


def converged(result):
    if result is None:  # VeloxChem returns nothing when the SCF did not converge
        raise RuntimeError('SCF not converged')
    return result


def molecule_of(vlx, xyz):
    molecule = vlx.Molecule.read_xyz_string(xyz)
    molecule.set_charge(SETTINGS['charge'])
    molecule.set_multiplicity(SETTINGS['multiplicity'])
    return molecule


def main():
    os.environ.setdefault('OMP_NUM_THREADS', str(SETTINGS['cores']))
    import veloxchem as vlx

    say('start', program='VeloxChem', version=getattr(vlx, '__version__', ''), method=SETTINGS['method'],
        basis=SETTINGS['basis'])
    molecule = molecule_of(vlx, ATOMS)
    say('geometry', atoms=atoms_of(molecule))
    basis = vlx.MolecularBasis.read(molecule, SETTINGS['basis'])
    scf = scf_driver(vlx)
    result = converged(scf.compute(molecule, basis))
    if SETTINGS['optimize']:
        opt = vlx.OptimizationDriver(scf)
        opt.max_iter = SETTINGS['max_cycles']
        if SETTINGS['tight']:
            opt.conv_energy, opt.conv_grms, opt.conv_gmax, opt.conv_drms, opt.conv_dmax = 1e-6, 1e-4, 1.5e-4, 4e-4, 6e-4
        if SETTINGS['constraints']:
            opt.constraints = SETTINGS['constraints']
        found = opt.compute(molecule, basis, result)
        for cycle, (energy, xyz) in enumerate(zip(found['opt_energies'], found['opt_geometries'])):
            rows = [line.split() for line in xyz.strip().splitlines()[2:]]
            say('step', cycle=cycle + 1, energy=float(energy), atoms=[[r[0], *map(float, r[1:4])] for r in rows])
        say('optimized', cycles=len(found['opt_energies']))
        molecule = found['final_molecule']
        molecule.set_charge(SETTINGS['charge'])
        molecule.set_multiplicity(SETTINGS['multiplicity'])
        basis = vlx.MolecularBasis.read(molecule, SETTINGS['basis'])
        scf = scf_driver(vlx)
        result = converged(scf.compute(molecule, basis))
    say('energy', energy=float(result['scf_energy']), atoms=atoms_of(molecule))
    if result.get('dipole_moment') is not None:
        say('dipole', au=[float(x) for x in result['dipole_moment']])
    if SETTINGS['frequencies']:
        vib = vlx.VibrationalAnalysis(scf)
        vib.temperature = SETTINGS['temperature']
        found = vib.compute(molecule, basis)
        modes = found['normal_modes']
        ir = found.get('ir_intensities')
        say('frequencies', atoms=atoms_of(molecule), modes=[
            {{'frequency': float(f), 'ir': None if ir is None else float(ir[k]),
              'vector': [[float(x) for x in row] for row in modes[k].reshape(-1, 3)]}}
            for k, f in enumerate(found['vib_frequencies'])])
    if SETTINGS['tddft']:
        solver = vlx.TdaEigenSolver() if SETTINGS['tda'] else vlx.LinearResponseEigenSolver()
        solver.nstates = SETTINGS['states']
        found = solver.compute(molecule, basis, result)
        hartree_ev = 27.211386245988
        rotatory = found.get('rotatory_strengths')
        say('excitations', states=[
            {{'energy_ev': float(e) * hartree_ev, 'fosc': float(f), 'multiplicity': 1,
              'rotatory': None if rotatory is None else float(rotatory[k])}}
            for k, (e, f) in enumerate(zip(found['eigenvalues'], found['oscillator_strengths']))])
    say('done')


try:
    main()
except Exception as exc:  # noqa: BLE001 — the reason goes to the output for Spectrum and the doctor
    say('error', type=type(exc).__name__, message=str(exc)[-1000:])
    raise
'''
