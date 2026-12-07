"""The folders of the calculations for a language model (0.354.0): which there are, and their files copied where the
work needs them — tools/azimuth_mcp.py (azimuth_calculations, azimuth_copy_outputs).

§1 PURPOSE
    The owner, 2026-12-07 («файлы и картинки»): the outputs of the calculations on the Mac had to be carried into the
    project (tests/data, a folder of an article) by a temporary test; the folder of the calculations was not visible
    to the model at all.
§2 RULES
    1. calculations(): the folders of the calculations (runner.default_jobs_root, or root), the newest first; a folder
       is named «<date>_<time>_<formula or title>_<program>» by Sextant. Filtered by a text in the name (any case), the
       program, the day from which (YYYY-MM-DD); at most `limit` (≤ LIMIT). For each: its output, whether it ended
       normally (the mark of its program), the last energy, the size. Nothing is read beyond the end of an output
       (TAIL bytes) — a listing of hundreds of folders stays quick.
    2. copy_outputs(): files or whole folders of calculations copied into `to`, which must lie under the home folder
       of the user or the folder of the program; only the files of the kinds asked (suffixes, default KINDS); a file
       already there is never written over — a number is added; `names` renames by the stem of the source
       ({"H3N_B3LYP_def2-TZVP": "NH3"}) keeping the suffix. Nothing is moved or deleted.
§3 INTERFACE
    calculations(text='', program='', since='', limit=50, root=None) -> [dict];
    copy_outputs(paths, to, kinds=KINDS, names=None, program_root=None) -> {copied: [[from, to]], skipped: [...]}.
§7 TESTS tests/core/test_headless.py::test_the_folders_of_the_calculations_are_listed_and_copied.
"""

import re
import shutil
import time
from pathlib import Path

LIMIT = 300
TAIL = 200_000
KINDS = ('.inp', '.out', '.xyz')
PROGRAMS = ('orca', 'gaussian', 'psi4', 'xtb', 'crest', 'mopac', 'gamess', 'nwchem', 'qe', 'cp2k')
ROOT = Path(__file__).resolve().parent.parent


def _program_of(name):
    tail = name.rsplit('_', 1)[-1].split('-')[0].lower()
    return tail if tail in PROGRAMS else ''


def _output(folder):
    found = sorted((p for p in folder.iterdir() if p.suffix in ('.out', '.log') and p.is_file()
                    and not p.name.startswith(('slurm', 'stdout'))), key=lambda p: p.stat().st_size, reverse=True)
    return found[0] if found else None


def calculations(text='', program='', since='', limit=50, root=None):
    from modules.sextant import runner

    root = Path(root) if root else runner.default_jobs_root()
    if not root.is_dir():
        return []
    if since and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(since)):
        raise ValueError('since is a day: YYYY-MM-DD')
    limit = max(1, min(int(limit or 50), LIMIT))
    folders = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    out = []
    for folder in folders:
        name = folder.name
        kind = _program_of(name)
        if text and str(text).lower() not in name.lower() or program and kind != str(program).lower():
            continue
        if since and name[:10] < since:
            continue
        row = {'folder': str(folder), 'program': kind,
               'modified': time.strftime('%Y-%m-%d %H:%M', time.localtime(folder.stat().st_mtime))}
        output = _output(folder)
        if output is not None:
            tail = runner._read_end(output, TAIL)
            _cycles, energy = runner.progress(kind or 'orca', tail, folder)
            row.update(output=str(output), size_kb=round(output.stat().st_size / 1024),
                       ended_normally=bool(kind) and runner.finished_normally(kind, tail, 0),
                       last_energy_hartree=energy)
        out.append(row)
        if len(out) >= limit:
            break
    return out


def _allowed(target, program_root):
    target = Path(target).expanduser().resolve()
    roots = [Path.home().resolve(), Path(program_root or ROOT).resolve()]
    if not any(target == r or r in target.parents for r in roots):
        raise ValueError(f'files are copied under the home folder or the folder of the program only, not {target}')
    return target


def copy_outputs(paths, to, kinds=KINDS, names=None, program_root=None):
    from azimuth.window_control import free_name

    if not isinstance(paths, list) or not paths:
        raise ValueError('paths: a list of files or folders of calculations')
    target = _allowed(to, program_root)
    target.mkdir(parents=True, exist_ok=True)
    suffixes = tuple(s if s.startswith('.') else '.' + s for s in (kinds or KINDS))
    names = dict(names or {})
    copied, skipped = [], []
    for given in paths:
        source = Path(str(given)).expanduser()
        if source.is_dir():
            files = sorted(p for p in source.iterdir() if p.is_file() and p.suffix in suffixes)
        elif source.is_file():
            files = [source]
        else:
            skipped.append([str(source), 'not found'])
            continue
        for file in files:
            stem = names.get(file.stem, file.stem)
            if not re.fullmatch(r'[\w .,+()\-]{1,120}', stem):
                raise ValueError(f'a name of a file: letters, digits, « .,+()-», not {stem!r}')
            place = free_name(target / (stem + file.suffix))
            shutil.copy2(file, place)
            copied.append([str(file), str(place)])
    return {'copied': copied, 'skipped': skipped, 'to': str(target)}
