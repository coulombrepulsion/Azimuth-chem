"""Descriptors of a molecule by RDKit, as Spartan gives them: logP by Crippen, the polar surface area (TPSA), the donors
and acceptors of hydrogen bonds, the rotatable bonds and the rule of five of Lipinski.

§1 THEORY
    logP (octanol/water) and the molar refractivity of Wildman & Crippen (J. Chem. Inf. Comput. Sci. 1999, 39, 868):
    sums of contributions of 68 atom types. TPSA (Ertl, Rohde, Selzer, J. Med. Chem. 2000, 43, 3714): the polar
    surface area as a sum of tabulated contributions of N and O by their environment — a quick stand-in for the 3D
    polar area. The rule of five (Lipinski 1997): an oral drug rarely breaks more than one of MW ≤ 500, logP ≤ 5,
    donors (OH + NH) ≤ 5, acceptors (N + O) ≤ 10. All of them are 2D descriptors: they follow the bonds and charges,
    not the coordinates.
§2 ALGORITHM
    RDKit is not a dependency of Azimuth: the Python with it (embed3d.find_python, or the one chosen) runs
    rdkit_descriptors.py on an SDF of the structure (embed3d.sdf_of: its bonds with their orders, its hydrogens, the
    formal charges of the file) and prints a JSON line per record; read back into Descriptors. lipinski() counts the
    broken rules; text() is the report of «Инструменты → Дескрипторы (RDKit)…».
§3 APPLICATIONS
    modules/compass/actions/structure_measures.show_descriptors.
§4 SPECIFICATION
    SCRIPT; Descriptors(logp, mr, tpsa, donors, acceptors, rotatable, weight, heavy, rings, aromatic_rings);
    run(python, molecules, formal=None, timeout=120) -> [Descriptors | str (why it failed)]; search(python, molecules,
    formal=None, smarts='', reference=None, reference_smiles='') -> [dict | str] (0.329.0: the table of a series);
    lipinski(d) -> [broken rule]; text(d) -> str.
§6 NOTES
    The bond orders are those of the structure: a molecule from XYZ gets them by builder.connections — a wrong order
    (a radical, an odd charge) changes TPSA and logP; the formal charges of a MOL/SDF are passed on. Beside this module
    in the .exe as a data file (packaging/azimuth.spec), as rdkit_embed.py.
§7 TESTS
    tests/compass/test_rdkit_descriptors.py — a fake «Python» (the JSON read, the order, a failed record, the rule of
    five) and, where RDKit is found on the computer, ethanol and aspirin against the values of RDKit.
§8' ROBUSTNESS / ERRORS
    ValueError: no script, the process did not start, ended with an error or timed out, fewer lines than records.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from azimuth.i18n import tr

SCRIPT = Path(__file__).with_name('rdkit_descriptors.py')


@dataclass(frozen=True)
class Descriptors:
    logp: float
    mr: float
    tpsa: float
    donors: int
    acceptors: int
    rotatable: int
    weight: float
    heavy: int
    rings: int
    aromatic_rings: int


def run(python, molecules, formal=None, timeout=120):
    from modules.compass.chemistry import embed3d

    if not SCRIPT.is_file():
        raise ValueError(tr('Нет файла rdkit_descriptors.py рядом с программой — переустановите Азимут.'))
    with tempfile.TemporaryDirectory(prefix='azimuth-descriptors-') as folder:
        source = Path(folder) / 'in.sdf'
        source.write_text(embed3d.sdf_of(molecules, formal), encoding='utf-8')
        try:
            done = subprocess.run([str(python), '-I', str(SCRIPT), str(source)], capture_output=True, text=True,
                                  encoding='utf-8', errors='replace', timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ValueError(tr('RDKit не ответил за {} с.').format(timeout)) from None
        except OSError as exc:
            raise ValueError(tr('RDKit не запустился: ') + str(exc)) from None
    lines = [line for line in done.stdout.splitlines() if line.startswith('{')]
    if done.returncode != 0 or len(lines) < len(molecules):
        said = (done.stderr.strip().splitlines() or [''])[-1]
        raise ValueError(tr('RDKit не посчитал дескрипторы: ') + (said or tr('код {}').format(done.returncode)))
    out = []
    for line in lines[:len(molecules)]:
        data = json.loads(line)
        if data.get('ok'):
            out.append(Descriptors(float(data['logp']), float(data['mr']), float(data['tpsa']), int(data['donors']),
                                   int(data['acceptors']), int(data['rotatable']), float(data['weight']),
                                   int(data['heavy']), int(data['rings']), int(data['aromatic_rings'])))
        else:
            out.append(str(data.get('why') or '?'))
    return out


def search(python, molecules, formal=None, smarts='', reference=None, reference_smiles='', timeout=300):
    """One run of RDKit over the molecules (0.329.0, the table of a series): per molecule a dict — 'descriptors'
    (Descriptors), 'smiles', 'matches' ([[atoms]] of the SMARTS, when given), 'similarity' (Tanimoto to the molecule
    reference — its number among them — or to reference_smiles, when given) — or the text why RDKit could not.
    ValueError: a SMARTS or SMILES RDKit does not read, and as run()."""
    from modules.compass.chemistry import embed3d

    if not SCRIPT.is_file():
        raise ValueError(tr('Нет файла rdkit_descriptors.py рядом с программой — переустановите Азимут.'))
    query = {}
    if smarts:
        query['smarts'] = smarts
    if reference is not None:
        query['reference'] = int(reference)
    if reference_smiles:
        query['reference_smiles'] = reference_smiles
    with tempfile.TemporaryDirectory(prefix='azimuth-search-') as folder:
        source = Path(folder) / 'in.sdf'
        source.write_text(embed3d.sdf_of(molecules, formal), encoding='utf-8')
        asked = Path(folder) / 'query.json'
        asked.write_text(json.dumps(query), encoding='utf-8')
        try:
            done = subprocess.run([str(python), '-I', str(SCRIPT), str(source), str(asked)], capture_output=True,
                                  text=True, encoding='utf-8', errors='replace', timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ValueError(tr('RDKit не ответил за {} с.').format(timeout)) from None
        except OSError as exc:
            raise ValueError(tr('RDKit не запустился: ') + str(exc)) from None
    lines = [json.loads(line) for line in done.stdout.splitlines() if line.startswith('{')]
    if lines and lines[0].get('query'):
        raise ValueError(tr('RDKit не разобрал образец ({}): проверьте запись.').format(lines[0].get('why', '')))
    if done.returncode != 0 or len(lines) < len(molecules):
        said = (done.stderr.strip().splitlines() or [''])[-1]
        raise ValueError(tr('RDKit не выполнил поиск: ') + (said or tr('код {}').format(done.returncode)))
    out = []
    for data in lines[:len(molecules)]:
        if not data.get('ok'):
            out.append(str(data.get('why') or '?'))
            continue
        out.append({'descriptors': Descriptors(float(data['logp']), float(data['mr']), float(data['tpsa']),
                                               int(data['donors']), int(data['acceptors']), int(data['rotatable']),
                                               float(data['weight']), int(data['heavy']), int(data['rings']),
                                               int(data['aromatic_rings'])),
                    'smiles': data.get('smiles', ''), 'matches': data.get('match') if smarts else None,
                    'similarity': data.get('similarity')})
    return out


def lipinski(d):
    rules = ((d.weight > 500, tr('M > 500 г/моль')), (d.logp > 5, 'logP > 5'),
             (d.donors > 5, tr('доноров > 5')), (d.acceptors > 10, tr('акцепторов > 10')))
    return [text for broken, text in rules if broken]


def text(d):
    broken = lipinski(d)
    return '\n'.join([
        tr('logP (Криппен): ') + f'{d.logp:.2f}',
        tr('Молярная рефракция (Криппен): ') + f'{d.mr:.2f} ' + tr('см³/моль'),
        tr('Полярная площадь поверхности TPSA: ') + f'{d.tpsa:.2f} Å²',
        tr('Доноры водородной связи (OH, NH): ') + str(d.donors),
        tr('Акцепторы водородной связи (N, O): ') + str(d.acceptors),
        tr('Вращающиеся связи: ') + str(d.rotatable),
        tr('Молекулярная масса: ') + f'{d.weight:.2f} ' + tr('г/моль'),
        tr('Тяжёлых атомов: {}; колец: {}, из них ароматических: {}').format(d.heavy, d.rings, d.aromatic_rings), '',
        (tr('Правило пяти Липински: выполнено') if not broken else
         tr('Правило пяти Липински: нарушено {} из 4 ({})').format(len(broken), ', '.join(broken))),
        '',
        tr('RDKit: logP и рефракция — Wildman, Crippen (1999), TPSA — Ertl (2000) по N и O; дескрипторы двумерные — '
           'зависят от связей и зарядов, не от геометрии.')])
