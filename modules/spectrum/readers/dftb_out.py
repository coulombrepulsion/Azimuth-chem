"""Read the output of a DFTB+ job written by Sextant (modules/sextant/dftb_inputs.py, 0.360.0) into an Output.

§1 THEORY
    The script of Sextant prints, among the output of DFTB+, lines «@@AZIMUTH {json}» that cut it into parts: start
    (the method, the set, the input atoms), stage (energy, opt, freq — the output of DFTB+ follows), detailed (its
    detailed.out), trajectory (geo_end.xyz: every optimization step, AppendGeometries), optimized, hessian
    (hessian.out — the Cartesian Hessian, Eh/bohr², 3N × 3N), born (born.out — the Born charges, row (atom, β), column
    μ_α, e), error (the stage that failed), done.
    The harmonic analysis is done here, not by the program «modes» (it prints IR in «a.u.» of its own): the
    Hessian, symmetrized, is mass weighted (the most abundant isotopes, analysis/thermo.MASSES), the translations
    and rotations about the centre of mass are projected out, the eigenvalues λ (Eh bohr⁻² amu⁻¹) give
    ν̃ = 219474.63 · sign(λ) √(|λ| / 1822.888) cm⁻¹; the 3N − 6 (3N − 5 for a linear molecule) modes most orthogonal to
    the translations and rotations are the vibrations. IR: dμ/dQ = Σ_i Z_i L_i / √m_i (e amu^-1/2), I =
    974.864 |dμ/dQ|² km/mol (as for PySCF, modules/sextant/pyscf_inputs.IR_FACTOR).
§2 ALGORITHM
    records(text) -> [(record, lines that follow it)]. The energies: «Total Energy:» of each geometry step of the
    stages energy and opt (the stage freq prints those of the displaced points — not used); the geometry: the last
    frame of the trajectory, else the input atoms; charges and dipole: the detailed.out of the last stage energy or opt;
    the version: the banner «DFTB+ release …» or «DFTB+ development version (commit: …)»; an error: the lines after
    «ERROR!» of DFTB+ in notes.
§4 SPECIFICATION
    MARK; is_dftb(text) -> bool; read_dftb(text) -> Output; harmonic(symbols, positions Å, hessian, born=None) ->
    (frequencies cm⁻¹, Cartesian vectors (normalized), intensities km/mol or None).
§6 CHECKS the frequencies of water DFTB3/3ob-D3(BJ) and of ethanol DFTB2/mio against those of the program «modes» of
    DFTB+ 25.1 (tests/data/dftbplus/README.md).
§7 TESTS tests/spectrum/test_dftb_out.py.
"""

import json
import re

import numpy as np

from azimuth.core import Atom, Molecule
from modules.spectrum.readers.orca_properties import Properties
from modules.spectrum.readers.results import OptimizationStep, Output

MARK = '@@AZIMUTH '
AMU_ME = 1822.888486  # electron masses per atomic mass unit
HARTREE_CM = 219474.6313705
IR_FACTOR = 974.864  # km/mol per (e amu^-1/2)²
AU_DEBYE = 2.541746473
BOHR = 0.529177210903
_ENERGY = re.compile(r'^Total Energy:\s+(-?\d+\.\d+)\s+H')
_STEP = re.compile(r'^\*\*\*\s+Geometry step:\s+(\d+)')
_VERSION = re.compile(r'DFTB\+ (release \S+|development version \(commit: \w+\)|\d+\.\d+(?:\.\d+)?)')


def records(text):
    """[(record, [lines after it up to the next record])]."""
    out = []
    for line in text.splitlines():
        if line.startswith(MARK + '{'):
            try:
                record = json.loads(line[len(MARK):])
            except ValueError:
                record = None
            if isinstance(record, dict) and 'kind' in record:
                out.append((record, []))
                continue
        if out:
            out[-1][1].append(line)
    return out


def is_dftb(text):
    return MARK + '{"kind": "start", "program": "DFTB+"' in text[:200000]


def _molecule(atoms, title):
    return Molecule(title, tuple(Atom(str(a[0]), float(a[1]), float(a[2]), float(a[3])) for a in atoms))


def _frames(lines):
    """The frames of an xyz trajectory written by DFTB+ (the fifth column — its charges — ignored)."""
    frames, k = [], 0
    while k < len(lines):
        head = lines[k].strip()
        if not head.isdigit():
            k += 1
            continue
        n = int(head)
        block = lines[k + 2:k + 2 + n]
        if len(block) < n:
            break
        frames.append([(p[0], float(p[1]), float(p[2]), float(p[3])) for p in (b.split() for b in block)])
        k += 2 + n
    return frames


def _numbers(lines):
    return np.array([float(x) for line in lines for x in line.split()]) if lines else np.zeros(0)


def harmonic(symbols, positions, hessian, born=None):
    from modules.spectrum.analysis.thermo import MASSES, _mass

    n = len(symbols)
    masses = np.array([_mass(s, []) if s not in MASSES else MASSES[s] for s in symbols])
    m3 = np.repeat(masses, 3)
    h = np.asarray(hessian, float).reshape(3 * n, 3 * n)
    h = (h + h.T) / 2 / np.sqrt(np.outer(m3, m3))
    xyz = np.asarray(positions, float) / BOHR
    centre = (masses[:, None] * xyz).sum(0) / masses.sum()
    r = xyz - centre
    vectors = []
    for a in range(3):  # translations
        t = np.zeros((n, 3))
        t[:, a] = 1.0
        vectors.append((t * np.sqrt(masses)[:, None]).ravel())
    for a in range(3):  # rotations: e_a × r
        e = np.zeros(3)
        e[a] = 1.0
        vectors.append((np.cross(e, r) * np.sqrt(masses)[:, None]).ravel())
    basis, values, _ = np.linalg.svd(np.array(vectors).T, full_matrices=False)
    basis = basis[:, values > 1e-6 * values.max()]  # 5 for a linear molecule, 3 for an atom
    keep = 3 * n - basis.shape[1]
    projector = np.eye(3 * n) - basis @ basis.T
    eigenvalues, modes = np.linalg.eigh(projector @ h @ projector)
    outside = np.linalg.norm(basis.T @ modes, axis=0)  # the share of each eigenvector in the external motions
    chosen = np.sort(np.argsort(outside)[:keep])
    eigenvalues, modes = eigenvalues[chosen], modes[:, chosen]
    frequencies = HARTREE_CM * np.sign(eigenvalues) * np.sqrt(np.abs(eigenvalues) / AMU_ME)
    cartesian = modes / np.sqrt(m3)[:, None]
    intensities = None
    if born is not None and np.size(born) == 9 * n:
        z = np.asarray(born, float).reshape(3 * n, 3)  # row (atom, β) — the displacement, column α — the dipole
        intensities = IR_FACTOR * ((cartesian.T @ z) ** 2).sum(1)
    cartesian = cartesian / np.linalg.norm(cartesian, axis=0)
    order = np.argsort(frequencies)
    return (frequencies[order], [cartesian[:, k].reshape(n, 3) for k in order],
            None if intensities is None else intensities[order])


def _version(text):
    found = _VERSION.search(text[:20000])
    if not found:
        return 'DFTB+'
    word = found.group(1)
    return 'DFTB+ ' + (word.split()[1] if word.startswith('release') else
                       'dev ' + word.split('commit: ')[1].rstrip(')') if word.startswith('development') else word)


def read_dftb(text):
    from modules.spectrum.readers.vibration_data import Vibration

    parts = records(text)
    start = next((r for r, _ in parts if r['kind'] == 'start'), None)
    if start is None:
        raise ValueError('not an output of a DFTB+ job of Azimuth')
    program = _version(text)
    first = _molecule(start['atoms'], program)
    energies, steps_energy, stage, last_detailed = [], [], None, None
    error_lines = []
    trajectory, hessian, born = [], None, None
    for record, lines in parts:
        kind = record['kind']
        if kind == 'stage':
            stage = record.get('stage')
            if stage in ('energy', 'opt'):
                cycle = None
                for line in lines:
                    m = _STEP.match(line)
                    if m:
                        cycle = int(m.group(1))
                    m = _ENERGY.match(line)
                    if m:
                        energies.append(float(m.group(1)))
                        if stage == 'opt':
                            steps_energy.append((cycle if cycle is not None else len(steps_energy), float(m.group(1))))
            if 'ERROR!' in lines:
                k = lines.index('ERROR!')
                error_lines = [ln.strip().lstrip('->').strip() for ln in lines[k + 1:k + 4] if ln.strip()
                               and not ln.startswith('Path:') and not ln.startswith('Line:')]
        elif kind == 'detailed' and stage in ('energy', 'opt'):
            last_detailed = lines
        elif kind == 'trajectory':
            trajectory = _frames(lines)
        elif kind == 'hessian':
            hessian = _numbers(lines)
        elif kind == 'born':
            born = _numbers(lines)
    error = next((r for r, _ in parts if r['kind'] == 'error'), None)
    geometry = _molecule(trajectory[-1], program) if trajectory else first
    if error is not None and not energies:
        geometry = first
    charges, dipole = None, None
    if last_detailed:
        for k, line in enumerate(last_detailed):
            if line.strip().startswith('Atomic gross charges'):
                rows = last_detailed[k + 2:k + 2 + len(geometry.atoms)]
                charges = tuple(float(r.split()[1]) for r in rows)
            if line.startswith('Dipole moment:') and line.rstrip().endswith('au'):
                dipole = tuple(float(x) for x in line.split()[2:5])
    properties = None
    if charges or dipole:
        props = Properties(geometry, {'mulliken': charges} if charges else {}, {}, None, (), dipole,
                           float(np.linalg.norm(dipole)) * AU_DEBYE if dipole else None, None)
        properties = None if props.empty else props
    vibrations, frequencies = (), ()
    atoms = geometry.atoms
    if hessian is not None and hessian.size == (3 * len(atoms)) ** 2 and len(atoms) > 1:
        nu, vectors, ir = harmonic([a.symbol for a in atoms], [a.position for a in atoms], hessian, born)
        first_index = 3 * len(atoms) - len(nu)
        vibrations = tuple(Vibration(first_index + k, float(f), tuple(tuple(float(x) for x in v) for v in vec),
                                     None if ir is None else float(ir[k]))
                           for k, (f, vec) in enumerate(zip(nu, vectors)))
        frequencies = tuple((v.index, v.frequency) for v in vibrations)
    steps = ()
    if len(trajectory) > 1:
        by_cycle = dict(steps_energy)
        steps = tuple(OptimizationStep(k, by_cycle.get(k, energies[min(k, len(energies) - 1)] if energies else 0.0),
                                       _molecule(frame, program)) for k, frame in enumerate(trajectory))
    notes = (f"DFTB+ ({error.get('stage', '')}): " + ' '.join(error_lines),) if error else ()
    return Output(
        any(r['kind'] == 'done' for r, _ in parts),
        any(r['kind'] == 'optimized' for r, _ in parts),
        any('SCC is NOT converged' in line for _, lines in parts for line in lines),
        tuple(energies),
        frequencies,
        geometry,
        False,
        steps,
        geometry if vibrations else None,
        vibrations,
        'DFTB+' if error else None,
        False,
        first,
        properties,
        None,
        (),
        (),
        program,
        None,
        notes=notes,
    )
