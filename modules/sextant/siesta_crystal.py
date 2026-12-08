"""The calculation of a crystal in SIESTA (0.369.0): a Python script that writes the fdf of the cell and runs SIESTA.

§1 THEORY
    SIESTA — norm-conserving pseudopotentials (PseudoDojo NC SR PBE v0.4.1 in psml, those of the molecules:
    siesta_inputs.ELEMENTS) and numerical atomic orbitals (PAO.BasisSize DZP), the density on a real-space mesh
    (MeshCutoff, MESH Ry). The cell of the crystal (LatticeVectors, Å) with the atoms in fractions, the k-points a
    Monkhorst–Pack grid (that of Quantum ESPRESSO: qe_inputs.grid_of). The occupations: Fermi–Dirac at the electronic
    temperature of degauss (a metal), Methfessel–Paxton for «mv» (SIESTA has no cold smearing); an insulator at the
    default 300 K. The functional PBE only (the pseudopotentials are PBE), no dispersion in this build. The energy —
    «siesta: Total =» (eV; comparable only between SIESTA runs with the same pseudopotentials and basis), the pressure —
    «siesta: Pressure (total)» (kbar, positive when the cell would grow, as in pw.x), the levels from <label>.EIG
    (the Fermi level of a metal; the highest occupied and the lowest empty level of an insulator).
§2 ALGORITHM
    validate the options; siesta_crystal_script(crystal, task, options, spacing) — SETTINGS and the script; the script
    writes crystal.fdf, copies the psml of each species, runs SIESTA once (MD.TypeOfRun Broyden; MD.VariableCell for
    «Оптимизация с ячейкой», MD.TargetPressure the external pressure) and reads its output line by line as it comes:
    each «siesta: Pressure (total)» ends a geometry — a record cell_step (the energy, the cell, the fractions, the
    pressure, the largest force); at the end the record result (converged when SIESTA wrote «Relaxed», or the task an
    energy), done; error with the reason. The records are those of gpaw_crystal (one reader: readers/gpaw_crystal.py).
§4 SPECIFICATION TASKS; INPUT; OUTPUT; MESH; validate(crystal, task, options); siesta_crystal_script(crystal, task,
    options, spacing) -> str.
§6 CHECKS SIESTA 5.4.2 (conda-forge, linux-aarch64, 2026-12-08): Si — a = 5.481 Å, gap 0.60 eV (PBE/DZP; PW: 5.47,
    0.6); NaCl — an insulator, gap 5.15 eV.
§7 TESTS tests/sextant/test_siesta_crystal.py.
"""

from azimuth.i18n import tr

TASKS = {'Энергия': 'scf', 'Оптимизация атомов': 'relax', 'Оптимизация с ячейкой': 'vc-relax'}
INPUT, OUTPUT = 'azimuth.py', 'siesta.out'
MESH = 300  # Ry
RY_EV = 13.605693122994
RYBOHR_EVA = 25.71104309541616  # Ry/bohr → eV/Å


def validate(crystal, task, options):
    from modules.compass.chemistry import crystal as cr
    from modules.sextant.siesta_inputs import ELEMENTS

    o = options
    if task not in TASKS:
        raise ValueError(tr('SIESTA: задачу «{}» для кристалла Секстант пока не пишет — выберите Quantum ESPRESSO.')
                         .format(tr(task)))
    if o.vdw:
        raise ValueError(tr('SIESTA: дисперсионной поправки в этой сборке нет — выберите «нет».'))
    if o.hubbard:
        raise ValueError(tr('SIESTA: DFT+U здесь не пишется — выберите Quantum ESPRESSO.'))
    if o.magnetic:
        raise ValueError(tr('SIESTA: антиферромагнитный порядок здесь не пишется — выберите Quantum ESPRESSO.'))
    if TASKS[task] == 'vc-relax' and o.dofree:
        raise ValueError(tr('SIESTA: оптимизирует всю ячейку — выберите «вся ячейка».'))
    missing = sorted({a[0] for a in cr.unit_cell(crystal) if a[0] != 'X'} - ELEMENTS)
    if missing:
        raise ValueError(tr('Для SIESTA нет псевдопотенциала элемента: ') + ', '.join(missing))


def siesta_crystal_script(crystal, task, options, spacing, qpoints=None):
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
        'kpts': list(grid), 'metal': metal, 'smearing': 'MP' if o.smearing == 'mv' else 'FD',
        'temperature_ry': float(o.degauss), 'spin': bool(o.spin), 'magnetization': float(o.magnetization),
        'charge': float(o.charge), 'mesh': MESH, 'fmax': (o.forces * RYBOHR_EVA) if o.forces else 0.04,
        'pressure_gpa': float(o.external or 0.0), 'steps': 200, 'cores': max(1, int(getattr(o, 'cores', 1) or 1)),
    }
    title = f"{crystal.title or 'crystal'} · {tr(task)}"
    return SCRIPT.format(title=' '.join(title.split()), settings=repr(settings))


SCRIPT = '''# Azimuth (Compass, crystal): a SIESTA job — {title}
# The script writes crystal.fdf and runs SIESTA; its output goes on here, the lines «@@AZIMUTH {{json}}» are what
# Azimuth reads.
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SETTINGS = {settings}
HARTREE = 27.211386245988  # eV
Z = {{s: k + 1 for k, s in enumerate(
    'H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb '
    'Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au '
    'Hg Tl Pb Bi Po At Rn'.split())}}
NUMBER = r'[-+]?\\d+\\.?\\d*(?:[eE][-+]?\\d+)?'
LABEL = 'crystal'


def say(kind, **fields):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **fields)), flush=True)


def tools():
    prefix = Path(sys.executable).resolve().parent.parent
    program = os.environ.get('SIESTA_PROGRAM') or shutil.which('siesta', path=str(prefix / 'bin')) or 'siesta'
    pseudos = Path(os.environ.get('SIESTA_PP_PATH') or prefix / 'share' / 'azimuth-pseudos')
    return program, pseudos


def fdf(symbols):
    species = sorted(set(symbols), key=symbols.index)
    k = SETTINGS['kpts']
    lines = [f'SystemName {{LABEL}}', f'SystemLabel {{LABEL}}', f'NumberOfAtoms {{len(symbols)}}',
             f'NumberOfSpecies {{len(species)}}', '%block ChemicalSpeciesLabel']
    lines += [f' {{n + 1}} {{Z[s]}} {{s}}' for n, s in enumerate(species)]
    lines += ['%endblock ChemicalSpeciesLabel', 'LatticeConstant 1.0 Ang', '%block LatticeVectors']
    lines += [' ' + ' '.join(f'{{x:.10f}}' for x in row) for row in SETTINGS['cell']]
    lines += ['%endblock LatticeVectors', 'AtomicCoordinatesFormat Fractional',
              '%block AtomicCoordinatesAndAtomicSpecies']
    lines += [f' {{a[1]:.10f}} {{a[2]:.10f}} {{a[3]:.10f}} {{species.index(a[0]) + 1}}' for a in SETTINGS['atoms']]
    lines += ['%endblock AtomicCoordinatesAndAtomicSpecies', '%block kgrid_Monkhorst_Pack',
              f' {{k[0]}} 0 0 0.0', f' 0 {{k[1]}} 0 0.0', f' 0 0 {{k[2]}} 0.0', '%endblock kgrid_Monkhorst_Pack',
              'PAO.BasisSize DZP', f'MeshCutoff {{SETTINGS["mesh"]}} Ry', 'XC.functional GGA', 'XC.authors PBE',
              f'NetCharge {{SETTINGS["charge"]}}', 'MaxSCFIterations 300', 'DM.Tolerance 1.0e-5', 'WriteCoorStep true',
              'MD.TypeOfRun Broyden']
    if SETTINGS['metal']:
        lines += [f'OccupationFunction {{SETTINGS["smearing"]}}',
                  f'ElectronicTemperature {{SETTINGS["temperature_ry"]:.6f}} Ry']
    if SETTINGS['spin']:
        lines += ['Spin polarized']
        if SETTINGS['magnetization']:
            lines += ['%block DM.InitSpin'] + [f' {{n + 1}} {{2 * SETTINGS["magnetization"]:+.3f}}'
                                              for n in range(len(symbols))] + ['%endblock DM.InitSpin']
    if SETTINGS['task'] == 'scf':  # VariableCell: the stress is computed, no step is made
        lines += ['MD.Steps 0', 'MD.VariableCell true']
    else:
        lines += [f'MD.Steps {{SETTINGS["steps"]}}', f'MD.MaxForceTol {{SETTINGS["fmax"]}} eV/Ang']
    if SETTINGS['task'] == 'vc-relax':
        lines += ['MD.VariableCell true', 'MD.MaxStressTol 0.1 GPa',
                  f'MD.TargetPressure {{SETTINGS["pressure_gpa"]}} GPa']
    return '\\n'.join(lines) + '\\n'


def last(pattern, text):
    found = re.findall(pattern, text)
    return found[-1] if found else None


def geometry(block, symbols, cell, fractions):
    """The cell and the fractions printed last in this piece of the output (else those before)."""
    head = 'outcell: Unit cell vectors (Ang):'
    if head in block:
        rows = block.rsplit(head, 1)[1].strip().splitlines()[:3]
        cell = [[float(x) for x in r.split()[:3]] for r in rows]
    for name in ('outcoor: Relaxed atomic coordinates (fractional):', 'outcoor: Atomic coordinates (fractional):'):
        if name in block:
            rows = block.rsplit(name, 1)[1].strip().splitlines()[:len(symbols)]
            fractions = [[float(x) for x in r.split()[:3]] for r in rows]
            break
    return cell, fractions


def state(block, symbols, cell, fractions):
    cell, fractions = geometry(block, symbols, cell, fractions)
    energy = last(r'siesta: E_KS\\(eV\\) =\\s*(' + NUMBER + ')', block)
    pressure = last(r'siesta: Pressure \\(total\\):\\s*(' + NUMBER + ')', block)
    force = last(r'\\n\\s+Max\\s+(' + NUMBER + r')\\s*\\n', block)
    return cell, fractions, {{'energy': float(energy) / HARTREE if energy else None, 'cell': cell,
                             'atoms': [[s, *f] for s, f in zip(symbols, fractions)],
                             'pressure': float(pressure) if pressure else 0.0, 'fmax': float(force) if force else 0.0}}


def levels(output):
    out = {{}}
    path = Path(LABEL + '.EIG')
    if not path.is_file():
        return out
    words = path.read_text().split()
    fermi = float(words[0])
    bands, spins, points = int(words[1]), int(words[2]), int(words[3])
    values, k = [], 4
    for _ in range(points):
        k += 1  # the index of the point
        values += [float(x) for x in words[k:k + bands * spins]]
        k += bands * spins
    if SETTINGS['metal']:
        out['fermi'] = fermi
    else:
        below, above = [v for v in values if v <= fermi], [v for v in values if v > fermi]
        if below and above:
            out['highest'], out['lowest'] = max(below), min(above)
    if SETTINGS['spin']:
        moment = last(r'spin moment: S , \\{{S\\}} =\\s*(' + NUMBER + ')', output) or last(
            r'Total spin polarization \\(Qup-Qdown\\)\\s*=?\\s*(' + NUMBER + ')', output)
        if moment is not None:
            out['magnetization'] = float(moment)
    return out


def main():
    os.environ.setdefault('OMP_NUM_THREADS', str(SETTINGS['cores']))
    program, pseudos = tools()
    symbols = [a[0] for a in SETTINGS['atoms']]
    say('start', program='SIESTA', version=siesta_version(program), task=SETTINGS['task'], kpts=SETTINGS['kpts'],
        mesh=SETTINGS['mesh'], xc='PBE')
    Path(LABEL + '.fdf').write_text(fdf(symbols), encoding='utf-8')
    for s in set(symbols):
        source = pseudos / f'{{s}}.psml'
        if not source.is_file():
            raise FileNotFoundError(f'no pseudopotential {{source}}')
        if not Path(f'{{s}}.psml').is_file():
            shutil.copy(source, f'{{s}}.psml')
    cell, fractions = SETTINGS['cell'], [a[1:] for a in SETTINGS['atoms']]
    text, block, cycle, found = [], [], 0, None
    with open(LABEL + '.fdf', encoding='utf-8') as given:
        process = subprocess.Popen([program], stdin=given, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                   errors='replace')
        for line in process.stdout:
            print(line, end='', flush=True)
            text.append(line)
            block.append(line)
            if line.startswith('siesta: Pressure (total):'):
                cycle += 1
                cell, fractions, found = state(''.join(block), symbols, cell, fractions)
                if SETTINGS['task'] != 'scf':
                    say('cell_step', cycle=cycle, **found)
                block = []
        code = process.wait()
    output = ''.join(text)
    if code != 0 or 'siesta:         Total =' not in output:
        raise RuntimeError(f'SIESTA ended with code {{code}}: ' + ' '.join(output.split())[-600:])
    cell, fractions = geometry(''.join(block), symbols, cell, fractions)
    total = float(last(r'siesta:\\s+Total =\\s*(' + NUMBER + ')', output)) / HARTREE
    final = dict(found or state(output, symbols, cell, fractions)[2])
    final.update(energy=total, cell=cell, atoms=[[s, *f] for s, f in zip(symbols, fractions)])
    converged = SETTINGS['task'] == 'scf' or 'outcoor: Relaxed atomic coordinates' in output
    say('result', converged=bool(converged), **final, **levels(output))
    for junk in list(Path('.').glob('INPUT_TMP.*')) + list(Path('.').glob('fdf.*.log')):
        try:
            junk.unlink()
        except OSError:
            pass
    say('done')


def siesta_version(program):
    try:
        said = subprocess.run([program, '--version'], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL)
        found = re.search(r'Version\\s*:\\s*(\\d+\\.\\d+\\.\\d+)', said.stdout + said.stderr)
        if found:
            return found.group(1)
    except (OSError, subprocess.SubprocessError):
        pass
    for meta in sorted((Path(program).resolve().parent.parent / 'conda-meta').glob('siesta-*.json')):
        found = re.match(r'siesta-(\\d+\\.\\d+\\.\\d+)-', meta.name)
        if found:
            return found.group(1)
    return ''


try:
    main()
except Exception as exc:  # noqa: BLE001 — the reason goes to the output
    say('error', type=type(exc).__name__, message=str(exc)[-1000:])
    raise
'''
