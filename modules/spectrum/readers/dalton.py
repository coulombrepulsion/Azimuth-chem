"""Read an output of Dalton into an Output — results only: Sextant does not run it (0.364.0).

§1 THEORY
    Dalton (LGPL) has no build of conda-forge for macOS arm64 (2026-12-07): Azimuth reads what it computed elsewhere.
    Its final values are the lines that begin with «@».
§2 ALGORITHM
    Geometries: every «Molecular geometry (au)» and «Next geometry (au)» table (bohr → Å; the labels «C   _1» of
    symmetry-equivalent atoms too); an energy of an optimization takes the last geometry printed before it (the first
    one, printed after the first energy, for it). Energies: «@    Final HF energy:» and «@    Final DFT
    energy:» (one per geometry of an optimization); «@ Geometry converged» — converged; correlated: «= MP2 second order
    energy» (MP2), «Total energy CCSD(T):» (CCSD(T)) — final_energy. Frequencies: the table «Vibrational Frequencies
    and IR Intensities» (mode, irrep, cm⁻¹, hartree, km/mol …; Dalton lists them from the highest — sorted here;
    imaginary ones are printed with «i» after the number) — without the normal modes (mass weighted there). Excited
    states (response, «@ Excited state no: … in symmetry …»): «@ Excitation energy» and the line of eV below it, the
    oscillator strengths of the dipole operators of the state summed (none printed — a forbidden state, 0), sorted by
    energy. Dipole: the «Dipole moment» line «au Debye C m». The normal end: «>>>> Total CPU  time used in DALTON».
§4 SPECIFICATION is_dalton(text) -> bool; read_dalton(text) -> Output (program 'Dalton <release>').
§6 CHECKS the outputs of Dalton 2014/2015 in the test data of cclib (BSD-3; tests/data/dalton/README.md), against
    what cclib 1.8 reads of them.
§7 TESTS tests/spectrum/test_dalton.py.
"""

import re

from azimuth.core import Atom, Molecule
from modules.spectrum.readers.orca_properties import Properties
from modules.spectrum.readers.results import OptimizationStep, Output

BOHR = 0.52917721067
HARTREE_EV = 27.211386245988
_ATOM = re.compile(r'^\s*([A-Z][a-z]?)\S*(?:\s+_\w+)?\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s*$')  # «C   _1» too


def is_dalton(text):
    return 'Dalton - An Electronic Structure Program' in text[:20000]


_CARTESIAN = re.compile(r'^\s*([A-Z][a-z]?)\s*(?:/\s*\d+)?\s*:\s+\d+\s+x\s+(-?\d+\.\d+)\s+\d+\s+y\s+(-?\d+\.\d+)\s+'
                        r'\d+\s+z\s+(-?\d+\.\d+)')


def _geometries(lines):
    found = []
    for k, line in enumerate(lines):  # the input, «Cartesian Coordinates (a.u.)» of HERMIT: «H   / 1 :  4  x  0.0 …»
        if line.strip() == 'Cartesian Coordinates (a.u.)':
            atoms = [Atom(m.group(1), *(float(m.group(i)) * BOHR for i in (2, 3, 4)))
                     for m in (_CARTESIAN.match(row) for row in lines[k + 3:k + 3 + 2000]) if m]
            if atoms:
                found.append((k, Molecule('Dalton', tuple(atoms))))
            break
    for k, line in enumerate(lines):
        if 'Molecular geometry (au)' not in line and 'Next geometry (au)' not in line:
            continue
        atoms = []
        for row in lines[k + 3:]:
            m = _ATOM.match(row)
            if not m:
                break
            atoms.append(Atom(m.group(1), *(float(m.group(i)) * BOHR for i in (2, 3, 4))))
        if atoms:
            found.append((k, Molecule('Dalton', tuple(atoms))))
    return found


def _frequencies(lines):
    start = max((k for k, line in enumerate(lines) if 'Vibrational Frequencies and IR Intensities' in line), default=None)
    if start is None:
        return []
    found = []
    for row in lines[start + 6:]:
        parts = row.split()
        if len(parts) < 5 or not parts[0].isdigit():
            if found:
                break
            continue
        value = parts[2]
        frequency = -float(value[:-1]) if value.endswith('i') else float(value)
        found.append((frequency, float(parts[4]) if len(parts) > 4 else None))
    return sorted(found)


def _excitations(lines):
    from modules.spectrum.readers.orca_spectra import EV_CM, Excitation

    states, k = [], 0
    while k < len(lines):
        if '@ Excited state no:' in lines[k]:
            ev, fosc, j = None, 0.0, k + 1
            while j < len(lines) and '@ Excited state no:' not in lines[j] and 'Time used in' not in lines[j]:
                m = re.match(r'@\s+(-?\d+\.\d+)\s+eV;', lines[j])
                if m and ev is None:
                    ev = float(m.group(1))
                m = re.search(r'@ Oscillator strength \(LENGTH\)\s*:\s*(-?\d+\.\d+(?:E[-+]\d+)?)', lines[j])
                if m:
                    fosc += float(m.group(1))
                j += 1
            if ev:
                states.append((ev, fosc))
            k = j
            continue
        k += 1
    states.sort()
    return tuple(Excitation(n + 1, 'singlet', ev, ev * EV_CM, 1e7 / (ev * EV_CM), f, 1) for n, (ev, f) in enumerate(states))


def read_dalton(text):
    from modules.spectrum.readers.vibration_data import Vibration

    lines = text.splitlines()
    release = re.search(r'Release\s+DALTON(\d{4}(?:\.\d+)?)', text[:20000], re.I)
    program = 'Dalton' + (f' {release.group(1)}' if release else '')
    geometries = _geometries(lines)
    energies = [(text.count('\n', 0, m.start()), float(m.group(1)))
                for m in re.finditer(r'^@\s+Final (?:HF|DFT) energy:\s+(-?\d+\.\d+)', text, re.M)]
    if not geometries and not energies:
        raise ValueError('no geometry and no energy in the Dalton output')
    final = None
    cc = re.findall(r'Total energy CCSD\(T\):\s+(-?\d+\.\d+)', text)
    mp2 = re.findall(r'= MP2 second order energy\s*:\s*(-?\d+\.\d+)', text)
    if cc:
        final = ('CCSD(T)', float(cc[-1]))
    elif mp2:
        final = ('MP2', float(mp2[-1]))
    values = [e for _, e in energies] + ([final[1]] if final else [])
    geometry = geometries[-1][1] if geometries else None
    steps = ()
    if 'Geometry converged' in text or 'End of Optimization' in text:
        pairs = []
        for line, energy in energies:
            before = [g for at, g in geometries if at < line]
            pairs.append((energy, before[-1] if before else geometries[0][1] if geometries else None))
        steps = tuple(OptimizationStep(k + 1, e, g) for k, (e, g) in enumerate(pairs) if g is not None)
    vibrations, frequencies = (), ()
    modes = _frequencies(lines)
    if modes and geometry is not None:
        first = 3 * len(geometry.atoms) - len(modes)
        vibrations = tuple(Vibration(first + k, f, None, i) for k, (f, i) in enumerate(modes))
        frequencies = tuple((v.index, v.frequency) for v in vibrations)
    properties = None
    dipole = None
    for k, line in enumerate(lines):
        if line.strip() == 'Dipole moment' and k + 4 < len(lines):
            parts = lines[k + 4].split()
            if len(parts) >= 2:
                try:
                    dipole = (float(parts[0]), float(parts[1]))
                except ValueError:
                    pass
    if geometry is not None and dipole is not None:
        props = Properties(geometry, {}, {}, None, (), None, dipole[1], None)
        properties = None if props.empty else props
    normal = '>>>> Total CPU  time used in DALTON' in text
    return Output(
        normal,
        'Geometry converged' in text,
        'Convergence threshold not reached' in text or 'Maximum number of SCF iterations reached' in text,
        tuple(values),
        frequencies,
        geometry,
        False,
        steps if len(steps) > 1 else (),
        geometry if vibrations else None,
        vibrations,
        None if normal else 'Dalton',
        False,
        geometries[0][1] if geometries else None,
        properties,
        None,
        _excitations(lines),
        (),
        program,
        final,
    )
