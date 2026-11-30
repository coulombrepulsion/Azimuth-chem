"""The trajectory of a molecular dynamics run of xtb or ORCA as the steps of its result.

§1 PURPOSE
    A run of the task «Молекулярная динамика» leaves its frames next to the output: xtb — xtb.trj (XYZ frames, «energy:
    E gnorm: g xtb: …» on the comment lines), ORCA — trajectory.xyz of its %md block («# ORCA AIMD Position Step n,
    t=… fs, E_Pot=… Hartree»), with the temperatures in <name>-md-ener.csv. The frames become the steps of the result
    (Output.steps), so Compass plays them as it plays an optimization; Output.dynamics says they are not an
    optimization (no «не сошлась»), the notes say how many frames, over what time, at what mean temperature.
§2 ALGORITHM
    is_md(text, program): the xtb output of «--md» («normal exit of md()» or «Molecular Dynamics»), the ORCA output with
    «! … MD» (its echoed input) or «ORCA AIMD». frames(text): read_xyz_frames + the energy and the time of each comment
    line. attach(output, text, path): the steps, dynamics, notes; the output unchanged when no frames are beside it.
§4 SPECIFICATION
    is_md(text, program) -> bool; frames(text) -> [(Molecule, energy | None, time fs | None)];
    mean_temperature(path, program, text) -> K | None; attach(output, text, path) -> Output.
§7 TEST CASES
    tests/spectrum/test_dynamics.py — water, xtb 6.7.1 --md (tests/data/xtb_md) and ORCA 6.0.1 B3LYP/def2-SVP 20 steps
    (tests/data/orca_md).
"""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

from azimuth.i18n import tr
from modules.spectrum.readers.results import NUMBER, OptimizationStep

XTB_FILE = 'xtb.trj'
ORCA_FILE = 'trajectory.xyz'


def is_md(text, program):
    if program.startswith('xtb'):
        return 'normal exit of md()' in text or bool(re.search(r'Molecular Dynamics', text))
    return 'ORCA AIMD' in text or bool(re.search(r'^\|\s*\d+>\s*!.*\bMD\b', text, re.M))


def frames(text):
    from modules.compass.chemistry.formats import read_xyz_frames

    try:
        found = read_xyz_frames(text)
    except ValueError:
        return []
    out = []
    for frame in found:
        title = frame.title or ''
        energy = re.search(r'(?:energy:|E_Pot=)\s*(' + NUMBER + ')', title)
        time = re.search(r't=\s*(' + NUMBER + r')\s*fs', title)
        out.append((frame, float(energy[1]) if energy else None, float(time[1]) if time else None))
    return out


def mean_temperature(path, program, text):
    """The mean temperature of the run: xtb prints it («T : 419.0»), ORCA writes it per step to …-md-ener.csv."""
    if program.startswith('xtb'):
        found = re.findall(r'^\s*T\s*:\s*(' + NUMBER + ')', text, re.M)
        return float(found[-1]) if found else None
    if path is None:
        return None
    csv = Path(path).with_name(Path(path).stem + '-md-ener.csv')
    try:
        rows = [line.split(';') for line in csv.read_text(encoding='utf-8', errors='replace').splitlines()
                if line.strip() and not line.lstrip().startswith('#')]
        values = [float(r[5]) for r in rows[1:] if len(r) > 5 and r[5].strip()]  # step 0 is the initial velocities
    except (OSError, ValueError):
        return None
    return sum(values) / len(values) if values else None


def attach(output, text, path):
    """The frames beside the output as its steps (output unchanged without them)."""
    program = output.program or 'ORCA'
    if path is None or not is_md(text, program):
        return output
    name = XTB_FILE if program.startswith('xtb') else ORCA_FILE
    try:
        trajectory = Path(path).with_name(name).read_text(encoding='utf-8', errors='replace')
    except OSError:
        return output
    found = frames(trajectory)
    if not found:
        return output
    label = 'xtb' if program.startswith('xtb') else 'ORCA'
    steps = tuple(OptimizationStep(k + 1, energy, replace(frame, title=tr('{} · МД, кадр {}').format(label, k + 1)))
                  for k, (frame, energy, _) in enumerate(found))
    span = found[-1][2]
    temperature = mean_temperature(path, program, text)
    note = tr('Молекулярная динамика: {} кадров').format(len(steps)) + (
        tr(', {} фс').format(f'{span:g}') if span is not None else '') + (
        tr(', средняя температура {} K').format(f'{temperature:.0f}') if temperature is not None else '') + '.'
    return replace(output, steps=steps, dynamics=True, notes=(note,) + tuple(output.notes or ()))
