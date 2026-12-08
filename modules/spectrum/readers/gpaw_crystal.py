"""Read the output of a GPAW job of a crystal (modules/sextant/gpaw_crystal.py, 0.368.0) — and of SIESTA
(modules/sextant/siesta_crystal.py, 0.369.0: the same records) — as a result of Quantum ESPRESSO (readers/qe.Result):
the window of the crystal shows them the same way.

§1 THEORY
    The records «@@AZIMUTH {json}» of the script: start, cell_step (each geometry of a relaxation), result (the energy in
    hartree, the cell rows in Å, the atoms in fractions, the pressure in kbar, the levels in eV), done, error.
§4 SPECIFICATION is_gpaw_crystal(text) -> bool; read(text) -> qe.Result (energy in Ry as that of pw.x,
    energy_hartree, pressures, steps, converged, done, error, cell, atoms, highest/lowest or fermi, magnetization);
    steps(text) -> [(energy hartree, cell rows, ((symbol, fractions), …))] — the start first (that of the first step).
§7 TESTS tests/spectrum/test_gpaw_crystal.py.
"""

import json

from modules.spectrum.readers.qe import RY_HARTREE, Result

MARK = '@@AZIMUTH '


def records(text):
    found = []
    for line in text.splitlines():
        if line.startswith(MARK):
            try:
                found.append(json.loads(line[len(MARK):]))
            except ValueError:
                continue
    return found


def is_gpaw_crystal(text, program='GPAW'):
    head = text[:200000]
    return MARK + '{"kind": "start", "program": "' + program + '"' in head and '"task": ' in head


def is_siesta_crystal(text):
    return is_gpaw_crystal(text, 'SIESTA')


def _geometry(record):
    cell = tuple(tuple(float(x) for x in row) for row in record['cell'])
    atoms = tuple((str(a[0]), tuple(float(x) for x in a[1:4])) for a in record['atoms'])
    return cell, atoms


def read(text):
    found = records(text)
    r = Result()
    start = next((x for x in found if x['kind'] == 'start'), {})
    name = str(start.get('program', 'GPAW'))
    r.version = f"{name} {start.get('version', '')}".strip()
    r.calculation = start.get('task', '')
    stepped = [x for x in found if x['kind'] == 'cell_step']
    final = next((x for x in reversed(found) if x['kind'] == 'result'), None)
    error = next((x for x in found if x['kind'] == 'error'), None)
    energies = [float(x['energy']) for x in stepped]
    if final is not None and (not energies or abs(energies[-1] - float(final['energy'])) > 1e-12):
        energies.append(float(final['energy']))
    r.energies = [e / RY_HARTREE for e in energies]  # Ry, as pw.x prints them
    if r.energies:
        r.energy = r.energies[-1]
        r.energy_hartree = energies[-1]
    r.pressures = [float(x['pressure']) for x in stepped] or ([float(final['pressure'])] if final else [])
    r.forces = [float(x['fmax']) for x in stepped]
    r.steps = len(stepped)
    r.done = any(x['kind'] == 'done' for x in found)
    r.converged = bool(final and final.get('converged'))
    r.error = f"{name}: {error.get('type', '')}: {error.get('message', '')}" if error else ''
    if final is not None:
        r.cell, r.atoms = _geometry(final)
        r.nat = len(r.atoms)
        r.highest, r.lowest, r.fermi = final.get('highest'), final.get('lowest'), final.get('fermi')
        r.magnetization = final.get('magnetization')
    elif stepped:
        r.cell, _ = _geometry(stepped[-1])
    return r


def steps(text):
    found = [x for x in records(text) if x['kind'] == 'cell_step']
    return [(float(x['energy']), *_geometry(x)) for x in found]
