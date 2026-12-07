"""Read the output of a SCINE Sparrow job written by Sextant (modules/sextant/sparrow_inputs.py, 0.362.0) into an Output.

§1 THEORY
    The script of Sextant prints «@@AZIMUTH {json}» records (as that of PySCF, readers/pyscf_out.py): start (method,
    version), geometry (the input), step (cycle, energy, atoms of the BFGS of Sparrow), optimized, energy (the final
    energy and its atoms), charges (Mulliken of Sparrow), dipole (au), hessian (Eh/bohr², and the dipole gradient
    e — row (atom, β), column α, checked by central differences of the dipole 2026-12-07), excitations (NDDO-CIS or
    TD-DFTB of the program «sparrow»: energy eV, oscillator strength, multiplicity), error, done.
    Frequencies and IR: the harmonic analysis of readers/dftb_out.harmonic (the same convention as the Born charges of
    DFTB+); the modes are numbered as ORCA numbers them.
§4 SPECIFICATION
    is_sparrow(text) -> bool; read_sparrow(text) -> Output (program 'Sparrow <version>').
§6 CHECKS the frequencies of water PM6 against those the program «sparrow -H» prints at the same geometry; DFTB3 of
    water against DFTB+ 25.1 with 3ob (tests/data/sparrow/README.md).
§7 TESTS tests/spectrum/test_sparrow_out.py.
"""

from math import sqrt

import numpy as np

from modules.spectrum.readers.dftb_out import harmonic
from modules.spectrum.readers.orca_properties import Properties
from modules.spectrum.readers.pyscf_out import MARK, _molecule, records
from modules.spectrum.readers.results import OptimizationStep, Output

AU_DEBYE = 2.541746473


def is_sparrow(text):
    return MARK + '{"kind": "start", "program": "Sparrow"' in text[:200000]


def read_sparrow(text):
    from modules.spectrum.readers.orca_spectra import EV_CM, Excitation
    from modules.spectrum.readers.vibration_data import Vibration

    found = records(text)
    start = next((r for r in found if r['kind'] == 'start'), None)
    if start is None:
        raise ValueError('not an output of a Sparrow job of Azimuth')
    program = f"Sparrow {start.get('version', '')}".strip()
    first = next((r for r in found if r['kind'] == 'geometry'), None)
    steps = [r for r in found if r['kind'] == 'step']
    final = next((r for r in reversed(found) if r['kind'] == 'energy'), None)
    error = next((r for r in found if r['kind'] == 'error'), None)
    if final is None and not steps and error is None:
        raise ValueError('no result in the Sparrow output')
    geometry = _molecule(final['atoms'] if final else steps[-1]['atoms'] if steps else first['atoms'], program) \
        if (final or steps or first) else None
    energies = [float(r['energy']) for r in steps] + ([float(final['energy'])] if final else [])
    vibrations, frequencies, vibration_geometry = (), (), None
    table = next((r for r in reversed(found) if r['kind'] == 'hessian'), None)
    if table is not None and len(table['atoms']) > 1:
        vibration_geometry = _molecule(table['atoms'], program)
        atoms = vibration_geometry.atoms
        nu, vectors, ir = harmonic([a.symbol for a in atoms], [a.position for a in atoms], np.array(table['hessian']),
                                   np.array(table['dipole_gradient']) if table.get('dipole_gradient') else None)
        first_index = 3 * len(atoms) - len(nu)
        vibrations = tuple(Vibration(first_index + k, float(f), tuple(tuple(float(x) for x in v) for v in vec),
                                     None if ir is None else float(ir[k]))
                           for k, (f, vec) in enumerate(zip(nu, vectors)))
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
            states.append(Excitation(k + 1, {1: 'singlet', 3: 'triplet'}.get(multiplicity, ''), ev, cm, 1e7 / cm,
                                     max(0.0, float(s['fosc'])), multiplicity))
        excitations = tuple(states)
    charges = next((r for r in reversed(found) if r['kind'] == 'charges'), None)
    dipole = next((r for r in reversed(found) if r['kind'] == 'dipole'), None)
    properties = None
    if geometry is not None and (charges or dipole):
        moment = tuple(float(x) for x in dipole['au']) if dipole else None
        props = Properties(geometry, {'mulliken': tuple(charges['mulliken'])} if charges else {}, {}, None, (),
                           moment, sqrt(sum(x * x for x in moment)) * AU_DEBYE if moment else None, None)
        properties = None if props.empty else props
    notes = (f"Sparrow: {error.get('type', '')}: {error.get('message', '')}",) if error else ()
    return Output(
        any(r['kind'] == 'done' for r in found),
        any(r['kind'] == 'optimized' for r in found),
        False,
        tuple(energies),
        frequencies,
        geometry,
        False,
        tuple(OptimizationStep(int(r['cycle']), float(r['energy']), _molecule(r['atoms'], program)) for r in steps)
        if len(steps) > 1 else (),
        vibration_geometry,
        vibrations,
        'Sparrow' if error else None,
        False,
        _molecule(first['atoms'], program) if first else None,
        properties,
        None,
        excitations,
        (),
        program,
        None,
        notes=notes,
    )
