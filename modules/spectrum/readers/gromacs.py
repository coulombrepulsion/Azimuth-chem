"""A run of GROMACS as a result of Spectrum: md.log of mdrun, with the energies, the RMSD and the trajectory beside it.

§1 PURPOSE
    The owner, 2026-12-05: the plots of a molecular dynamics run of GROMACS in Spectrum, not only in the window of the
    run. The log of the production run (md.log of the chain of modules/sextant/gromacs_inputs.py) opens as any output —
    «Файл → Открыть» in Compass or Spectrum, «Открыть результат» of the window of the run: the frames of the trajectory
    are the steps (Compass plays them), the energies, the temperature, the pressure, the density and the RMSD of a
    protein are the series of the tab «МД» of Spectrum (modules/spectrum/views/md_view.py).
§2 ALGORITHM
    is_gromacs(text): the banner «:-) GROMACS - gmx mdrun, <version> (-:» of the log. read_gromacs(text, path): the
    version; normal_exit — «Finished mdrun»; beside a log named md.log (the production run): md_energy.xvg and
    md_rmsd.xvg (gromacs_results.folder_result, rmsd) → md_series, their summary → notes; the trajectory md_whole.xtc
    (md.xtc) with its atoms of md_whole.gro (formats_xdr.xdr_trajectory) → steps and geometry (the last frame). Another
    log (em, nvt, npt) or a log without the files beside: what it says (version, end), no series.
§4 SPECIFICATION
    is_gromacs(text) -> bool; read_gromacs(text, path=None) -> Output (program 'GROMACS <version>', dynamics=True,
    md_series=(Series, …)).
§7 TESTS tests/spectrum/test_gromacs_reader.py.
"""

import re
from pathlib import Path

from azimuth.i18n import tr

BANNER = re.compile(r':-\) GROMACS - gmx mdrun, (\S+) \(-:')


def is_gromacs(text):
    return BANNER.search(text[:5000]) is not None


def read_gromacs(text, path=None):
    from dataclasses import replace

    from modules.sextant import gromacs_results as gr
    from modules.spectrum.readers.results import OptimizationStep, Output

    found = BANNER.search(text[:5000])
    version = found.group(1).replace('-conda_forge', '') if found else ''
    normal = 'Finished mdrun' in text
    series, steps, geometry, notes = (), (), None, []
    if path is not None and Path(path).name == 'md.log':
        folder = Path(path).parent
        try:
            energy, trajectory = gr.folder_result(folder)
            rmsd = gr.rmsd(folder)
        except (ValueError, OSError):
            energy, trajectory, rmsd = None, None, None
        series = tuple(s for s in (energy, rmsd) if s is not None)
        if energy is not None:
            notes += gr.lines(energy)
        if rmsd is not None:
            notes += gr.lines(rmsd)[1:]
        if trajectory is not None:
            from modules.compass.chemistry import formats_xdr

            try:
                made = formats_xdr.xdr_trajectory(trajectory)
            except (ValueError, OSError) as exc:
                notes.append(tr('Траектория не прочитана: ') + str(exc))
            else:
                times = getattr(made, 'times', ())
                steps = tuple(OptimizationStep(k + 1, None, replace(
                    s.geometry, title=tr('GROMACS · МД, {} пс').format(f'{times[k]:g}') if k < len(times) else
                    s.geometry.title)) for k, s in enumerate(made.steps))
                geometry = steps[-1].geometry if steps else None
                notes.append(tr('Траектория: {} кадров ({}) — в Компасе (☰ над моделью).').format(
                    len(steps), Path(trajectory).name))
    if not normal:
        notes.insert(0, tr('mdrun не дошёл до конца: в журнале нет «Finished mdrun».'))
    return Output(normal_exit=normal, optimization_converged=False, scf_failed=False, energies=(), frequencies=(),
                  geometry=geometry, demo=False, steps=steps, program=f'GROMACS {version}'.strip(),
                  notes=tuple(notes), dynamics=True, md_series=series)
