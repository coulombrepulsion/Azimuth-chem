"""Read the output of a PySCF job written by Sextant (modules/sextant/pyscf_inputs.py, 0.359.0) into an Output.

§1 THEORY
    PySCF is a library, not a program with an output of its own: the script of Sextant prints, among the log of PySCF,
    lines «@@AZIMUTH {json}» — what was computed, in its own words. Nothing of the log itself is parsed.
§2 ALGORITHM
    Every line that starts with «@@AZIMUTH {» is one record: start (program, version, method, basis), geometry (the
    input), step (cycle, energy, atoms of an optimization step), optimized, energy (method, energy, scf, atoms), cas
    (energy, occupations), charges (mulliken), dipole (au), frequencies (atoms, modes: frequency cm⁻¹, ir km/mol,
    vector — Cartesian displacements per atom), excitations (states: energy_ev, fosc, multiplicity), scf (converged
    false), error (type, message), done. The modes are numbered as ORCA numbers them: the first vibration gets 3N − n
    (n vibrations), so 6 for a non-linear molecule. A correlated method (MP2, CCSD(T), CASSCF, NEVPT2) gives
    final_energy (method, E). The normal end — the record done; an error — error_module 'PySCF' and its message in
    notes.
§4 SPECIFICATION
    MARK = '@@AZIMUTH '; is_pyscf(text) -> bool; records(text) -> [dict]; read_pyscf(text) -> Output (program
    'PySCF <version>').
§7 TESTS tests/spectrum/test_pyscf_out.py (outputs of PySCF 2.15.1 run by the scripts of Sextant: tests/data/pyscf).
"""

import json
from math import sqrt

from azimuth.core import Atom, Molecule
from modules.spectrum.readers.orca_properties import Properties
from modules.spectrum.readers.results import OptimizationStep, Output

MARK = '@@AZIMUTH '
AU_DEBYE = 2.541746473
SCF_METHODS = ('HF',)  # with the functionals: the energy is that of the SCF
CORRELATED = ('MP2', 'CCSD(T)', 'CASSCF', 'NEVPT2')


def records(text):
    found = []
    for line in text.splitlines():
        if line.startswith(MARK + '{'):
            try:
                record = json.loads(line[len(MARK):])
            except ValueError:
                continue
            if isinstance(record, dict) and 'kind' in record:
                found.append(record)
    return found


def is_pyscf(text):
    head = text[:200000]
    return MARK + '{"kind": "start", "program": "PySCF"' in head


def _molecule(atoms, title):
    return Molecule(title, tuple(Atom(str(a[0]), float(a[1]), float(a[2]), float(a[3])) for a in atoms))


def read_pyscf(text, name='PySCF'):
    """name — the program of the script (VeloxChem writes the same records, readers/veloxchem_out.py, 0.363.0)."""
    from modules.spectrum.readers.orca_spectra import EV_CM, Excitation
    from modules.spectrum.readers.vibration_data import Vibration

    found = records(text)
    start = next((r for r in found if r['kind'] == 'start'), None)
    if start is None:
        raise ValueError(f'not an output of a {name} job of Azimuth')
    program = f"{name} {start.get('version', '')}".strip()
    method = start.get('method', '')
    first = next((r for r in found if r['kind'] == 'geometry'), None)
    steps = [r for r in found if r['kind'] == 'step']
    final = next((r for r in reversed(found) if r['kind'] == 'energy'), None)
    error = next((r for r in found if r['kind'] == 'error'), None)
    if final is None and not steps and error is None:
        raise ValueError(f'no result in the {name} output')
    geometry = None
    if final is not None:
        geometry = _molecule(final['atoms'], program)
    elif steps:
        geometry = _molecule(steps[-1]['atoms'], program)
    elif first is not None:
        geometry = _molecule(first['atoms'], program)
    energies = [float(r['energy']) for r in steps]
    if final is not None:
        energies.append(float(final['energy']))  # of the method (the steps of an MP2 optimization are MP2 energies too)
    vibrations, frequencies, vibration_geometry = (), (), None
    table = next((r for r in reversed(found) if r['kind'] == 'frequencies'), None)
    if table is not None:
        atoms = table['atoms']
        modes = table['modes']
        first_index = 3 * len(atoms) - len(modes)
        vibration_geometry = _molecule(atoms, program)
        vibrations = tuple(
            Vibration(first_index + k, float(m['frequency']), tuple(tuple(float(x) for x in v) for v in m['vector']),
                      float(m['ir']) if m.get('ir') is not None else None)
            for k, m in enumerate(modes))
        frequencies = tuple((v.index, v.frequency) for v in vibrations)
    excitations = ()
    table = next((r for r in reversed(found) if r['kind'] == 'excitations'), None)
    if table is not None:
        states = []
        for k, s in enumerate(table['states']):
            ev = float(s['energy_ev'])
            if ev <= 0:
                continue
            cm = ev * EV_CM
            multiplicity = s.get('multiplicity')
            label = {1: 'singlet', 3: 'triplet'}.get(multiplicity, '')
            rotatory = s.get('rotatory')  # VeloxChem: velocity gauge, 10⁻⁴⁰ cgs
            states.append(Excitation(k + 1, label, ev, cm, 1e7 / cm, max(0.0, float(s['fosc'])), multiplicity,
                                     r_velocity=None if rotatory is None else float(rotatory)))
        excitations = tuple(states)
    charges = next((r for r in reversed(found) if r['kind'] == 'charges'), None)
    dipole = next((r for r in reversed(found) if r['kind'] == 'dipole'), None)
    properties = None
    if geometry is not None and (charges or dipole):
        moment = tuple(float(x) for x in dipole['au']) if dipole else None
        # Mulliken (PySCF), Hirshfeld (GPAW, 0.366.0)
        kept = {key: tuple(charges[key]) for key in ('mulliken', 'hirshfeld', 'aimnet2') if charges and key in charges}
        props = Properties(geometry, kept, {}, None, (),
                           moment, sqrt(sum(x * x for x in moment)) * AU_DEBYE if moment else None, None)
        properties = None if props.empty else props
    cas_record = next((r for r in reversed(found) if r['kind'] == 'cas'), None)
    cas = None
    if cas_record is not None:
        correction = float(final['energy']) - float(cas_record['energy']) if final and method == 'NEVPT2' else None
        cas = (tuple(cas_record.get('occupations', ())), float(cas_record['energy']), correction)
    notes = (f"{name}: {error.get('type', '')}: {error.get('message', '')}",) if error else ()
    return Output(
        any(r['kind'] == 'done' for r in found),
        any(r['kind'] == 'optimized' for r in found),
        any(r['kind'] == 'scf' and r.get('converged') is False for r in found),
        tuple(energies),
        frequencies,
        geometry,
        False,
        tuple(OptimizationStep(int(r['cycle']), float(r['energy']), _molecule(r['atoms'], program)) for r in steps)
        if len(steps) > 1 else (),
        vibration_geometry,
        vibrations,
        name if error else None,
        False,
        _molecule(first['atoms'], program) if first else None,
        properties,
        None,
        excitations,
        (),
        program,
        (method, float(final['energy'])) if final is not None and method in CORRELATED else None,
        cas=cas,
        notes=notes,
    )
