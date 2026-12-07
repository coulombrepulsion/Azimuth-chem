"""The job of SCINE Sparrow Sextant writes (0.362.0): a Python script run by the Python of its prefix.

§1 THEORY
    SCINE Sparrow (ETH Zürich, BSD-3) — semiempirical methods: the NDDO methods MNDO, AM1, RM1, PM3, PM6 and the
    tight-binding DFTB0, DFTB2 (its parameters: mio) and DFTB3 (3ob); excited states by NDDO-CIS (with the NDDO methods)
    and TD-DFTB. Its Python interface (scine_utilities + scine_sparrow, conda-forge scine-sparrow-python 3.1.0) gives the
    energy, gradients, Hessian, dipole and its Cartesian derivative («DipoleGradient»: row (atom, β), column μ_α — the
    convention of the Born charges of DFTB+ read by modules/spectrum/readers/dftb_out.harmonic) and atomic charges;
    scine_utilities.geometry_optimize — its BFGS (internal coordinates; Cartesian when atoms are fixed:
    «geoopt_constrained_atoms», with 2 of its convergence criteria: the forces on fixed atoms stay). Excited states: the program «sparrow» of the prefix (-E), its printed table.
§2 ALGORITHM
    validate: SPARROW_TASKS; the methods of SPARROW_METHODS; the elements of the DFTB sets (dftb_inputs.SETS) for the
    DFTB methods; no solvent, no dispersion, no TS, no «Дополнительно»; constraints — fixed atoms only.
    sparrow_script: SETTINGS (method, charge, multiplicity, unrestricted for an open shell, task flags, fixed atoms,
    states, triplets) and ATOMS (Å) at its top; the script prints «@@AZIMUTH {json}» records — start, geometry, step,
    optimized, energy (with charges and dipole), hessian (Eh/bohr², with the dipole gradient), excitations, error, done.
    Nothing is passed from numpy into the bindings: the structure is read from an xyz file (scine-sparrow-python 3.1.0
    with numpy 2.5 crashes when positions are set from Python — checked 2026-12-07), the optimizer returns its own.
§4 SPECIFICATION
    SPARROW_TASKS; SPARROW_METHODS {key: name of Sparrow}; validate(molecule, calculation, constraints=());
    sparrow_script(molecule, calculation, constraints=()) -> str.
§6 CHECKS on scine-sparrow 3.1.0 (conda-forge linux-aarch64, 2026-12-07): DFTB3 of water = DFTB3/3ob of DFTB+ 25.1
    (−4.0709615123 vs −4.0709615121 Eh, and within 5e-9 Eh at displaced geometries); the dipole gradient against
    central differences of the dipole; the gradients of MNDO, AM1, RM1, PM3, PM6, DFTB0 and DFTB2 against central
    differences of the energy (agree to 1e-7) — but NOT that of DFTB3 (0.0119 vs 0.0152 Eh/bohr): DFTB3 is refused for
    optimizations and frequencies (its Hessian gave the bend of water 16 cm⁻¹ below that of DFTB+).
§7 TESTS tests/sextant/test_sparrow_inputs.py; the reader: tests/spectrum/test_sparrow_out.py.
"""

from azimuth.core import FREQ_TASK, TDDFT_TASK, file_base, task_keywords
from azimuth.core_bases import SPARROW_METHODS
from azimuth.i18n import tr
from modules.sextant.dftb_inputs import SETS

SPARROW_TASKS = ('Энергия', 'Оптимизация', 'Оптимизация + частоты', FREQ_TASK, TDDFT_TASK)
DFTB_SET = {'DFTB0 (mio)': 'mio', 'DFTB2 (mio)': 'mio', 'DFTB3 (3ob)': '3ob'}


def validate(molecule, calculation, constraints=()):
    c = calculation
    c.validate(molecule)
    if c.task not in SPARROW_TASKS:
        raise ValueError(tr('Эту задачу для Sparrow Секстант пока не пишет — выберите ORCA или xtb.'))
    if c.method not in SPARROW_METHODS:
        raise ValueError(tr('В Sparrow здесь методы MNDO, AM1, RM1, PM3, PM6 и DFTB0, DFTB2, DFTB3.'))
    if c.method in DFTB_SET:
        elements = SETS[DFTB_SET[c.method]]
        missing = sorted({a.symbol for a in molecule.atoms if a.symbol != 'X'} - set(elements))
        if missing:
            raise ValueError(tr('В наборе параметров {} нет элементов: {} — есть {}.').format(
                DFTB_SET[c.method], ', '.join(missing), ', '.join(sorted(elements))))
    if c.solvent:
        raise ValueError(tr('В Sparrow растворитель здесь не пишется — считайте в газе или выберите MOPAC (COSMO).'))
    if c.dispersion:
        raise ValueError(tr('Дисперсионной поправки к методам Sparrow здесь нет — выберите «нет».'))
    if getattr(c, 'ts', False):
        raise ValueError(tr('Переходное состояние Sparrow здесь не ищет — выберите ORCA или xtb.'))
    if c.extra.strip():
        raise ValueError(tr('Свои ключевые слова к Sparrow не добавляются: это скрипт Python — правьте его прямо в окне '
                            'входного файла.'))
    if getattr(c, 'isotopes', ''):
        raise ValueError(tr('Изотопы здесь пишутся для ORCA и Psi4, не для Sparrow.'))
    if c.method == 'DFTB3 (3ob)' and c.task in ('Оптимизация', 'Оптимизация + частоты', FREQ_TASK):
        # the gradient of DFTB3 in Sparrow 3.1.0 is not that of its energy (water: 0.0119 vs 0.0152 Eh/bohr by central
        # differences, 2026-12-07) — its geometries and frequencies would be wrong; its energy is that of DFTB+
        raise ValueError(tr('Градиент DFTB3 в Sparrow 3.1 не согласован с его энергией — геометрию и частоты DFTB3 '
                            'считайте в DFTB+ (энергию и спектр Sparrow даёт верно).'))
    if c.task == TDDFT_TASK and c.multiplicity != 1:
        raise ValueError(tr('Возбуждённые состояния Sparrow здесь считает для синглетного основного состояния.'))
    if constraints and 'Opt' in task_keywords(c) and any(kind != 'C' for kind, _ in constraints):
        raise ValueError(tr('В Sparrow здесь можно закрепить только атомы — связи, углы и двугранные углы нет.'))


def sparrow_script(molecule, calculation, constraints=()):
    c = calculation
    validate(molecule, c, constraints)
    keywords = task_keywords(c)
    optimize = 'Opt' in keywords
    atoms = [a for a in molecule.atoms if a.symbol != 'X']
    fixed = sorted({i for kind, idx in constraints if kind == 'C' for i in idx}) if optimize else []
    settings = {
        'method': SPARROW_METHODS[c.method], 'key': c.method, 'charge': c.charge, 'multiplicity': c.multiplicity,
        'unrestricted': c.multiplicity != 1, 'optimize': optimize, 'frequencies': 'Freq' in keywords,
        'excited': c.task == TDDFT_TASK, 'states': int(c.states), 'triplets': bool(c.triplets),
        'max_cycles': int(c.max_cycles) or 300, 'tight': c.opt_conv == 'tight', 'fixed': fixed,
        'cores': max(1, int(c.cores)), 'base': file_base(molecule, c, 'sparrow'),
    }
    lines = '\n'.join(f'{a.symbol} {a.x:.8f} {a.y:.8f} {a.z:.8f}' for a in atoms)
    title = f"{settings['base']} · {c.task}"
    return SCRIPT.format(title=title.replace('\n', ' '), settings=repr(settings), atoms=lines, count=len(atoms))


SCRIPT = '''# Azimuth (Sextant): a SCINE Sparrow job — {title}
# The lines «@@AZIMUTH {{json}}» are what Spectrum reads.
import json
import os
import re
import subprocess
import sys

SETTINGS = {settings}
ATOMS = """{count}
Azimuth
{atoms}
"""
BOHR = 0.529177210903


def say(kind, **fields):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **fields)), flush=True)


def angstrom(structure):
    return [[str(e).split('.')[-1], *[round(x * BOHR, 8) for x in p]]
            for e, p in zip(structure.elements, structure.positions.tolist())]


def calculator(su, structure):
    calc = su.core.get_calculator(SETTINGS['method'], 'Sparrow')
    calc.log = su.core.Log.silent()
    values = {{'molecular_charge': SETTINGS['charge'], 'spin_multiplicity': SETTINGS['multiplicity'],
              'spin_mode': 'unrestricted' if SETTINGS['unrestricted'] else 'restricted',
              'self_consistence_criterion': 1e-9, 'max_scf_iterations': 500}}
    known = set(calc.settings.keys())  # DFTB0 has no SCF: no criterion, no iterations
    for key, value in values.items():
        if key in known:
            calc.settings[key] = value
    calc.structure = structure
    return calc


def optimize(su, calc):
    values = {{'convergence_max_iterations': SETTINGS['max_cycles']}}
    if SETTINGS['tight']:
        values.update(convergence_gradient_max_coefficient=1e-5, convergence_gradient_rms=2e-6,
                      convergence_step_max_coefficient=2e-5, convergence_step_rms=1e-4, convergence_delta_value=1e-8)
    if SETTINGS['fixed']:  # fixed atoms only in Cartesian coordinates; the forces on them never vanish, so the gradient
        # criteria cannot be met: the change of the energy and the step decide (2 of the criteria; water AM1, 2026-12-07:
        # 100 cycles without, 10 with it)
        values.update(geoopt_constrained_atoms=SETTINGS['fixed'], geoopt_coordinate_system='cartesian',
                      convergence_requirement=2)
    steps = []

    def step(cycle, energy, structure):
        steps.append(cycle)
        say('step', cycle=int(cycle), energy=float(energy), atoms=angstrom(structure))

    result = su.geometry_optimize(calc, su.core.Log.silent(), su.Optimizer.Bfgs, step, su.Settings('geoopt', values))
    if len(steps) < SETTINGS['max_cycles']:
        say('optimized', cycles=len(steps))
    return result


def excited(structure):
    """The excited states by the program sparrow of this prefix (NDDO-CIS or TD-DFTB) and its printed table."""
    path = 'azimuth_excited.xyz'
    with open(path, 'w', encoding='utf-8') as f:
        rows = angstrom(structure)
        f.write(f'{{len(rows)}}\\nAzimuth\\n' + '\\n'.join(' '.join(str(x) for x in r) for r in rows) + '\\n')
    program = os.path.join(os.path.dirname(sys.executable), 'sparrow')
    argv = [program, '-x', path, '-M', SETTINGS['method'], '-c', str(SETTINGS['charge']), '-s',
            str(SETTINGS['multiplicity']), '-E', '-r', str(SETTINGS['states']), '-b',
            'both' if SETTINGS['triplets'] else 'singlet']
    done = subprocess.run(argv, capture_output=True, text=True, encoding='utf-8', errors='replace')
    print(done.stdout, flush=True)
    if done.returncode != 0:
        raise RuntimeError('sparrow -E: ' + (done.stderr.strip() or done.stdout.strip())[-500:])
    states, multiplicity = [], 1
    lines = done.stdout.splitlines()
    for k, line in enumerate(lines):
        if line.startswith('Singlet electronic transitions'):
            multiplicity = 1
        elif line.startswith('Triplet electronic transitions'):
            multiplicity = 3
        found = re.match(r'Vertical excitation energy \\d+:\\s+(\\S+) au\\s+(\\S+) eV', line)
        if found and k + 2 < len(lines):
            fosc = float(lines[k + 2].split()[-1])
            states.append({{'energy_ev': float(found.group(2)), 'fosc': fosc if multiplicity == 1 else 0.0,
                            'multiplicity': multiplicity}})
    say('excitations', method='NDDO-CIS' if not SETTINGS['method'].startswith('DFTB') else 'TD-DFTB', states=states)


def main():
    os.environ.setdefault('OMP_NUM_THREADS', str(SETTINGS['cores']))
    import scine_utilities as su
    import scine_sparrow  # noqa: F401 — registers the calculators of Sparrow

    import glob
    meta = sorted(glob.glob(os.path.join(sys.prefix, 'conda-meta', 'scine-sparrow-[0-9]*.json')))
    found = os.path.basename(meta[-1]).split('-')[2] if meta else ''  # scine-sparrow-3.1.0-<build>.json
    say('start', program='Sparrow', version=found, method=SETTINGS['key'], task=SETTINGS)
    with open('azimuth_input.xyz', 'w', encoding='utf-8') as f:
        f.write(ATOMS)
    structure = su.io.read('azimuth_input.xyz')[0]
    say('geometry', atoms=angstrom(structure))
    calc = calculator(su, structure)
    if SETTINGS['optimize']:
        structure = optimize(su, calc)
        calc = calculator(su, structure)
    wanted = [su.Property.Energy, su.Property.AtomicCharges, su.Property.Dipole]
    if SETTINGS['frequencies']:
        wanted += [su.Property.Hessian, su.Property.DipoleGradient]
    calc.set_required_properties(wanted)
    result = calc.calculate()
    say('energy', energy=float(result.energy), atoms=angstrom(structure))
    if result.atomic_charges is not None:
        say('charges', mulliken=[float(q) for q in result.atomic_charges])
    if result.dipole is not None:
        say('dipole', au=[float(x) for x in result.dipole.tolist()])
    if SETTINGS['frequencies']:
        say('hessian', atoms=angstrom(structure), hessian=[float(x) for x in result.hessian.ravel().tolist()],
            dipole_gradient=[float(x) for x in result.dipole_gradient.ravel().tolist()])
    if SETTINGS['excited']:
        excited(structure)
    say('done')


try:
    main()
except Exception as exc:  # noqa: BLE001 — the reason goes to the output for Spectrum and the doctor
    say('error', type=type(exc).__name__, message=str(exc)[-1000:])
    raise
'''
