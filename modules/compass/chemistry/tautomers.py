"""The tautomers of a structure by RDKit (rdkit_tautomers.py run by the Python with RDKit), in 3D, as an SDF.

§1 THEORY
    Tautomers differ by where a proton sits and so by the pattern of double bonds (keto ⇄ enol, amide ⇄ imidic acid,
    2-pyridone ⇄ 2-hydroxypyridine, the N-H of an imidazole or a tetrazole); which one prevails in solution is a
    question of their free energies — a quantum-chemical calculation with a solvent model (Sextant), not of a force
    field. RDKit lists them by the transformation rules of Sitzmann et al. (2010) and names a canonical one (its score:
    aromatic rings, C=O over C=N … — a rule, not an energy).
§2 ALGORITHM
    The structure as an SDF (embed3d.sdf_of: its bonds and orders, hydrogens, formal charges) → rdkit_tautomers.py → an
    SDF of the tautomers in 3D (ETKDG + MMFF94) with their SMILES, number, canonical mark, field and energy.
§4 SPECIFICATION
    SCRIPT; run(python, molecule, formal=(), target, limit=20, timeout=600) -> the number of tautomers written to target
    (ValueError: no script, RDKit did not start or found none).
§7 TESTS tests/compass/test_tautomers.py — 2-hydroxypyridine ⇄ 2-pyridone, acetylacetone (where RDKit is).
"""

import subprocess
import tempfile
from pathlib import Path

from azimuth.i18n import tr

SCRIPT = Path(__file__).with_name('rdkit_tautomers.py')


def run(python, molecule, target, formal=(), limit=20, timeout=600):
    from modules.compass.chemistry import embed3d

    if not SCRIPT.is_file():
        raise ValueError(tr('Нет файла rdkit_tautomers.py рядом с программой — переустановите Азимут.'))
    with tempfile.TemporaryDirectory(prefix='azimuth-tautomers-') as folder:
        source = Path(folder) / 'in.sdf'
        source.write_text(embed3d.sdf_of([molecule], [tuple(formal)] if formal else None), encoding='utf-8')
        try:
            done = subprocess.run([str(python), '-I', str(SCRIPT), str(source), str(target), str(int(limit))],
                                  capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ValueError(tr('RDKit не ответил за {} с.').format(timeout)) from None
        except OSError as exc:
            raise ValueError(tr('RDKit не запустился: ') + str(exc)) from None
    said = [line for line in done.stdout.splitlines() if line.startswith('error:')]
    if done.returncode != 0 or said or not Path(target).is_file():
        why = said[0][6:].strip() if said else ((done.stderr.strip().splitlines() or [''])[-1])
        raise ValueError(tr('RDKit не нашёл таутомеров: ') + (why or tr('код {}').format(done.returncode)))
    return Path(target).read_text(encoding='utf-8', errors='replace').count('$$$$')
