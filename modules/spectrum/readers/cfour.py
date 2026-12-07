"""Read an output of CFOUR into an Output — results only: Sextant does not run it (0.364.0).

§1 THEORY
    CFOUR (free for academic use after a registration, no conda build) is the coupled-cluster program: its output is
    the outputs of its executables one after another (xjoda, xvscf, xvcc, …).
§2 ALGORITHM
    Geometries: every «Z-matrix   Atomic            Coordinates (in bohr)» table (Symbol, Z, X, Y, Z in bohr; the
    dummy atoms X left out). The energy of each geometry: the last of «E(SCF)=», «Total MP2 energy», «The total energy
    is» (CC), «E(CCSD)», «E(CCSD(T))» printed after it. «The final electronic energy is» — the final energy, of the
    level CALCLEVEL of the input echo («CALCLEVEL  ICLLVL  CCSD(T)»): final_energy (level, E) for a correlated level.
    An optimization: «Convergence criterion satisfied.  Optimization completed.». Frequencies: the table «Normal
    Coordinate Analysis» — the rows of type VIBRATION (cm⁻¹, «i» — imaginary, IR km/mol), without the normal modes.
    The normal end: «The final electronic energy is».
§4 SPECIFICATION is_cfour(text) -> bool; read_cfour(text) -> Output (program 'CFOUR <version>').
§6 CHECKS the outputs of CFOUR 2.1 in the test data of cclib (BSD-3; tests/data/cfour/README.md) against cclib 1.8.
§7 TESTS tests/spectrum/test_cfour.py.
"""

import re

from azimuth.core import Atom, Molecule
from modules.spectrum.readers.results import OptimizationStep, Output

BOHR = 0.52917721067
_ROW = re.compile(r'^\s+([A-Z][a-z]?)\s+(\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s*$')
_ENERGY = re.compile(r'E\(SCF\)=\s+(-?\d+\.\d+)|Total MP2 energy\s+=\s+(-?\d+\.\d+)|The total energy is\s+(-?\d+\.\d+)|'
                     r'E\(CCSD\)\s+=\s+(-?\d+\.\d+)|E\(CCSD\(T\)\)\s+=\s+(-?\d+\.\d+)')


def is_cfour(text):
    return 'CFOUR Coupled-Cluster techniques' in text[:20000]


def _geometries(lines):
    found = []
    for k, line in enumerate(lines):
        if 'Coordinates (in bohr)' not in line or 'Atomic' not in line:
            continue
        atoms = []
        for row in lines[k + 3:]:
            m = _ROW.match(row)
            if not m:
                break
            if m.group(1) != 'X' and int(m.group(2)) > 0:
                atoms.append(Atom(m.group(1), *(float(m.group(i)) * BOHR for i in (3, 4, 5))))
        if atoms:
            found.append((k, Molecule('CFOUR', tuple(atoms))))
    return found


def _frequencies(lines):
    start = max((k for k, line in enumerate(lines) if 'Normal Coordinate Analysis' in line), default=None)
    if start is None:
        return []
    found = []
    for row in lines[start + 1:start + 2000]:
        parts = row.split()
        if parts[-1:] == ['VIBRATION'] and len(parts) >= 4:
            value = parts[-3]
            found.append((-float(value[:-1]) if value.endswith('i') else float(value), float(parts[-2])))
        elif found and not parts:
            break
        elif 'Normal Coordinates' in row:
            break
    return found


def read_cfour(text):
    from modules.spectrum.readers.vibration_data import Vibration

    lines = text.splitlines()
    version = re.search(r'Version\s+(\d+(?:\.\d+)*)', text[:20000])
    program = 'CFOUR' + (f' {version.group(1)}' if version else '')
    geometries = _geometries(lines)
    marks = [(text.count('\n', 0, m.start()), float(next(g for g in m.groups() if g))) for m in _ENERGY.finditer(text)]
    if not geometries and not marks:
        raise ValueError('no geometry and no energy in the CFOUR output')
    level = re.search(r'CALCLEVEL\s+ICLLVL\s+(\S+)', text)
    level = {'MBPT(2)': 'MP2', 'MBPT(3)': 'MP3', 'SDQ-MBPT(4)': 'MP4(SDQ)', 'MBPT(4)': 'MP4'}.get(
        level.group(1), level.group(1)) if level else 'SCF'  # the names of CFOUR for the orders of perturbation theory
    total = re.findall(r'The final electronic energy is\s+(-?\d+\.\d+)', text)
    per_geometry = []
    for k, (line, molecule) in enumerate(geometries):
        end = geometries[k + 1][0] if k + 1 < len(geometries) else len(lines)
        values = [e for at, e in marks if line < at < end]
        if values:
            per_geometry.append((values[-1], molecule))
    energies = [e for e, _ in per_geometry] or [e for _, e in marks[-1:]]
    if total:
        energies = energies[:-1] + [float(total[-1])] if energies else [float(total[-1])]
    final = (level, float(total[-1])) if total and level not in ('SCF', 'HF') else None
    geometry = geometries[-1][1] if geometries else None
    optimized = 'Optimization completed' in text
    steps = tuple(OptimizationStep(k + 1, e, g) for k, (e, g) in enumerate(per_geometry)) if (
        optimized or 'Summary of Optimization Cycle' in text) else ()
    modes = _frequencies(lines)
    vibrations, frequencies = (), ()
    if modes and geometry is not None:
        first = 3 * len(geometry.atoms) - len(modes)
        vibrations = tuple(Vibration(first + k, f, None, i) for k, (f, i) in enumerate(modes))
        frequencies = tuple((v.index, v.frequency) for v in vibrations)
    normal = bool(total)
    return Output(
        normal,
        optimized,
        'SCF failed to converge' in text,
        tuple(energies),
        frequencies,
        geometry,
        False,
        steps if len(steps) > 1 else (),
        geometry if vibrations else None,
        vibrations,
        None if normal else 'CFOUR',
        False,
        geometries[0][1] if geometries else None,
        None,
        None,
        (),
        (),
        program,
        final,
    )
