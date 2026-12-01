"""Character tables of the point groups with real characters, the coordinates x, y, z and the rotations Rx, Ry, Rz
of their irreducible representations, and the reduction of a representation — «Справочник → Таблицы характеров».

§1 THEORY
    The irreducible representations of a point group of order h: their characters on the classes (g_c operations each)
    obey the orthogonality Σ_c g_c χ_i(c) χ_j(c) = h δ_ij, their number is that of the classes and Σ dim² = h. A
    representation Γ of characters χ(c) holds the irreducible i n_i = (1/h) Σ_c g_c χ(c) χ_i(c) times. A proper
    rotation by θ has the character 1 + 2 cos θ on the coordinates x, y, z and on the rotations; an improper one (Sₙ by
    θ: σ — θ = 0, i — θ = 180°) has −1 + 2 cos θ on x, y, z and 1 − 2 cos θ on the rotations (an axial vector) — that
    fixes which irreducible representations carry x, y, z and Rx, Ry, Rz. Cotton, «Chemical Applications of Group
    Theory» (3rd ed., 1990), appendix IIA, pp. 426–434; the axes, the classes, their order and labels as there
    (C₂v: σv(xz), B1 — x), every table of GROUPS compared with it line by line.
§2 ALGORITHM
    GROUPS {name: Group(classes ((count, label, kind 'E' | 'C' | 'S', θ°), …), irreps ((name, characters, functions),
    …))} — written out by hand from the tables, checked by the tests by the relations of §1. reduce(group, chi) — the
    formula of §1, rounded when within 0.01 of a whole number, ValueError otherwise (not a representation).
§4 SPECIFICATION
    GROUPS; ORDER — the names in the order of the menu; order(group) -> h; vector(group) -> χ of x, y, z;
    axial(group) -> χ of Rx, Ry, Rz; reduce(group, chi) -> {irrep: n}; text(counts) -> 'A1 + 2B2'.
§6 NOTES
    The groups with complex characters (C₃, C₄, C₃h, S₄, C₆, T, Th …) and the linear C∞v, D∞h are not given: their
    tables need ε = e^(2πi/n) or are infinite.
§7 TESTS tests/core/test_character_tables.py.
"""

from dataclasses import dataclass
from math import cos, radians

from azimuth.i18n import tr


@dataclass(frozen=True)
class Group:
    classes: tuple
    irreps: tuple


def _g(classes, rows):
    return Group(tuple(classes), tuple(rows))


GROUPS = {
    'C1': _g([(1, 'E', 'E', 0)], [('A', (1,), 'x, y, z, Rx, Ry, Rz')]),
    'Cs': _g([(1, 'E', 'E', 0), (1, 'σh', 'S', 0)],
             [("A'", (1, 1), 'x, y, Rz'), ("A''", (1, -1), 'z, Rx, Ry')]),
    'Ci': _g([(1, 'E', 'E', 0), (1, 'i', 'S', 180)],
             [('Ag', (1, 1), 'Rx, Ry, Rz'), ('Au', (1, -1), 'x, y, z')]),
    'C2': _g([(1, 'E', 'E', 0), (1, 'C₂', 'C', 180)],
             [('A', (1, 1), 'z, Rz'), ('B', (1, -1), 'x, y, Rx, Ry')]),
    'C2v': _g([(1, 'E', 'E', 0), (1, 'C₂', 'C', 180), (1, 'σv(xz)', 'S', 0), (1, "σv'(yz)", 'S', 0)],
              [('A1', (1, 1, 1, 1), 'z'), ('A2', (1, 1, -1, -1), 'Rz'), ('B1', (1, -1, 1, -1), 'x, Ry'),
               ('B2', (1, -1, -1, 1), 'y, Rx')]),
    'C3v': _g([(1, 'E', 'E', 0), (2, 'C₃', 'C', 120), (3, 'σv', 'S', 0)],
              [('A1', (1, 1, 1), 'z'), ('A2', (1, 1, -1), 'Rz'), ('E', (2, -1, 0), '(x, y), (Rx, Ry)')]),
    'C4v': _g([(1, 'E', 'E', 0), (2, 'C₄', 'C', 90), (1, 'C₂', 'C', 180), (2, 'σv', 'S', 0), (2, 'σd', 'S', 0)],
              [('A1', (1, 1, 1, 1, 1), 'z'), ('A2', (1, 1, 1, -1, -1), 'Rz'), ('B1', (1, -1, 1, 1, -1), ''),
               ('B2', (1, -1, 1, -1, 1), ''), ('E', (2, 0, -2, 0, 0), '(x, y), (Rx, Ry)')]),
    'C2h': _g([(1, 'E', 'E', 0), (1, 'C₂', 'C', 180), (1, 'i', 'S', 180), (1, 'σh', 'S', 0)],
              [('Ag', (1, 1, 1, 1), 'Rz'), ('Bg', (1, -1, 1, -1), 'Rx, Ry'), ('Au', (1, 1, -1, -1), 'z'),
               ('Bu', (1, -1, -1, 1), 'x, y')]),
    'D2': _g([(1, 'E', 'E', 0), (1, 'C₂(z)', 'C', 180), (1, 'C₂(y)', 'C', 180), (1, 'C₂(x)', 'C', 180)],
             [('A', (1, 1, 1, 1), ''), ('B1', (1, 1, -1, -1), 'z, Rz'), ('B2', (1, -1, 1, -1), 'y, Ry'),
              ('B3', (1, -1, -1, 1), 'x, Rx')]),
    'D3': _g([(1, 'E', 'E', 0), (2, 'C₃', 'C', 120), (3, 'C₂', 'C', 180)],
             [('A1', (1, 1, 1), ''), ('A2', (1, 1, -1), 'z, Rz'), ('E', (2, -1, 0), '(x, y), (Rx, Ry)')]),
    'D2h': _g([(1, 'E', 'E', 0), (1, 'C₂(z)', 'C', 180), (1, 'C₂(y)', 'C', 180), (1, 'C₂(x)', 'C', 180),
               (1, 'i', 'S', 180), (1, 'σ(xy)', 'S', 0), (1, 'σ(xz)', 'S', 0), (1, 'σ(yz)', 'S', 0)],
              [('Ag', (1, 1, 1, 1, 1, 1, 1, 1), ''), ('B1g', (1, 1, -1, -1, 1, 1, -1, -1), 'Rz'),
               ('B2g', (1, -1, 1, -1, 1, -1, 1, -1), 'Ry'), ('B3g', (1, -1, -1, 1, 1, -1, -1, 1), 'Rx'),
               ('Au', (1, 1, 1, 1, -1, -1, -1, -1), ''), ('B1u', (1, 1, -1, -1, -1, -1, 1, 1), 'z'),
               ('B2u', (1, -1, 1, -1, -1, 1, -1, 1), 'y'), ('B3u', (1, -1, -1, 1, -1, 1, 1, -1), 'x')]),
    'D3h': _g([(1, 'E', 'E', 0), (2, 'C₃', 'C', 120), (3, 'C₂', 'C', 180), (1, 'σh', 'S', 0), (2, 'S₃', 'S', 120),
               (3, 'σv', 'S', 0)],
              [("A1'", (1, 1, 1, 1, 1, 1), ''), ("A2'", (1, 1, -1, 1, 1, -1), 'Rz'),
               ("E'", (2, -1, 0, 2, -1, 0), '(x, y)'), ("A1''", (1, 1, 1, -1, -1, -1), ''),
               ("A2''", (1, 1, -1, -1, -1, 1), 'z'), ("E''", (2, -1, 0, -2, 1, 0), '(Rx, Ry)')]),
    'D2d': _g([(1, 'E', 'E', 0), (2, 'S₄', 'S', 90), (1, 'C₂', 'C', 180), (2, "C₂'", 'C', 180), (2, 'σd', 'S', 0)],
              [('A1', (1, 1, 1, 1, 1), ''), ('A2', (1, 1, 1, -1, -1), 'Rz'), ('B1', (1, -1, 1, 1, -1), ''),
               ('B2', (1, -1, 1, -1, 1), 'z'), ('E', (2, 0, -2, 0, 0), '(x, y), (Rx, Ry)')]),
    'D3d': _g([(1, 'E', 'E', 0), (2, 'C₃', 'C', 120), (3, 'C₂', 'C', 180), (1, 'i', 'S', 180), (2, 'S₆', 'S', 60),
               (3, 'σd', 'S', 0)],
              [('A1g', (1, 1, 1, 1, 1, 1), ''), ('A2g', (1, 1, -1, 1, 1, -1), 'Rz'),
               ('Eg', (2, -1, 0, 2, -1, 0), '(Rx, Ry)'), ('A1u', (1, 1, 1, -1, -1, -1), ''),
               ('A2u', (1, 1, -1, -1, -1, 1), 'z'), ('Eu', (2, -1, 0, -2, 1, 0), '(x, y)')]),
    'D4h': _g([(1, 'E', 'E', 0), (2, 'C₄', 'C', 90), (1, 'C₂', 'C', 180), (2, "C₂'", 'C', 180), (2, "C₂''", 'C', 180),
               (1, 'i', 'S', 180), (2, 'S₄', 'S', 90), (1, 'σh', 'S', 0), (2, 'σv', 'S', 0), (2, 'σd', 'S', 0)],
              [('A1g', (1, 1, 1, 1, 1, 1, 1, 1, 1, 1), ''), ('A2g', (1, 1, 1, -1, -1, 1, 1, 1, -1, -1), 'Rz'),
               ('B1g', (1, -1, 1, 1, -1, 1, -1, 1, 1, -1), ''), ('B2g', (1, -1, 1, -1, 1, 1, -1, 1, -1, 1), ''),
               ('Eg', (2, 0, -2, 0, 0, 2, 0, -2, 0, 0), '(Rx, Ry)'),
               ('A1u', (1, 1, 1, 1, 1, -1, -1, -1, -1, -1), ''), ('A2u', (1, 1, 1, -1, -1, -1, -1, -1, 1, 1), 'z'),
               ('B1u', (1, -1, 1, 1, -1, -1, 1, -1, -1, 1), ''), ('B2u', (1, -1, 1, -1, 1, -1, 1, -1, 1, -1), ''),
               ('Eu', (2, 0, -2, 0, 0, -2, 0, 2, 0, 0), '(x, y)')]),
    'D6h': _g([(1, 'E', 'E', 0), (2, 'C₆', 'C', 60), (2, 'C₃', 'C', 120), (1, 'C₂', 'C', 180), (3, "C₂'", 'C', 180),
               (3, "C₂''", 'C', 180), (1, 'i', 'S', 180), (2, 'S₃', 'S', 120), (2, 'S₆', 'S', 60), (1, 'σh', 'S', 0),
               (3, 'σd', 'S', 0), (3, 'σv', 'S', 0)],
              [('A1g', (1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1), ''),
               ('A2g', (1, 1, 1, 1, -1, -1, 1, 1, 1, 1, -1, -1), 'Rz'),
               ('B1g', (1, -1, 1, -1, 1, -1, 1, -1, 1, -1, 1, -1), ''),
               ('B2g', (1, -1, 1, -1, -1, 1, 1, -1, 1, -1, -1, 1), ''),
               ('E1g', (2, 1, -1, -2, 0, 0, 2, 1, -1, -2, 0, 0), '(Rx, Ry)'),
               ('E2g', (2, -1, -1, 2, 0, 0, 2, -1, -1, 2, 0, 0), ''),
               ('A1u', (1, 1, 1, 1, 1, 1, -1, -1, -1, -1, -1, -1), ''),
               ('A2u', (1, 1, 1, 1, -1, -1, -1, -1, -1, -1, 1, 1), 'z'),
               ('B1u', (1, -1, 1, -1, 1, -1, -1, 1, -1, 1, -1, 1), ''),
               ('B2u', (1, -1, 1, -1, -1, 1, -1, 1, -1, 1, 1, -1), ''),
               ('E1u', (2, 1, -1, -2, 0, 0, -2, -1, 1, 2, 0, 0), '(x, y)'),
               ('E2u', (2, -1, -1, 2, 0, 0, -2, 1, 1, -2, 0, 0), '')]),
    'Td': _g([(1, 'E', 'E', 0), (8, 'C₃', 'C', 120), (3, 'C₂', 'C', 180), (6, 'S₄', 'S', 90), (6, 'σd', 'S', 0)],
             [('A1', (1, 1, 1, 1, 1), ''), ('A2', (1, 1, 1, -1, -1), ''), ('E', (2, -1, 2, 0, 0), ''),
              ('T1', (3, 0, -1, 1, -1), '(Rx, Ry, Rz)'), ('T2', (3, 0, -1, -1, 1), '(x, y, z)')]),
    'Oh': _g([(1, 'E', 'E', 0), (8, 'C₃', 'C', 120), (6, 'C₂', 'C', 180), (6, 'C₄', 'C', 90), (3, 'C₂ = C₄²', 'C', 180),
              (1, 'i', 'S', 180), (6, 'S₄', 'S', 90), (8, 'S₆', 'S', 60), (3, 'σh', 'S', 0), (6, 'σd', 'S', 0)],
             [('A1g', (1, 1, 1, 1, 1, 1, 1, 1, 1, 1), ''), ('A2g', (1, 1, -1, -1, 1, 1, -1, 1, 1, -1), ''),
              ('Eg', (2, -1, 0, 0, 2, 2, 0, -1, 2, 0), ''),
              ('T1g', (3, 0, -1, 1, -1, 3, 1, 0, -1, -1), '(Rx, Ry, Rz)'),
              ('T2g', (3, 0, 1, -1, -1, 3, -1, 0, -1, 1), ''),
              ('A1u', (1, 1, 1, 1, 1, -1, -1, -1, -1, -1), ''), ('A2u', (1, 1, -1, -1, 1, -1, 1, -1, -1, 1), ''),
              ('Eu', (2, -1, 0, 0, 2, -2, 0, 1, -2, 0), ''),
              ('T1u', (3, 0, -1, 1, -1, -3, -1, 0, 1, 1), '(x, y, z)'),
              ('T2u', (3, 0, 1, -1, -1, -3, 1, 0, 1, -1), '')]),
}
ORDER = ('C1', 'Cs', 'Ci', 'C2', 'C2v', 'C3v', 'C4v', 'C2h', 'D2', 'D3', 'D2h', 'D3h', 'D2d', 'D3d', 'D4h', 'D6h',
         'Td', 'Oh')


def order(group):
    return sum(count for count, *_ in group.classes)


def vector(group):
    return tuple(round((-1 if kind == 'S' else 1) + 2 * cos(radians(angle)), 9) for _, _, kind, angle in group.classes)


def axial(group):
    return tuple(round(1 + (-2 if kind == 'S' else 2) * cos(radians(angle)), 9) for _, _, kind, angle in group.classes)


def reduce(group, chi):
    chi = [float(x) for x in chi]
    if len(chi) != len(group.classes):
        raise ValueError(tr('Нужно {} характеров — по одному на класс.').format(len(group.classes)))
    h = order(group)
    counts = {}
    for name, characters, _ in group.irreps:
        n = sum(g * x * y for (g, *_), x, y in zip(group.classes, chi, characters)) / h
        if abs(n - round(n)) > 0.01 or round(n) < 0:
            raise ValueError(tr('Это не представление группы: для {} выходит n = {}.').format(name, f'{n:.3f}'))
        if round(n):
            counts[name] = int(round(n))
    return counts


def text(counts):
    return ' + '.join(f'{n if n > 1 else ""}{name}' for name, n in counts.items()) or '0'
