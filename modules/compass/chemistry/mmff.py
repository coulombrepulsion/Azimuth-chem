"""MMFF94 by RDKit for the structure of Compass: «Правка → Геометрия → Оптимизировать (MMFF94, RDKit)».

§1 THEORY
    MMFF94 (Halgren, J. Comput. Chem. 1996, 17, 490) — the force field of Merck made for organic and drug-like
    molecules from ab initio data: better conformations and hydrogen bonds than UFF for them, no parameters for most
    metals. MMFF94s — its variant with flat sp² nitrogens of amides and anilines (Halgren 1999), for minimizations.
§2 ALGORITHM
    RDKit is not a dependency of Azimuth: the Python with it (embed3d.find_python) runs rdkit_mmff.py on an SDF of the
    structure (embed3d.sdf_of: its bonds with their orders, its hydrogens, the formal charges of the file) with the
    atoms not selected held in place (none when nothing is selected or everything is); the coordinates come back by the
    atom numbers, the bonds of the structure stay.
§3 APPLICATIONS
    modules/compass/workspace.optimize_mmff.
§4 SPECIFICATION
    SCRIPT; VARIANTS; Result(molecule, start, energy, converged) kcal/mol; optimize(python, molecule, selected=None,
    formal=None, variant='MMFF94', timeout=300) -> Result.
§6 NOTES
    Beside this module in the .exe as a data file (packaging/azimuth.spec), as rdkit_embed.py.
§7 TESTS
    tests/compass/test_mmff.py — with RDKit found on the computer: ethane from a stretched start to C–C 1.51 Å, the
    held atoms not moved, a structure without parameters refused.
§8' ROBUSTNESS / ERRORS
    ValueError: no script, an unknown variant, the process did not start or timed out, RDKit refused the structure (its
    reason), the atoms written back differ in number.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from azimuth.i18n import tr

SCRIPT = Path(__file__).with_name('rdkit_mmff.py')
VARIANTS = ('MMFF94', 'MMFF94s')


@dataclass(frozen=True)
class Result:
    molecule: object
    start: float
    energy: float
    converged: bool


def optimize(python, molecule, selected=None, formal=None, variant='MMFF94', timeout=300):
    from azimuth.core import Atom, Molecule
    from modules.compass.chemistry import embed3d, formats

    if variant not in VARIANTS:
        raise ValueError(tr('Неизвестный вариант MMFF: {}.').format(variant))
    if not SCRIPT.is_file():
        raise ValueError(tr('Нет файла rdkit_mmff.py рядом с программой — переустановите Азимут.'))
    moving = set(selected or ())
    held = [] if not moving or len(moving) >= len(molecule.atoms) else \
        [i for i in range(len(molecule.atoms)) if i not in moving]
    with tempfile.TemporaryDirectory(prefix='azimuth-mmff-') as folder:
        source, target = Path(folder) / 'in.sdf', Path(folder) / 'out.sdf'
        source.write_text(embed3d.sdf_of([molecule], [formal or ()]), encoding='utf-8')
        try:
            done = subprocess.run([str(python), '-I', str(SCRIPT), str(source), str(target), variant,
                                   ','.join(map(str, held))], capture_output=True, text=True, encoding='utf-8',
                                  errors='replace', timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ValueError(tr('RDKit не ответил за {} с.').format(timeout)) from None
        except OSError as exc:
            raise ValueError(tr('RDKit не запустился: ') + str(exc)) from None
        lines = [line for line in done.stdout.splitlines() if line.startswith('{')]
        if not lines:
            said = (done.stderr.strip().splitlines() or [''])[-1]
            raise ValueError(tr('RDKit не посчитал MMFF: ') + (said or tr('код {}').format(done.returncode)))
        data = json.loads(lines[-1])
        if not data.get('ok'):
            raise ValueError(tr('{} не применимо к этой структуре: {}').format(variant, data.get('why') or '?'))
        back = formats.read_sdf_records(target.read_text(encoding='utf-8'))
    if not back or len(back[0].atoms) != len(molecule.atoms):
        raise ValueError(tr('RDKit вернул другое число атомов.'))
    atoms = tuple(Atom(a.symbol, b.x, b.y, b.z) for a, b in zip(molecule.atoms, back[0].atoms))
    return Result(Molecule(molecule.title, atoms, molecule.bonds), float(data['start']), float(data['energy']),
                  bool(data['converged']))
