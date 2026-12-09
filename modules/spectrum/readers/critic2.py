"""critic2 (0.373.0): the topology of the density of a crystal from the cubes of «Заряды Бейдера» of Quantum ESPRESSO.

§1 THEORY
    QTAIM (Bader, 1990): the critical points of ρ — maxima at the nuclei (3,−3), bond (3,−1), ring (3,+1) and cage
    (3,+3) points; in a crystal n − b + r − c = 0 (Morse). The cube of pp.x (plot_num 0) holds the valence density of
    the pseudopotentials: critic2 adds the cores of the free atoms (LOAD … ZPSP, the valence of each element from the
    table «atomic species valence» of pw.out) — the nuclei become the maxima, as in an all-electron density. (The cube
    of plot_num 21 — PAW with the valence reconstructed, no cores — oscillates by the nuclei on the grid: spurious
    attractors; it is not used.) AUTO finds the points; YT divides the cell into basins: the charge q = Z_val − N.
    At a bond point the kinetic energy density G of Abramov (1997), G = 3/10 (3π²)^(2/3) ρ^(5/3) + ∇²ρ/6, V = ∇²ρ/4 − 2G
    (the local virial), H = G + V: the nature of the bond as by Multiwfn (crystal_aim.nature).
§2 ALGORITHM input_text(cube, valence) — the input; valences(pw.out) — {element: Z_val}; read(.cro) — Critic2Result:
    the non-equivalent points («Critical point list, final report»), the ends of the bonds («Analysis of system bonds»:
    ncp, End-1, End-2, r1, r2 in bohr), the atoms of the cell, the populations of the basins; bond_kinds(result) —
    crystal_aim.BondKind per kind of bond (its length r1 + r2, the bonds per atom = multiplicity / atoms of the element,
    twice for two atoms of one element); census(result) — n, b, r, c by multiplicity and their Morse sum; charges(result,
    valence) — [(element, q)] per non-equivalent atom.
§4 SPECIFICATION INPUT, OUTPUT; input_text, valences, read, bond_kinds, census, charges, is_critic2.
§7 TESTS tests/spectrum/test_critic2.py (tests/data/critic2: Si and NaCl of Quantum ESPRESSO 7.6, PBE, critic2 1.7).
"""

import re
from dataclasses import dataclass, field

INPUT, OUTPUT = 'critic2.cri', 'critic2.cro'
BOHR = 0.529177210903  # Å
KINDS = {'(3,-3)': 'nucleus', '(3,-1)': 'bond', '(3,1)': 'ring', '(3,3)': 'cage'}
_POINT = re.compile(r'^\s*(\d+)\s+(\S+)\s+\((3,\s*[-+]?\d)\s*\)\s+(\S+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+(\d+)\s+(\S+)'
                    r'\s+([-+\dEe.]+)\s+([-+\dEe.]+)\s+([-+\dEe.]+)\s*$')
_BOND = re.compile(r'^\s*(\d+)\s+([A-Za-z]{1,3})\s*\(\s*(\d+)\)\s+([A-Za-z]{1,3})\s*\(\s*(\d+)\)\s+([-\d.]+)\s+([-\d.]+)')


@dataclass
class Point:
    ncp: int
    symmetry: str
    kind: str  # nucleus, nnattr (a maximum off the nuclei), bond, ring, cage
    fractions: tuple
    multiplicity: int
    name: str
    rho: float
    laplacian: float


@dataclass
class Critic2Result:
    version: str = ''
    points: list = field(default_factory=list)
    bonds: dict = field(default_factory=dict)  # ncp → (element 1, element 2, r1 bohr, r2 bohr)
    atoms: dict = field(default_factory=dict)  # element → atoms in the cell
    populations: list = field(default_factory=list)  # [(element, N of its basin)] per non-equivalent atom
    done: bool = False


def is_critic2(text):
    return 'CRITIC2: analysis of real-space scalar fields' in text[:5000]


def input_text(cube, valence):
    """The input of critic2: the valence density of the cube with the cores of the free atoms, its points, its basins."""
    zpsp = ' '.join(f'{symbol} {value:g}' for symbol, value in sorted(valence.items()))
    return (f'crystal {cube}\nload {cube} id rho zpsp {zpsp}\nreference rho\nauto\ncpreport long\n'
            'integrable rho\nyt\nend\n')


def valences(text):
    """{element: the valence of its pseudopotential} of the table «atomic species valence mass pseudopotential»."""
    head = text.find('atomic species   valence')
    if head < 0:
        return {}
    found = {}
    for line in text[head:].splitlines()[1:]:
        cells = line.split()
        if len(cells) < 3:
            break
        try:
            found[re.sub(r'\d+$', '', cells[0])] = float(cells[1])
        except ValueError:
            break
    return found


def _section(text, title):
    start = text.find(title)
    if start < 0:
        return []
    lines = text[start:].splitlines()[1:]
    out = []
    for line in lines:
        if line.startswith('* ') or line.startswith('%%'):
            break
        out.append(line)
    return out


def read(text):
    r = Critic2Result()
    version = re.search(r'^\+ critic2 .*version\s+(\S+)', text, re.M)
    r.version = version.group(1) if version else ''
    r.done = 'CRITIC2 ended successfully' in text
    for line in _section(text, '* Critical point list, final report'):
        m = _POINT.match(line)
        if m:
            signature = '(3,' + str(int(m.group(3).split(',')[1])) + ')'
            kind = m.group(4) if m.group(4) == 'nnattr' else KINDS.get(signature, m.group(4))
            r.points.append(Point(int(m.group(1)), m.group(2), kind, tuple(float(m.group(k)) for k in (5, 6, 7)),
                                  int(m.group(8)), m.group(9), float(m.group(10)), float(m.group(12))))
    for line in _section(text, '* Analysis of system bonds'):
        m = _BOND.match(line)
        if m:
            r.bonds[int(m.group(1))] = (m.group(2), m.group(4), float(m.group(6)), float(m.group(7)))
    for line in _section(text, '+ List of atoms in the unit cell (cryst. coords.)')[1:]:
        cells = line.split()
        if len(cells) < 5 or not cells[0].isdigit():
            if r.atoms:
                break
            continue
        symbol = next((c for c in cells[4:] if re.fullmatch(r'[A-Z][a-z]?', c)), None)
        if symbol:
            r.atoms[symbol] = r.atoms.get(symbol, 0) + 1
    block = text[text.rfind('* Integrated atomic properties'):] if '* Integrated atomic properties' in text else ''
    for line in block.splitlines():
        cells = line.split()
        if len(cells) >= 8 and cells[0].isdigit() and cells[5] == '--':
            r.populations.append((cells[3], float(cells[7])))
    return r


def abramov(rho, laplacian):
    """(G, V, H) at a point — Abramov's G, the local virial V = ∇²ρ/4 − 2G, H = G + V (a.u.)."""
    import math

    g = 0.3 * (3 * math.pi ** 2) ** (2 / 3) * rho ** (5 / 3) + laplacian / 6
    v = laplacian / 4 - 2 * g
    return g, v, g + v


def bond_kinds(result):
    """crystal_aim.BondKind of each bond point (its ends of «Analysis of system bonds»), strongest first."""
    from modules.spectrum.wavefunction.crystal_aim import BondKind, nature

    kinds = []
    for p in result.points:
        if p.kind != 'bond' or p.ncp not in result.bonds:
            continue
        a, b, r1, r2 = result.bonds[p.ncp]
        pair = tuple(sorted((a, b)))
        if pair[0] == pair[1]:
            per_atom = {pair[0]: 2 * p.multiplicity / max(1, result.atoms.get(pair[0], 1))}
        else:
            per_atom = {s: p.multiplicity / max(1, result.atoms.get(s, 1)) for s in pair}
        g, v, h = abramov(p.rho, p.laplacian)
        kinds.append(BondKind(pair, (r1 + r2) * BOHR, p.multiplicity, per_atom, p.rho, p.laplacian, g, v, h,
                              abs(v) / g if g else float('nan'), nature(p.laplacian, h)))
    return sorted(kinds, key=lambda k: -k.rho)


def census(result):
    numbers = {kind: sum(p.multiplicity for p in result.points if p.kind == kind)
               for kind in ('nucleus', 'nnattr', 'bond', 'ring', 'cage')}
    numbers['poincare_hopf'] = (numbers['nucleus'] + numbers['nnattr'] - numbers['bond'] + numbers['ring']
                                - numbers['cage'])
    return numbers


def charges(result, valence):
    """[(element, q = Z_val − N)] of the non-equivalent atoms."""
    return [(symbol, valence[symbol] - n) for symbol, n in result.populations if symbol in valence]
