"""The result of a GROMACS run of Azimuth: the energies of «gmx energy» (.xvg), their averages, the trajectory.

§1 THEORY
    The averages of a molecular dynamics run are taken over its production part; their uncertainty is not the spread
    of the values (neighbouring frames are correlated) but that of block averages: the run cut into BLOCKS equal blocks,
    the standard deviation of their means / √(BLOCKS − 1) — the error estimate of «gmx analyze -ee» in its simplest form
    (Flyvbjerg, Petersen 1989). The temperature fluctuates by T·√(2/(3N)) per frame in a canonical ensemble of N atoms,
    the pressure of a small box by hundreds of bar: only the average means something.
§2 ALGORITHM
    read_xvg(text) -> Series(time (ps), columns {legend: values}, units {legend: unit}): the lines of «@ s<k> legend» and
    the numbers; the comments «#» and «@» left out. summary(series) -> {legend: (mean, error, unit)}; lines(series) ->
    the text of the summary. folder_result(folder) -> (series | None, trajectory path | None).
§4 SPECIFICATION
    Series(time, columns, units); read_xvg(text); summary(series, blocks=BLOCKS); lines(series, settings=None);
    folder_result(folder); rmsd(folder) -> Series of 'RMSD' (nm) | None (a protein, 0.320.0).
§7 TESTS tests/sextant/test_gromacs_results.py (an xvg of GROMACS 2026.3, tests/data/gromacs).
"""

import math
import re
from dataclasses import dataclass
from pathlib import Path

BLOCKS = 5
UNITS = {'Potential': 'kJ/mol', 'Kinetic En.': 'kJ/mol', 'Total Energy': 'kJ/mol', 'Temperature': 'K',
         'Pressure': 'bar', 'Density': 'kg/m^3', 'Volume': 'nm^3', 'Box-X': 'nm'}


@dataclass(frozen=True)
class Series:
    time: tuple
    columns: dict
    units: dict


def read_xvg(text):
    legends, units, rows = {}, {}, []
    for line in (text or '').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('@'):
            found = re.match(r'@\s*s(\d+)\s+legend\s+"(.*)"', line)
            if found:
                legends[int(found.group(1))] = found.group(2)
            continue
        try:
            rows.append([float(w) for w in line.split()])
        except ValueError:
            continue
    if not rows:
        raise ValueError('в файле .xvg нет чисел')
    width = min(len(r) for r in rows)
    names = [legends.get(k, f'y{k}') for k in range(width - 1)]
    columns = {name: tuple(r[k + 1] for r in rows) for k, name in enumerate(names)}
    for name in names:  # the y label of gmx energy lists each kind of unit once, not one per column
        units[name] = UNITS.get(name, '')
    return Series(tuple(r[0] for r in rows), columns, units)


def _block_error(values, blocks=BLOCKS):
    n = len(values) // blocks
    if n < 1 or blocks < 2:
        return float('nan')
    means = [sum(values[k * n:(k + 1) * n]) / n for k in range(blocks)]
    mean = sum(means) / blocks
    return math.sqrt(sum((m - mean) ** 2 for m in means) / (blocks - 1)) / math.sqrt(blocks)


def summary(series, blocks=BLOCKS):
    out = {}
    for name, values in series.columns.items():
        out[name] = (sum(values) / len(values), _block_error(values, blocks), series.units.get(name, ''))
    return out


NAMES = {'RMSD': 'RMSD остова белка', 'Potential': 'Потенциальная энергия', 'Kinetic En.': 'Кинетическая энергия', 'Total Energy': 'Полная энергия',
         'Temperature': 'Температура', 'Pressure': 'Давление', 'Density': 'Плотность'}


def lines(series):
    from azimuth.i18n import tr

    out = [tr('Рабочая МД: {} кадров энергии, {}–{} пс.').format(len(series.time), f'{series.time[0]:g}',
                                                                  f'{series.time[-1]:g}')]
    for name, (mean, error, unit) in summary(series).items():
        shown = tr(NAMES.get(name, name))
        if name == 'Density':  # kg/m³ → g/cm³
            out.append(tr('{}: {} ± {} г/см³').format(shown, f'{mean / 1000:.4f}', f'{error / 1000:.4f}'))
        elif math.isnan(error):  # fewer values than blocks: the mean alone
            out.append(f'{shown}: {mean:.2f} {unit}'.rstrip())
        else:
            out.append(f'{shown}: {mean:.2f} ± {error:.2f} {unit}'.rstrip())
    return out


def rmsd(folder):
    """The RMSD of the backbone (md_rmsd.xvg of gmx rms, nm against ps) as a Series of one column 'RMSD', else None."""
    path = Path(folder) / 'md_rmsd.xvg'
    if not path.is_file():
        return None
    found = read_xvg(path.read_text(encoding='utf-8', errors='replace'))
    values = next(iter(found.columns.values()))
    return Series(found.time, {'RMSD': values}, {'RMSD': 'nm'})


def folder_result(folder):
    folder = Path(folder)
    energy = folder / 'md_energy.xvg'
    series = read_xvg(energy.read_text(encoding='utf-8', errors='replace')) if energy.is_file() else None
    for name in ('md_whole.xtc', 'md.xtc'):
        if (folder / name).is_file():
            return series, folder / name
    return series, None
