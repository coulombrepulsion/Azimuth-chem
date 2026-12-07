"""Read an output of OpenMolcas (and Molcas 8) into an Output — results only: Sextant does not run it (0.364.0).

§1 THEORY
    OpenMolcas (LGPL) has no build of conda-forge for macOS arm64 and Windows (2026-12-07), so Azimuth reads what it
    computed elsewhere. Its modules print their own blocks; the final values of a module are the lines «::    …»
    (the «MOLCAS check» lines): «Total SCF energy», «Total KS-DFT energy», «RASSCF root number N Total energy»,
    «Total MBPT2 energy».
§2 ALGORITHM
    Geometries: every «Cartesian coordinates in Angstrom» table of seward (printed at each geometry of an optimization),
    else the «Cartesian Coordinates / Bohr, Angstrom» table of gateway (its last three columns, Å); the label «C11» → C. Energies: the SCF/KS lines; an optimization (slapaf, «Energy Statistics for Geometry
    Optimization») pairs each energy with the geometry printed before it; «Geometry is converged» — converged.
    Correlated: MBPT2 (MP2), the CCSD of module ccsdt («Total energy (diff)» after «Convergence after»), RASSCF
    (CASSCF root 1) — final_energy (method, E). Frequencies of mckinley/slapaf: «Frequency:» (i… — imaginary,
    negative), «Intensity:» km/mol, the Cartesian displacements «C1 x …»; numbered as ORCA numbers them (3N − n).
    Mulliken charges: the rows «N-E» (closed shell) or «Charge» (α and β) of the last «Mulliken charges per centre». Dipole: «Dipole Moment (Debye)»
    X, Y, Z. The normal end: the last «--- Stop Module: … /rc=_RC_ALL_IS_WELL_ ---».
§4 SPECIFICATION is_molcas(text) -> bool; read_molcas(text) -> Output (program 'OpenMolcas <version>').
§6 CHECKS the outputs of OpenMolcas 18.0 in the test data of cclib (BSD-3; tests/data/molcas/README.md) and the
    values the tests of cclib expect of them.
§7 TESTS tests/spectrum/test_molcas.py.
"""

import re

from azimuth.core import Atom, Molecule
from modules.spectrum.readers.orca_properties import Properties
from modules.spectrum.readers.results import OptimizationStep, Output

AU_DEBYE = 2.541746473
_HEAD = re.compile(r'\b(OPENMOLCAS|MOLCAS)\b.*?version\s+(\S+)|This run of MOLCAS', re.I)
_ENERGY = re.compile(r'^::\s+Total (SCF|KS-DFT) energy\s+(-?\d+\.\d+)', re.M)
_ROW = re.compile(r'^\s+\d+\s+([A-Za-z]{1,2})\d*\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+'
                  r'(-?\d+\.\d+)\s*$')
_NUMBER = re.compile(r'-?\d+\.\d+(?:[EeDd][-+]?\d+)?')


def is_molcas(text):
    head = text[:30000]
    return 'This run of MOLCAS' in head or bool(re.search(r'OPENMOLCAS|^\s*M O L C A S\b|MOLCAS version', head, re.M))


_SEWARD = re.compile(r'^\s+\d+\s+([A-Za-z]{1,2})\d*\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s*$')


def _geometries(lines):
    """[(line, Molecule)]: the tables «Cartesian coordinates in Angstrom» seward prints at every geometry (of an
    optimization too), else the «Cartesian Coordinates / Bohr, Angstrom» of gateway (printed once)."""
    found = []
    for k, line in enumerate(lines):
        if 'Cartesian coordinates in Angstrom:' not in line:
            continue
        atoms = []
        for row in lines[k + 4:]:
            m = _SEWARD.match(row)
            if not m:
                break
            atoms.append(Atom(m.group(1).capitalize(), float(m.group(2)), float(m.group(3)), float(m.group(4))))
        if atoms:
            found.append((k, Molecule('OpenMolcas', tuple(atoms))))
    return found or _gateway(lines)


def _gateway(lines):
    found, k = [], 0
    while k < len(lines):
        if 'Cartesian Coordinates / Bohr, Angstrom' in lines[k]:
            atoms, j = [], k + 1
            while j < len(lines) and 'Center  Label' not in lines[j]:
                j += 1
            j += 1
            while j < len(lines):
                m = _ROW.match(lines[j])
                if not m:
                    break
                symbol = m.group(1).capitalize()
                atoms.append(Atom(symbol, float(m.group(5)), float(m.group(6)), float(m.group(7))))
                j += 1
            if atoms:
                found.append((k, Molecule('OpenMolcas', tuple(atoms))))
            k = j
        k += 1
    return found


def _frequency(token):
    """«128.18» or «i60.14» (imaginary — negative); None for any other word."""
    try:
        return -float(token[1:]) if token.startswith('i') else float(token)
    except ValueError:
        return None


def _frequencies(lines, count):
    """[(frequency, intensity or None, [(dx, dy, dz) per atom])] of the last «Harmonic frequencies» section: blocks of
    up to six modes — «Frequency:», «Intensity:», then 3N rows «label x|y|z values» in the order of the atoms."""
    start = max((k for k, line in enumerate(lines) if 'Harmonic frequencies in cm-1' in line), default=None)
    if start is None:
        return []
    modes, k = [], start + 1
    while k < len(lines):
        parts = lines[k].split()
        if 'Stop Module' in lines[k] or parts[:1] == ['Mode']:
            break
        values = [_frequency(t) for t in parts[1:]] if parts[:1] == ['Frequency:'] else []
        if not values or None in values:
            k += 1
            continue
        intensities, rows, j = [None] * len(values), [], k + 1
        while j < len(lines):
            row = lines[j].split()
            if row[:1] == ['Frequency:'] or 'Stop Module' in lines[j] or row[:1] == ['Mode']:
                break
            if row[:1] == ['Intensity:']:
                intensities = [float(v.replace('D', 'E')) for v in row[1:1 + len(values)]]
            elif len(row) == 2 + len(values) and row[1] in ('x', 'y', 'z'):
                rows.append([float(v) for v in row[2:]])
            j += 1
        if len(rows) != 3 * count:
            break
        for m, (f, i) in enumerate(zip(values, intensities)):
            modes.append((f, i, [(rows[3 * a][m], rows[3 * a + 1][m], rows[3 * a + 2][m]) for a in range(count)]))
        k = j
    return modes


def _charges(lines):
    start = max((k for k, line in enumerate(lines) if 'Mulliken charges per centre' in line), default=None)
    if start is None:
        return None
    found = []
    for line in lines[start:start + 400]:
        if line.strip().startswith('Total electronic charge'):
            break
        parts = line.split()
        if parts[:1] == ['N-E'] or parts[:1] == ['Charge'] and len(parts) > 1:  # «Charge» — of an open shell (α + β)
            found += [float(v) for v in parts[1:]]
    return tuple(found) or None


def _dipole(lines):
    start = max((k for k, line in enumerate(lines) if 'Dipole Moment (Debye)' in line), default=None)
    if start is None:
        return None
    for line in lines[start + 1:start + 4]:
        m = re.search(r'X=\s*(\S+)\s+Y=\s*(\S+)\s+Z=\s*(\S+)\s+Total=\s*(\S+)', line)
        if m:
            return tuple(float(m.group(i)) for i in range(1, 5))
    return None


def read_molcas(text):
    from modules.spectrum.readers.vibration_data import Vibration

    lines = text.splitlines()
    version = re.search(r'MOLCA\S*\s+version:?\s+v?(\d+(?:\.\d+)*)', text[:30000])  # not the LGPL version 2.1
    program = 'OpenMolcas' + (f' {version.group(1)}' if version else '')
    geometries = _geometries(lines)
    energies = [(text.count('\n', 0, m.start()), float(m.group(2))) for m in _ENERGY.finditer(text)]
    if not geometries and not energies:
        raise ValueError('no geometry and no energy in the OpenMolcas output')
    final = None
    mp2 = re.findall(r'^::\s+Total MBPT2 energy\s+(-?\d+\.\d+)', text, re.M)
    cas = re.findall(r'^::\s+RASSCF root number\s+1 Total energy:\s+(-?\d+\.\d+)', text, re.M)
    ccsd = re.findall(r'Convergence after\s+\d+\s+Iterations\s*\n\s*Total energy \(diff\)\s*:\s*(-?\d+\.\d+)', text)
    if ccsd:
        final = ('CCSD', float(ccsd[-1]))
    elif mp2:
        final = ('MP2', float(mp2[-1]))
    elif cas and not energies:
        final = ('CASSCF', float(cas[-1]))
    values = [e for _, e in energies] + ([final[1]] if final else [])
    geometry = geometries[-1][1] if geometries else None
    optimization = 'Energy Statistics for Geometry Optimization' in text
    steps = ()
    if optimization and geometries and energies:
        pairs = []
        for line, energy in energies:
            before = [g for at, g in geometries if at < line]
            if before:
                pairs.append((energy, before[-1]))
        steps = tuple(OptimizationStep(k + 1, e, g) for k, (e, g) in enumerate(pairs))
    vibrations, frequencies = (), ()
    if geometry is not None:
        modes = _frequencies(lines, len(geometry.atoms))
        if modes:
            first = 3 * len(geometry.atoms) - len(modes)
            vibrations = tuple(Vibration(first + k, f, tuple(v), i) for k, (f, i, v) in enumerate(modes))
            frequencies = tuple((v.index, v.frequency) for v in vibrations)
    charges, dipole = _charges(lines), _dipole(lines)
    properties = None
    if geometry is not None and (charges or dipole):
        if charges and len(charges) != len(geometry.atoms):
            charges = None
        moment = tuple(x / AU_DEBYE for x in dipole[:3]) if dipole else None
        props = Properties(geometry, {'mulliken': charges} if charges else {}, {}, None, (), moment,
                           dipole[3] if dipole else None, None)
        properties = None if props.empty else props
    stops = re.findall(r'--- Stop Module:\s+\S+ at .*?/rc=(\S+) ---', text)
    normal = bool(stops) and stops[-1] == '_RC_ALL_IS_WELL_'
    return Output(
        normal,
        'Geometry is converged' in text,
        bool(re.search(r'No convergence after\s+\d+\s+[Ii]terations|SCF NOT converged', text)),
        tuple(values),
        frequencies,
        geometry,
        False,
        steps if len(steps) > 1 else (),
        geometry if vibrations else None,
        vibrations,
        None if normal or not stops else 'OpenMolcas',
        False,
        geometries[0][1] if geometries else None,
        properties,
        None,
        (),
        (),
        program,
        final,
    )
