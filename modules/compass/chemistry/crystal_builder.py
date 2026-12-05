"""A crystal from scratch: the space group, the cell and the atoms of the asymmetric unit → the cell (as a CIF).

§1 THEORY
    International Tables for Crystallography vol. A: a crystal is its lattice (a, b, c, α, β, γ), its space group (the
    operations — space_groups.py, 530 settings) and the atoms of the asymmetric unit; the operations make the others.
    An atom on a special position (on a mirror, an axis, a centre of inversion) is made several times at one point:
    one copy is kept — its multiplicity is the order of the group over that of its site symmetry, as the Wyckoff
    letters list them (NaCl, F m -3 m: Na at 0,0,0 — 4a, multiplicity 4; a general position — 192). The crystal
    system fixes the cell: cubic a = b = c, α = β = γ = 90°; tetragonal a = b, all 90°; hexagonal and trigonal (hexagonal
    axes) a = b, γ = 120°; rhombohedral axes a = b = c, α = β = γ; orthorhombic all 90°; monoclinic — the two angles
    at the unique axis 90° (b: α = γ = 90°, as the setting says); triclinic free.
§2 ALGORITHM
    group(text): a number (1–230) or a symbol (Hermann–Mauguin, Hall), with its setting (':1', ':2', ':H', ':R') —
    space_groups.find. system(entry) from the number (and the setting: ':R' rhombohedral; a monoclinic setting by its
    unique axis, from the symbol). cell(entry, a, b, c, α, β, γ): the values the system fixes replaced. sites(entry,
    cell, atoms): each atom made by the operations (crystal.unit_cell) — its multiplicity, and two atoms at one point an
    error. cif(...): the CIF of it (_space_group_symop_operation_xyz of every operation) — what Compass opens as a file.
§4 SPECIFICATION
    SYSTEMS; group(text) -> entry (ValueError: not a group); system(entry) -> name; free(entry) -> the cell parameters
    the system leaves free; cell(entry, a, b, c, alpha, beta, gamma) -> crystal.Cell; Atom(symbol, x, y, z, label='',
    occupancy=1.0); crystal(entry, cell, atoms, title) -> crystal.Crystal; multiplicities(crystal) -> {label: n};
    cif(entry, cell, atoms, title) -> text; EXAMPLES {name: (group, cell, atoms)}.
§7 TESTS tests/compass/test_crystal_builder.py — NaCl (8 atoms), diamond (8), rutile (6), quartz (9), CsCl, and their
    CIFs read back by crystal.parse_cif to the same cell.
"""

from dataclasses import dataclass

from azimuth.i18n import tr
from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import space_groups

SYSTEMS = ('triclinic', 'monoclinic', 'orthorhombic', 'tetragonal', 'trigonal', 'hexagonal', 'cubic')
NAMES = {'triclinic': 'триклинная', 'monoclinic': 'моноклинная', 'orthorhombic': 'ромбическая',
         'tetragonal': 'тетрагональная', 'trigonal': 'тригональная', 'hexagonal': 'гексагональная',
         'cubic': 'кубическая', 'rhombohedral': 'тригональная (ромбоэдрические оси)'}


@dataclass(frozen=True)
class Atom:
    symbol: str
    x: float
    y: float
    z: float
    label: str = ''
    occupancy: float = 1.0


def group(text):
    """The setting of a space group from its number or symbol."""
    text = str(text or '').strip()
    if not text:
        raise ValueError(tr('Укажите пространственную группу: номер (1–230) или символ.'))
    number = text.split(':')[0].strip()
    if number.isdigit():
        if not 1 <= int(number) <= 230:
            raise ValueError(tr('Номер пространственной группы — от 1 до 230.'))
        entry = _with_setting(int(number), text.split(':', 1)[1]) if ':' in text else \
            space_groups.find(number=int(number))  # «227:1», «166:R» — the number with a setting
    else:
        entry = space_groups.find(symbol=text) or space_groups.find(hall_symbol=text)
    if entry is None:
        raise ValueError(tr('Не знаю такой пространственной группы: «{}».').format(text))
    return entry


def _with_setting(number, setting):
    """«227:1», «166:R»: the setting of that choice of the group (None when the group has no such choice)."""
    by_number = space_groups._table()[3]
    return space_groups._pick([g for g in by_number.get(number, [])
                               if g['choice'].lower() == setting.strip().lower()], '')


def system(entry):
    n = entry['number']
    if n <= 2:
        return 'triclinic'
    if n <= 15:
        return 'monoclinic'
    if n <= 74:
        return 'orthorhombic'
    if n <= 142:
        return 'tetragonal'
    if n <= 167:
        return 'rhombohedral' if str(entry.get('choice', '')).upper() == 'R' else 'trigonal'
    if n <= 194:
        return 'hexagonal'
    return 'cubic'


def _unique_axis(entry):
    """The unique axis of a monoclinic setting: 'b' (P 1 21/c 1), 'c' (P 1 1 21/b) or 'a' (P 21/b 1 1)."""
    parts = entry['full'].replace('_', '').split()
    if len(parts) == 4:
        rest = parts[1:]
        for axis, part in zip('abc', rest):
            if part != '1':
                return axis
    return 'b'


def free(entry):
    """The cell parameters the crystal system leaves free (in the order a, b, c, alpha, beta, gamma)."""
    s = system(entry)
    if s == 'triclinic':
        return ('a', 'b', 'c', 'alpha', 'beta', 'gamma')
    if s == 'monoclinic':
        return ('a', 'b', 'c', {'a': 'alpha', 'b': 'beta', 'c': 'gamma'}[_unique_axis(entry)])
    if s == 'orthorhombic':
        return ('a', 'b', 'c')
    if s in ('tetragonal', 'trigonal', 'hexagonal'):
        return ('a', 'c')
    if s == 'rhombohedral':
        return ('a', 'alpha')
    return ('a',)


def cell(entry, a, b=None, c=None, alpha=90.0, beta=90.0, gamma=90.0):
    """The cell with the values the system fixes put in (b and c from a, the angles)."""
    s = system(entry)
    b = a if b is None else b
    c = a if c is None else c
    if s == 'monoclinic':
        unique = {'a': 'alpha', 'b': 'beta', 'c': 'gamma'}[_unique_axis(entry)]
        angles = {'alpha': 90.0, 'beta': 90.0, 'gamma': 90.0}
        angles[unique] = {'alpha': alpha, 'beta': beta, 'gamma': gamma}[unique]
        alpha, beta, gamma = angles['alpha'], angles['beta'], angles['gamma']
    elif s == 'orthorhombic':
        alpha = beta = gamma = 90.0
    elif s == 'tetragonal':
        b, alpha, beta, gamma = a, 90.0, 90.0, 90.0
    elif s in ('trigonal', 'hexagonal'):
        b, alpha, beta, gamma = a, 90.0, 90.0, 120.0
    elif s == 'rhombohedral':
        b, c, beta, gamma = a, a, alpha, alpha
    elif s == 'cubic':
        b, c, alpha, beta, gamma = a, a, 90.0, 90.0, 90.0
    return cr.Cell(float(a), float(b), float(c), float(alpha), float(beta), float(gamma)).validate()


def _labels(atoms):
    counts, out = {}, []
    for atom in atoms:
        if atom.label:
            out.append(atom.label)
            continue
        counts[atom.symbol] = counts.get(atom.symbol, 0) + 1
        out.append(f'{atom.symbol}{counts[atom.symbol]}')
    if len(set(out)) != len(out):
        raise ValueError(tr('Метки атомов повторяются: {}.').format(', '.join(sorted({x for x in out if out.count(x) > 1}))))
    return out


def crystal(entry, cell_, atoms, title='Кристалл'):
    from modules.compass.chemistry.structure_tools import AVERAGE

    if not atoms:
        raise ValueError(tr('Добавьте хотя бы один атом асимметричной части.'))
    for atom in atoms:
        if atom.symbol not in AVERAGE:
            raise ValueError(tr('Неизвестный элемент «{}».').format(atom.symbol))
        if not 0.0 < atom.occupancy <= 1.0:
            raise ValueError(tr('Заселённость — от 0 до 1.'))
    labels = _labels(atoms)
    operations = tuple(cr.operation(t) for t in space_groups.operations(entry))
    sites = tuple(cr.Site(label, a.symbol, float(a.x), float(a.y), float(a.z), float(a.occupancy))
                  for label, a in zip(labels, atoms))
    return cr.Crystal(title, cell_, sites, operations, space_group=entry['full'].replace('_', ''),
                      number=entry['number'])


def multiplicities(crystal_):
    """{label: the atoms of the cell it makes} — its Wyckoff multiplicity (two atoms at one point: ValueError)."""
    out = {}
    for symbol, fx, fy, fz, label in cr.unit_cell(crystal_):
        out[label] = out.get(label, 0) + 1
    return out


def _number(v):
    return f'{v:.6f}'.rstrip('0').rstrip('.') if v != int(v) else f'{int(v)}'


def cif(entry, cell_, atoms, title='Кристалл'):
    """The CIF of the crystal (a block data_azimuth): the cell, the group with all its operations, the atoms."""
    made = crystal(entry, cell_, atoms, title)
    multiplicities(made)  # two atoms at one point — said here
    name = ''.join(ch if ch.isalnum() else '_' for ch in title)[:40] or 'crystal'
    lines = [f'data_{name}', f"_chemical_name_common '{title}'",
             f'_cell_length_a {_number(cell_.a)}', f'_cell_length_b {_number(cell_.b)}',
             f'_cell_length_c {_number(cell_.c)}', f'_cell_angle_alpha {_number(cell_.alpha)}',
             f'_cell_angle_beta {_number(cell_.beta)}', f'_cell_angle_gamma {_number(cell_.gamma)}',
             f"_space_group_name_H-M_alt '{entry['full'].replace('_', '')}'",
             f"_space_group_name_Hall '{entry.get('hall_symbol', '')}'", f"_space_group_IT_number {entry['number']}",
             '', 'loop_', '_space_group_symop_operation_xyz']
    lines += [f"'{t}'" for t in space_groups.operations(entry)]
    lines += ['', 'loop_', '_atom_site_label', '_atom_site_type_symbol', '_atom_site_fract_x', '_atom_site_fract_y',
              '_atom_site_fract_z', '_atom_site_occupancy']
    for site in made.sites:
        lines.append(f'{site.label} {site.symbol} {_number(site.x)} {_number(site.y)} {_number(site.z)} '
                     f'{_number(site.occupancy)}')
    return '\n'.join(lines) + '\n'


# examples of the window: (group, (a, b, c, α, β, γ), [(symbol, x, y, z)])
EXAMPLES = {
    'NaCl — каменная соль': ('225', (5.640, 5.640, 5.640, 90, 90, 90), [('Na', 0, 0, 0), ('Cl', 0.5, 0.5, 0.5)]),
    'CsCl': ('221', (4.123, 4.123, 4.123, 90, 90, 90), [('Cs', 0, 0, 0), ('Cl', 0.5, 0.5, 0.5)]),
    'Алмаз': ('227', (3.567, 3.567, 3.567, 90, 90, 90), [('C', 0.125, 0.125, 0.125)]),
    'Рутил TiO₂': ('136', (4.594, 4.594, 2.959, 90, 90, 90), [('Ti', 0, 0, 0), ('O', 0.3049, 0.3049, 0)]),
    'α-Кварц SiO₂': ('154', (4.913, 4.913, 5.405, 90, 90, 120), [('Si', 0.4697, 0, 2 / 3),
                                                                   ('O', 0.4135, 0.2669, 0.7858)]),
    'Перовскит SrTiO₃': ('221', (3.905, 3.905, 3.905, 90, 90, 90), [('Sr', 0, 0, 0), ('Ti', 0.5, 0.5, 0.5),
                                                                     ('O', 0.5, 0.5, 0)]),
}


# -- Wyckoff letters (0.336.0) ---------------------------------------------------------------------------------------

WYCKOFF = __import__('pathlib').Path(__file__).with_name('data') / 'wyckoff.json'
_WYCKOFF = {}


def _positions(number):
    if not _WYCKOFF:
        import json

        _WYCKOFF.update(json.loads(WYCKOFF.read_text(encoding='utf-8'))['groups'])
    return _WYCKOFF.get(str(number), [])


def _affine(text):
    """'-x+1/2, y, 1/4' -> (R 3 × 3, t) of the coordinates of a Wyckoff point in its free parameters x, y, z."""
    import re
    from fractions import Fraction

    import numpy as np

    rows, shifts = [], []
    for part in text.replace(' ', '').split(','):
        row, shift = [0.0, 0.0, 0.0], Fraction(0)
        for sign, term in re.findall(r'([+-]?)([^+-]+)', part):
            s = -1 if sign == '-' else 1
            found = re.fullmatch(r'(\d+(?:/\d+)?)?\*?([xyz])?', term)
            if not found or (found.group(1) is None and found.group(2) is None):
                raise ValueError(text)
            value = Fraction(found.group(1)) if found.group(1) else Fraction(1)
            if found.group(2):
                row['xyz'.index(found.group(2))] += s * float(value)
            else:
                shift += s * value
        rows.append(row)
        shifts.append(float(shift))
    return np.array(rows), np.array(shifts)


def standard(entry):
    """Whether the setting is the standard one of its group (origin choice 2, hexagonal axes, unique axis b, the
    first cell) — that of the table of Wyckoff positions."""
    default = space_groups.find(number=entry['number'])
    return default is not None and default['hall'] == entry['hall']


def wyckoff_of(entry, point, tolerance=2e-3):
    """'4a' — the Wyckoff position of a fractional point (the most special one it lies on), or '' in a setting other
    than the standard one."""
    import itertools

    import numpy as np

    if not standard(entry):
        return ''
    p = np.array(point, dtype=float) % 1.0
    for letter, multiplicity, points in _positions(entry['number']):
        for text in points:
            r, t = _affine(text)
            for n in itertools.product((-1, 0, 1), repeat=3):
                b = p - t - np.array(n)
                v = np.linalg.lstsq(r, b, rcond=None)[0] if r.any() else np.zeros(3)
                if np.abs(r @ v - b).max() < tolerance:
                    return f'{multiplicity}{letter}'
    return ''


def wyckoff(entry, crystal_):
    """{label: '4a'} of the sites of a crystal made here (empty strings in another setting)."""
    return {site.label: wyckoff_of(entry, (site.x, site.y, site.z)) for site in crystal_.sites}
