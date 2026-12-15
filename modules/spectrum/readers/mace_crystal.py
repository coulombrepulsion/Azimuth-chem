"""The output of a MACE job of a crystal (modules/sextant/mace_crystal.py): the records «@@AZIMUTH {json}».

records(text) -> [dict]; summary(text) -> what the job gave, for azimuth/headless_crystal.result:
    program, model, task, atoms, done, converged, error; energy_ev, energy_ev_per_atom, pressure_gpa, fmax_ev_a,
    cell_rows (3 × 3 Å, of the last geometry), steps (of a relaxation); equation_of_state (points [V Å³, E eV], V₀,
    V₀ per atom, B₀ GPa, B₀′, E₀, the edge scale at V₀); phonons (the supercell, the frequencies at Γ and at the named
    points of the path, THz); dynamics (one entry per temperature: the mean temperature, the first peak and the first
    minimum of g(r), the neighbours to it, the mean square displacement, the file of g(r)); progress — the last
    record of a job that still runs. A job that printed nothing of its own gives {'done': False}.
Tests: tests/sextant/test_mace_crystal.py.
"""

import json

MARK = '@@AZIMUTH '


def records(text):
    found = []
    for line in str(text).splitlines():
        at = line.find(MARK)
        if at < 0:
            continue
        try:
            item = json.loads(line[at + len(MARK):])
        except ValueError:
            continue
        if isinstance(item, dict) and 'kind' in item:
            found.append(item)
    return found


def summary(text):
    items = records(text)
    out = {'program': 'MACE', 'done': any(r['kind'] == 'done' for r in items), 'converged': False}
    start = next((r for r in items if r['kind'] == 'start'), None)
    if start:
        out.update(program=f"MACE {start.get('version', '')}".strip(), model=start.get('model'), task=start.get('task'),
                   atoms=start.get('atoms'))
    error = next((r for r in reversed(items) if r['kind'] == 'error'), None)
    if error:
        out['error'] = f"{error.get('type', '')}: {error.get('message', '')}".strip(': ')
    steps = [r for r in items if r['kind'] == 'cell_step']
    if steps:
        out['steps'] = len(steps)
    result = next((r for r in reversed(items) if r['kind'] == 'result'), None)
    last = result or (steps[-1] if steps else None)
    if last:
        out.update(energy_ev=last.get('energy_ev'), energy_ev_per_atom=last.get('energy_ev_per_atom'),
                   pressure_gpa=last.get('pressure_gpa'), fmax_ev_a=last.get('fmax'), cell_rows=last.get('cell'),
                   volume_a3=last.get('volume'))
    if result:
        out['converged'] = bool(result.get('converged'))
        if result.get('seconds') is not None:
            out['seconds'] = result['seconds']
        if result.get('eos'):
            out['equation_of_state'] = result['eos']
        if result.get('gamma_thz') is not None:
            out['phonons'] = {k: result[k] for k in ('supercell', 'supercell_atoms', 'displacements', 'gamma_thz',
                                                     'gamma_cm', 'points_thz', 'lowest_thz', 'highest_thz') if k in result}
        if result.get('md'):
            out['dynamics'] = result['md']
    else:
        points = [r for r in items if r['kind'] == 'eos_point']
        if points:
            out['equation_of_state'] = {'points': [[p['volume'], p['energy_ev']] for p in points], 'unfinished': True}
        finished = [{k: v for k, v in r.items() if k not in ('kind', 'r', 'g')} for r in items if r['kind'] == 'md_result']
        if finished:
            out['dynamics'] = finished
        going = next((r for r in reversed(items) if r['kind'] in ('md_progress', 'displacement', 'eos_point', 'md_start')),
                     None)
        if going and not out['done']:
            out['progress'] = going
    return out


def radial(text, temperature=None):
    """(r, g) of the dynamics at a temperature (the first one when None), or None."""
    for r in records(text):
        if r['kind'] == 'md_result' and (temperature is None or abs(r['temperature'] - temperature) < 1e-6):
            return r['r'], r['g']
    return None
