"""The job of DFTB+ Sextant writes (0.360.0): a POSIX shell script that runs DFTB+ once or twice and its output.

§1 THEORY
    DFTB+ (dftbplus.org, LGPL) — density-functional tight binding: a minimal valence basis, the integrals tabulated
    in Slater–Koster files (.skf) of a parameter set, the repulsion fitted per element pair. DFTB2 (SCC-DFTB) with the
    set mio (C, H, N, O, P, S); DFTB3 with the set 3ob (Br, C, Ca, Cl, F, H, I, K, Mg, N, Na, O, P, S, Zn) — its full
    third order needs the Hubbard derivatives of each element and the damped H–X Coulomb with ζ = 4.00 (the README of
    3ob-3-1: «zeta = 4.00 … should be generally used for DFTB3/3OB»). D3(BJ) for DFTB3/3ob: a1 = 0.746, a2 = 4.191,
    s8 = 3.209 (s6 = 1; the same README). Both sets are CC-BY-SA 4.0 and their authors require the citation of
    their papers (README of each set; the references in SETS).
    Frequencies: DFTB+ «SecondDerivatives» writes hessian.out (the Cartesian Hessian, Eh/bohr²) and born.out (the
    Born charges ∂μ_α/∂x_kβ: row (k, β), column α — checked by central differences of the dipole of water,
    2026-12-07); the program «modes» prints IR in «a.u.» of its own, so Spectrum does the harmonic analysis itself
    (modules/spectrum/readers/dftb_out.py).
§2 ALGORITHM
    validate: the tasks DFTB_TASKS; the methods of DFTB_METHODS; the elements of the set; a closed shell (DFTB+
    needs spin constants for more — not written here); no solvent, no TS, no «Дополнительно»; D3(BJ) only with
    3ob; constraints — fixed atoms only (MovedAtoms). dftb_script: one script — each stage writes dftb_in.hsd by a
    heredoc (the path of the Slater–Koster files expanded from SKDIR), runs «$DFTB», prints «@@AZIMUTH {json}» marks
    and, after the stage, detailed.out; an optimization prints geo_end.xyz (all steps: AppendGeometries), the
    frequencies hessian.out and born.out (at the geometry of geo_end.gen when optimized). Sextant sets DFTB (the
    program) and SKDIR (the folder of the sets; install_tools: .tools/dftbplus/share/slakos).
§4 SPECIFICATION
    DFTB_TASKS; DFTB_METHODS {method: set}; SETS {set: {elements: (Hubbard derivative or None, max l)}};
    validate(molecule, calculation, constraints=()); dftb_script(molecule, calculation, constraints=()) -> str.
§6 CHECKS on DFTB+ 25.1 (conda-forge linux-aarch64, 2026-12-07): water DFTB3/3ob-D3(BJ) optimized in 15 steps; the
    frequencies of hessian.out = those of «modes» within 0.04 cm⁻¹. DFTB+ 26.1 of osx-arm64, installed by Sextant on
    the owner's Mac: the same energies and frequencies (tests/data/dftbplus/mac_*).
§7 TESTS tests/sextant/test_dftb_inputs.py; the reader: tests/spectrum/test_dftb_out.py.
"""

import json

from azimuth.core import FREQ_TASK, file_base, task_keywords
from azimuth.core_bases import DFTB_METHODS
from azimuth.i18n import tr

DFTB_TASKS = ('Энергия', 'Оптимизация', 'Оптимизация + частоты', FREQ_TASK)
SETS = {
    '3ob': {'Br': (-0.0573, 'd'), 'C': (-0.1492, 'p'), 'Ca': (-0.0340, 'p'), 'Cl': (-0.0697, 'd'),
            'F': (-0.1623, 'p'), 'H': (-0.1857, 's'), 'I': (-0.0433, 'd'), 'K': (-0.0339, 'p'), 'Mg': (-0.02, 'p'),
            'N': (-0.1535, 'p'), 'Na': (-0.0454, 'p'), 'O': (-0.1575, 'p'), 'P': (-0.14, 'd'), 'S': (-0.11, 'd'),
            'Zn': (-0.03, 'd')},
    'mio': {'C': (None, 'p'), 'H': (None, 's'), 'N': (None, 'p'), 'O': (None, 'p'), 'P': (None, 'd'),
            'S': (None, 'd')},
}
REFERENCES = {
    '3ob': 'M. Gaus, A. Goez, M. Elstner, J. Chem. Theory Comput. 9, 338 (2013); P, S: JCTC 10, 1518 (2014); '
           'Mg, Zn: J. Phys. Chem. B 119, 1062 (2015); Na, F, K, Ca, Cl, Br, I: JCTC 11, 332 (2015)',
    'mio': 'M. Elstner et al., Phys. Rev. B 58, 7260 (1998); S: J. Mol. Struct. (THEOCHEM) 541, 185 (2001)',
}
D3BJ_3OB = (0.746, 4.191, 3.209)  # a1, a2 (bohr), s8 of the README of 3ob-3-1
GRAD = {'normal': 1e-4, 'tight': 1e-5}  # GradElem, Eh/bohr (the default of DFTB+ is 1e-4)


def validate(molecule, calculation, constraints=()):
    c = calculation
    c.validate(molecule)
    if c.task not in DFTB_TASKS:
        raise ValueError(tr('Эту задачу для DFTB+ Секстант пока не пишет — выберите ORCA или xtb.'))
    if c.method not in DFTB_METHODS:
        raise ValueError(tr('В DFTB+ здесь методы DFTB3 (набор 3ob) и DFTB2 (набор mio).'))
    elements = SETS[DFTB_METHODS[c.method]]
    missing = sorted({a.symbol for a in molecule.atoms if a.symbol != 'X'} - set(elements))
    if missing:
        raise ValueError(tr('В наборе параметров {} нет элементов: {} — есть {}.').format(
            DFTB_METHODS[c.method], ', '.join(missing), ', '.join(sorted(elements))))
    if c.multiplicity != 1:
        raise ValueError(tr('DFTB+ здесь считает только замкнутые оболочки (синглеты) — для радикала выберите xtb '
                            'или DFT.'))
    if c.solvent:
        raise ValueError(tr('Для DFTB+ растворитель здесь не пишется — считайте в газе или выберите xtb.'))
    if c.dispersion and not (c.dispersion == 'D3BJ' and DFTB_METHODS[c.method] == '3ob'):
        raise ValueError(tr('Дисперсия в DFTB+ здесь — D3(BJ) к DFTB3/3ob (её параметры даны авторами набора).'))
    if getattr(c, 'ts', False):
        raise ValueError(tr('Переходное состояние DFTB+ здесь не ищет — выберите ORCA или xtb.'))
    if c.extra.strip():
        raise ValueError(tr('Свои ключевые слова к DFTB+ не добавляются — правьте входной файл прямо в окне.'))
    if getattr(c, 'isotopes', ''):
        raise ValueError(tr('Изотопы здесь пишутся для ORCA и Psi4, не для DFTB+.'))
    if constraints and 'Opt' in task_keywords(c) and any(kind != 'C' for kind, _ in constraints):
        raise ValueError(tr('В DFTB+ здесь можно закрепить только атомы — связи, углы и двугранные углы нет.'))


def _hamiltonian(molecule, c):
    name = DFTB_METHODS[c.method]
    table = SETS[name]
    elements = list(dict.fromkeys(a.symbol for a in molecule.atoms if a.symbol != 'X'))
    lines = ['Hamiltonian = DFTB {', '  SCC = Yes', '  SCCTolerance = 1e-8', '  MaxSCCIterations = 200',
             f'  Charge = {c.charge}', '  MaxAngularMomentum {']
    lines += [f'    {e} = "{table[e][1]}"' for e in elements] + ['  }']
    if name == '3ob':
        lines += ['  ThirdOrderFull = Yes', '  HubbardDerivs {'] + [f'    {e} = {table[e][0]}' for e in elements]
        lines += ['  }', '  HCorrection = Damping {', '    Exponent = 4.00', '  }']
    lines += ['  SlaterKosterFiles = Type2FileNames {', f'    Prefix = "$SKDIR/{name}/"', '    Separator = "-"',
              '    Suffix = ".skf"', '  }']
    if c.dispersion == 'D3BJ':
        a1, a2, s8 = D3BJ_3OB
        lines += ['  Dispersion = DftD3 {', '    Damping = BeckeJohnson {', f'      a1 = {a1}', f'      a2 = {a2}',
                  '    }', '    s6 = 1.0', f'    s8 = {s8}', '  }']
    return lines + ['}']


def _input(molecule, c, driver, geometry):
    lines = geometry + driver + _hamiltonian(molecule, c)
    lines += ['Analysis {', '  MullikenAnalysis = Yes', '}', 'Options {', '  WriteDetailedOut = Yes', '}',
              'ParserOptions {', '  ParserVersion = 14', '}']
    return '\n'.join(lines)


def dftb_script(molecule, calculation, constraints=()):
    c = calculation
    validate(molecule, c, constraints)
    keywords = task_keywords(c)
    optimize, frequencies = 'Opt' in keywords, 'Freq' in keywords
    atoms = [a for a in molecule.atoms if a.symbol != 'X']
    base = file_base(molecule, c, 'dftbplus')
    xyz = ['Geometry = xyzFormat {', str(len(atoms)), base] + [
        f'{a.symbol} {a.x:.8f} {a.y:.8f} {a.z:.8f}' for a in atoms] + ['}']
    start = {'kind': 'start', 'program': 'DFTB+', 'method': c.method, 'set': DFTB_METHODS[c.method],
             'dispersion': c.dispersion, 'task': c.task, 'charge': c.charge,
             'atoms': [[a.symbol, round(a.x, 8), round(a.y, 8), round(a.z, 8)] for a in atoms]}
    out = ['#!/bin/sh',
           f'# Azimuth (Sextant): a DFTB+ job — {base} · {c.task}',
           f'# The set of parameters {DFTB_METHODS[c.method]} (CC-BY-SA 4.0) — cite: {REFERENCES[DFTB_METHODS[c.method]]}',
           '# Sextant sets DFTB (the program) and SKDIR (the folder of the parameter sets); «@@AZIMUTH» lines are '
           'read by Spectrum.',
           'DFTB="${DFTB:-dftb+}"',
           'SKDIR="${SKDIR:-$(dirname "$(command -v "$DFTB")")/../share/slakos}"',
           f'export OMP_NUM_THREADS={max(1, int(c.cores))}',
           'ulimit -s unlimited 2>/dev/null || ulimit -s hard 2>/dev/null',
           'mark() { echo "@@AZIMUTH $1"; }',
           'run() {',
           '  mark "{\\"kind\\": \\"stage\\", \\"stage\\": \\"$1\\"}"',
           '  if [ "$1" = freq ]; then  # the displaced points are not optimization steps: renamed for the progress',
           '    "$DFTB" > freq.log 2>&1; code=$?',
           '    sed -e "s/^\\*\\*\\*  Geometry step:/***  Displaced point:/" -e "s/^Total Energy:/Displaced energy:/" freq.log',
           '  else',
           '    "$DFTB"; code=$?',
           '  fi',
           '  [ $code -eq 0 ] || { mark "{\\"kind\\": \\"error\\", \\"stage\\": \\"$1\\"}"; exit 1; }',
           '  mark \'{"kind": "detailed"}\'',
           '  cat detailed.out',
           '}',
           "mark '" + json.dumps(start, ensure_ascii=False).replace("'", "'\\''") + "'"]
    if optimize:
        moved = sorted(set(range(len(atoms))) - {i for kind, idx in constraints if kind == 'C' for i in idx})
        driver = ['Driver = GeometryOptimization {', '  Optimizer = Rational {}', f'  MaxSteps = {int(c.max_cycles) or 1000}',
                  '  AppendGeometries = Yes', '  Convergence {', f'    GradElem = {GRAD.get(c.opt_conv, 1e-4):g}', '  }']
        if len(moved) < len(atoms):
            driver.append('  MovedAtoms = ' + ' '.join(str(i + 1) for i in moved))
        driver.append('}')
        out += ['cat > dftb_in.hsd <<HSD', _input(molecule, c, driver, xyz), 'HSD', 'run opt',
                "mark '{\"kind\": \"trajectory\"}'", 'cat geo_end.xyz',
                'grep -q "Geometry converged" detailed.out && mark \'{"kind": "optimized"}\'']
    else:  # the frequencies alone: the energy, charges and dipole at the given geometry first (the displaced
        # points of SecondDerivatives have none at it)
        out += ['cat > dftb_in.hsd <<HSD', _input(molecule, c, ['Driver = {}'], xyz), 'HSD', 'run energy']
    if frequencies:
        geometry = ['Geometry = GenFormat {', '  <<< "geo_end.gen"', '}'] if optimize else xyz
        driver = ['Driver = SecondDerivatives {', '  Delta = 1e-4', '}']
        out += ['cat > dftb_in.hsd <<HSD', _input(molecule, c, driver, geometry), 'HSD', 'run freq',
                "mark '{\"kind\": \"hessian\"}'", 'cat hessian.out', "mark '{\"kind\": \"born\"}'", 'cat born.out']
    out += ["mark '{\"kind\": \"done\"}'"]
    return '\n'.join(out) + '\n'
