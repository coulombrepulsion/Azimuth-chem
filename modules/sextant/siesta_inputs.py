"""The job of SIESTA Sextant writes (0.367.0): a Python script that writes the fdf files and runs SIESTA.

§1 THEORY
    SIESTA (GPL) — DFT with norm-conserving pseudopotentials and numerical atomic orbitals (PAO.BasisSize SZP or DZP,
    the orbitals made by SIESTA from the pseudopotentials), the density on a real-space mesh (MeshCutoff). A molecule
    is put in a cubic cell with VACUUM Å on every side (SIESTA is periodic; at the Γ point). The pseudopotentials are
    those of PseudoDojo NC SR PBE v0.4.1 «standard» in psml (H–Rn without the lanthanides; installed with SIESTA —
    install_tools.SIESTA_PSEUDOS), so the functional is PBE (GGA). The conda-forge build of SIESTA 5.4.2 has no DFT-D3
    («Need to compile with DFTD3 support») — no dispersion; no solvent here.
§2 ALGORITHM
    validate: SIESTA_TASKS, the method PBE, the «bases» of SIESTA_BASES; fixed atoms only (Geometry.Constraints).
    siesta_script: SETTINGS and ATOMS (Å) at its top; the script prints the records «@@AZIMUTH {json}» of the PySCF
    script. The optimization — one run of SIESTA (MD.TypeOfRun Broyden, MD.MaxForceTol, WriteCoorStep: the
    coordinates of every move), its output printed as it comes; the steps — E_KS and the coordinates of each move;
    converged when SIESTA wrote «outcoor: Relaxed atomic coordinates». The frequencies — central differences of the
    forces and the dipole (±DISPLACEMENT Å, one SCF run each, the density matrix of the reference reused), the Hessian
    mass-weighted (SETTINGS['masses'] — those of Spectrum, analysis/thermo.MASSES), the translations and rotations
    projected out (as readers/dftb_out.harmonic); IR = 974.864·|dμ/dQ|² km/mol. The energy — «siesta: Total =» (eV →
    Eh; a pseudopotential energy, comparable only between SIESTA runs with the same pseudopotentials); the charges —
    Hirshfeld; the dipole — «Electric dipole (a.u.)».
    The program and the pseudopotentials are found next to the Python that runs the script (sys.executable: bin/siesta,
    share/azimuth-pseudos/), or by SIESTA_PROGRAM and SIESTA_PP_PATH.
§4 SPECIFICATION SIESTA_TASKS; VACUUM; DISPLACEMENT; validate(molecule, calculation, constraints=());
    siesta_script(molecule, calculation, constraints=()) -> str.
§6 CHECKS on SIESTA 5.4.2 (conda-forge, nompi, linux-aarch64, 2026-12-08): water PBE/DZP with the psml of PseudoDojo:
    the optimization, the Hirshfeld charges and the dipole (tests/data/siesta).
§7 TESTS tests/sextant/test_siesta_inputs.py; the reader: tests/spectrum/test_siesta_out.py.
"""

from azimuth.core import FREQ_TASK, file_base, task_keywords
from azimuth.core_bases import SIESTA_BASES, SIESTA_METHODS
from azimuth.i18n import tr

SIESTA_TASKS = ('Энергия', 'Оптимизация', 'Оптимизация + частоты', FREQ_TASK)
VACUUM = 6.0  # Å on every side of the molecule in the cubic cell
DISPLACEMENT = 0.01  # Å, the step of the central differences of the frequencies


def _elements():
    """The elements of PseudoDojo NC SR PBE v0.4.1 «standard» in psml (modules/sextant/data/siesta_pseudos.json):
    H–Rn without Ce–Yb and At."""
    import json
    from pathlib import Path

    data = json.loads((Path(__file__).parent / 'data' / 'siesta_pseudos.json').read_text(encoding='utf-8'))
    return frozenset(data['files'])


ELEMENTS = _elements()


def validate(molecule, calculation, constraints=()):
    c = calculation
    c.validate(molecule)
    if c.task not in SIESTA_TASKS:
        raise ValueError(tr('Эту задачу для SIESTA Секстант пока не пишет — выберите ORCA.'))
    if c.method not in SIESTA_METHODS:
        raise ValueError(tr(f'В SIESTA нет метода {c.method} — выберите другой.'))
    if c.basis not in SIESTA_BASES:
        raise ValueError(tr(f'В SIESTA нет базиса {c.basis} — выберите другой.'))
    missing = sorted({a.symbol for a in molecule.atoms if a.symbol != 'X'} - ELEMENTS)
    if missing:
        raise ValueError(tr('Для SIESTA нет псевдопотенциала элемента: ') + ', '.join(missing))
    if c.solvent:
        raise ValueError(tr('Для SIESTA растворитель здесь не пишется — расчёт в газе.'))
    if c.dispersion:
        raise ValueError(tr('Дисперсионной поправки в этой сборке SIESTA нет — выберите «нет».'))
    if getattr(c, 'relativistic', ''):
        raise ValueError(tr('Релятивистские поправки здесь пишутся для ORCA, не для SIESTA.'))
    if getattr(c, 'element_basis', ''):
        raise ValueError(tr('Свои базисы элементов здесь пишутся для ORCA и Psi4, не для SIESTA.'))
    if getattr(c, 'isotopes', ''):
        raise ValueError(tr('Изотопы здесь пишутся для ORCA и Psi4, не для SIESTA.'))
    if c.extra.strip():
        raise ValueError(tr('Свои ключевые слова к SIESTA не добавляются: это скрипт Python — правьте его прямо в окне '
                            'входного файла.'))
    if getattr(c, 'ts', False):
        raise ValueError(tr('Переходное состояние SIESTA здесь не ищет — выберите ORCA.'))
    if constraints and 'Opt' in task_keywords(c):
        if any(kind != 'C' for kind, _ in constraints):
            raise ValueError(tr('В SIESTA здесь закрепляются только атомы, не связи и углы.'))


def siesta_script(molecule, calculation, constraints=()):
    from modules.spectrum.analysis.thermo import MASSES, _mass

    c = calculation
    validate(molecule, c, constraints)
    keywords = task_keywords(c)
    optimize = 'Opt' in keywords
    atoms = [a for a in molecule.atoms if a.symbol != 'X']
    settings = {
        'method': c.method, 'basis': c.basis, 'size': SIESTA_BASES[c.basis], 'xc': SIESTA_METHODS[c.method],
        'charge': c.charge, 'multiplicity': c.multiplicity, 'cores': max(1, int(c.cores)), 'vacuum': VACUUM,
        'mesh': 300, 'optimize': optimize, 'frequencies': 'Freq' in keywords, 'max_cycles': int(c.max_cycles) or 300,
        'fmax': 0.01 if c.opt_conv == 'tight' else 0.04, 'step': DISPLACEMENT,
        'fixed': sorted({a for kind, group in constraints if kind == 'C' for a in group}) if optimize else [],
        'masses': [MASSES[a.symbol] if a.symbol in MASSES else _mass(a.symbol, []) for a in atoms],
        'base': file_base(molecule, c, 'siesta'),
    }
    lines = '\n'.join(f'{a.symbol} {a.x:.8f} {a.y:.8f} {a.z:.8f}' for a in atoms)
    title = f"{settings['base']} · {c.task}"
    return SCRIPT.format(title=title.replace('\n', ' '), settings=repr(settings), atoms=lines)


SCRIPT = '''# Azimuth (Sextant): a SIESTA job — {title}
# The script writes the fdf files and runs SIESTA; the lines «@@AZIMUTH {{json}}» are what Spectrum reads.
import json
import os
import re
import shutil
import subprocess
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
Z = {{s: k + 1 for k, s in enumerate(
    'H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb '
    'Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au '
    'Hg Tl Pb Bi Po At Rn'.split())}}
NUMBER = r'[-+]?\\d+\\.?\\d*(?:[eE][-+]?\\d+)?'


def say(kind, **fields):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **fields)), flush=True)


def tools():
    """The program and the folder of the pseudopotentials: next to this Python, or given."""
    prefix = Path(sys.executable).resolve().parent.parent
    program = os.environ.get('SIESTA_PROGRAM') or shutil.which('siesta', path=str(prefix / 'bin')) or 'siesta'
    pseudos = Path(os.environ.get('SIESTA_PP_PATH') or prefix / 'share' / 'azimuth-pseudos')
    return program, pseudos


def frame_of(xyz):
    """(edge of the cubic cell, the centre of the molecule) — kept for the displaced runs of the frequencies, so that
    the dipole of an ion has one origin."""
    span = max(max(p[a] for p in xyz) - min(p[a] for p in xyz) for a in range(3))
    return max(12.0, span + 2 * SETTINGS['vacuum']), [sum(p[a] for p in xyz) / len(xyz) for a in range(3)]


def fdf(label, symbols, xyz, kind, extra=(), frame=None):
    species = sorted(set(symbols), key=symbols.index)
    edge, centre = frame or frame_of(xyz)
    lines = [f'SystemName {{SETTINGS["base"]}}', f'SystemLabel {{label}}', f'NumberOfAtoms {{len(symbols)}}',
             f'NumberOfSpecies {{len(species)}}', '%block ChemicalSpeciesLabel']
    lines += [f' {{k + 1}} {{Z[s]}} {{s}}' for k, s in enumerate(species)]
    lines += ['%endblock ChemicalSpeciesLabel', f'LatticeConstant {{edge:.4f}} Ang', '%block LatticeVectors',
              ' 1.0 0.0 0.0', ' 0.0 1.0 0.0', ' 0.0 0.0 1.0', '%endblock LatticeVectors', 'AtomicCoordinatesFormat Ang',
              '%block AtomicCoordinatesAndAtomicSpecies']
    lines += [f' {{p[0] - centre[0] + edge / 2:.8f}} {{p[1] - centre[1] + edge / 2:.8f}} {{p[2] - centre[2] + edge / 2:.8f}} '
              f'{{species.index(s) + 1}}' for s, p in zip(symbols, xyz)]
    lines += ['%endblock AtomicCoordinatesAndAtomicSpecies', f'PAO.BasisSize {{SETTINGS["size"]}}',
              f'MeshCutoff {{SETTINGS["mesh"]}} Ry', 'XC.functional GGA', f'XC.authors {{SETTINGS["xc"]}}',
              f'NetCharge {{SETTINGS["charge"]}}', 'MaxSCFIterations 300', 'DM.Tolerance 1.0e-5',
              'Write.HirshfeldPop true', f'MD.TypeOfRun {{kind}}']
    if SETTINGS['multiplicity'] > 1:
        # the mixing gentler: the fixed spin of OH oscillated for 220 cycles with the default 0.25 (2026-12-08)
        lines += ['Spin polarized', 'Spin.Fix true', f'Spin.Total {{SETTINGS["multiplicity"] - 1}}',
                  'SCF.Mixer.Weight 0.05', 'SCF.Mixer.History 10']
    lines += list(extra)
    return '\\n'.join(lines) + '\\n', [edge / 2 - c for c in centre]


def run(label, symbols, xyz, kind='CG', extra=(), show=False, frame=None):
    program, pseudos = tools()
    text, shift = fdf(label, symbols, xyz, kind, extra, frame)
    Path(label + '.fdf').write_text(text, encoding='utf-8')
    for s in set(symbols):  # the pseudopotential of each species, as SIESTA looks for it: <symbol>.psml here
        source = pseudos / f'{{s}}.psml'
        if not source.is_file():
            raise FileNotFoundError(f'no pseudopotential {{source}}')
        if not Path(f'{{s}}.psml').is_file():
            shutil.copy(source, f'{{s}}.psml')
    with open(label + '.fdf', encoding='utf-8') as given, open(label + '.out', 'w', encoding='utf-8') as out:
        done = subprocess.run([program], stdin=given, stdout=out, stderr=subprocess.STDOUT)
    output = Path(label + '.out').read_text(encoding='utf-8', errors='replace')
    for junk in list(Path('.').glob('INPUT_TMP.*')) + list(Path('.').glob('fdf.*.log')):  # one per run of SIESTA
        try:
            junk.unlink()
        except OSError:
            pass
    if show:
        print(output, flush=True)
    if done.returncode != 0 or 'siesta:         Total =' not in output:
        tail = ' '.join(output.split())[-600:]
        raise RuntimeError(f'SIESTA ended with code {{done.returncode}}: {{tail}}')
    return output, shift


def total(output):
    return float(re.findall(r'siesta:\\s+Total =\\s*(' + NUMBER + ')', output)[-1]) / HARTREE


def dipole(output):
    found = re.findall(r'Electric dipole \\(a\\.u\\.\\)\\s*=\\s*(' + NUMBER + r')\\s+(' + NUMBER + r')\\s+(' + NUMBER + ')',
                       output)
    return [float(x) for x in found[-1]] if found else None


def forces(label, n):
    rows = Path(label + '.FA').read_text().split()[1:]
    return [[float(rows[4 * k + j]) for j in (1, 2, 3)] for k in range(n)]


def hirshfeld(output):
    block = output.rsplit('Hirshfeld Atomic Populations:', 1)
    if len(block) < 2:
        return None
    rows = []
    for line in block[1].splitlines()[2:]:
        parts = line.split()
        if len(parts) < 4 or not parts[0].isdigit():
            break
        rows.append(float(parts[1]))
    return rows


def steps(output, symbols, shift):
    energies = [float(x) / HARTREE for x in re.findall(r'siesta: E_KS\\(eV\\) =\\s*(' + NUMBER + ')', output)]
    frames = []
    for block in output.split('outcoor: Atomic coordinates (Ang):')[1:]:
        rows = [line.split() for line in block.strip().splitlines()[:len(symbols)]]
        frames.append([[s, *[round(float(r[a]) - shift[a], 8) for a in range(3)]] for s, r in zip(symbols, rows)])
    return list(zip(energies, frames))


def final_atoms(output, symbols, shift):
    for head in ('outcoor: Relaxed atomic coordinates (Ang):', 'outcoor: Final (unrelaxed) atomic coordinates (Ang):'):
        if head in output:
            rows = [line.split() for line in output.rsplit(head, 1)[1].strip().splitlines()[:len(symbols)]]
            return [[s, *[float(r[a]) - shift[a] for a in range(3)]] for s, r in zip(symbols, rows)]
    return None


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


def vibrations(symbols, xyz, reference):
    """Central differences of the forces (eV/Å) and the dipole (a.u.): the Hessian (Eh/bohr²) and dμ/dx (e)."""
    import numpy as np

    n, step = len(symbols), SETTINGS['step']
    hessian, born = np.zeros((3 * n, 3 * n)), np.zeros((3 * n, 3))
    reuse = ('DM.UseSaveDM true',)
    frame = frame_of(xyz)
    for i in range(n):
        for a in range(3):
            found = []
            for sign in (1, -1):
                moved = [list(p) for p in xyz]
                moved[i][a] += sign * step
                label = 'vib'
                if Path(reference + '.DM').is_file():
                    shutil.copy(reference + '.DM', label + '.DM')
                output, _ = run(label, symbols, moved, 'CG', ('MD.Steps 0',) + reuse, frame=frame)
                found.append((np.array(forces(label, n)).ravel(), np.array(dipole(output))))
            (f_plus, d_plus), (f_minus, d_minus) = found
            hessian[:, 3 * i + a] = -(f_plus - f_minus) / (2 * step) * BOHR ** 2 / HARTREE
            born[3 * i + a] = (d_plus - d_minus) / (2 * step / BOHR)
        print(f'Azimuth: atom {{i + 1}} of {{n}} displaced', flush=True)
    return harmonic(xyz, hessian, born)


def main():
    os.environ.setdefault('OMP_NUM_THREADS', str(SETTINGS['cores']))
    rows = [line.split() for line in ATOMS.strip().splitlines()]
    symbols, xyz = [r[0] for r in rows], [[float(x) for x in r[1:4]] for r in rows]
    program, pseudos = tools()
    say('start', program='SIESTA', version=siesta_version(program), method=SETTINGS['method'], basis=SETTINGS['basis'])
    say('geometry', atoms=[[s, *p] for s, p in zip(symbols, xyz)])
    label = 'main'
    if SETTINGS['optimize']:
        extra = [f'MD.Steps {{SETTINGS["max_cycles"]}}', f'MD.MaxForceTol {{SETTINGS["fmax"]}} eV/Ang',
                 'WriteCoorStep true']
        if SETTINGS['fixed']:
            extra += ['%block Geometry.Constraints',
                      ' atom ' + ' '.join(str(k + 1) for k in SETTINGS['fixed']), '%endblock Geometry.Constraints']
        output, shift = run(label, symbols, xyz, 'Broyden', extra, show=True)
        for cycle, (energy, atoms) in enumerate(steps(output, symbols, shift), 1):
            say('step', cycle=cycle, energy=energy, atoms=atoms)
        if 'outcoor: Relaxed atomic coordinates' in output:
            say('optimized', cycles=len(steps(output, symbols, shift)))
        final = final_atoms(output, symbols, shift)
        if final:
            xyz = [p[1:] for p in final]
    else:
        output, shift = run(label, symbols, xyz, 'CG', ('MD.Steps 0',), show=True)
    atoms = [[s, *[round(x, 8) for x in p]] for s, p in zip(symbols, xyz)]
    say('energy', energy=total(output), atoms=atoms)
    found = dipole(output)
    if found:
        say('dipole', au=found)
    charges = hirshfeld(output)
    if charges:
        say('charges', hirshfeld=charges)
    if SETTINGS['frequencies']:
        if SETTINGS['optimize']:  # the density matrix of the final geometry for the displaced runs
            run(label, symbols, xyz, 'CG', ('MD.Steps 0', 'DM.UseSaveDM true'), frame=frame_of(xyz))
        modes = vibrations(symbols, xyz, label)
        say('frequencies', atoms=atoms, modes=[{{'frequency': f, 'ir': i, 'vector': v}} for f, i, v in modes])
    say('done')


def siesta_version(program):
    """The version SIESTA prints, else that of its conda package (the build for macOS prints «#SIESTA_VERSION#»)."""
    try:
        said = subprocess.run([program, '--version'], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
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
except Exception as exc:  # noqa: BLE001 — the reason goes to the output for Spectrum and the doctor
    say('error', type=type(exc).__name__, message=str(exc)[-1000:])
    raise
'''
