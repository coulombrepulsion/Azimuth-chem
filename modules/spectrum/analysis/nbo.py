"""Natural bond orbital analysis (NBO) from an output: the natural charges, the natural bond orbitals with their
hybrids and the donor–acceptor interactions of second order E(2).

§1 THEORY
    NBO (Weinhold, Landis, Glendening) turns the density of a calculation into the language of the Lewis structure:
    natural atomic orbitals (NAO) and their populations give the natural charges (natural population analysis, NPA;
    Reed, Weinstock, Weinhold, J. Chem. Phys. 83, 735 (1985)), then one- and two-centre orbitals — cores CR, lone
    pairs LP, bonds BD (three-centre 3C) — with occupancies near 2 make the Lewis structure; the antibonds BD*, the
    empty valence orbitals LV and the Rydberg orbitals RY* are the non-Lewis rest. A bond is two hybrids h_A, h_B:
    BD = c_A h_A + c_B h_B, |c_A|² the polarization towards A (%), a hybrid spⁿ — its share of s and p.
    Delocalization is the flow of density from a filled Lewis orbital i (donor) to an empty non-Lewis one j
    (acceptor); its energy by second-order perturbation theory E(2) = −q_i F(i,j)² / (ε_j − ε_i) (q_i the occupancy
    of the donor, 2 for a closed shell, 1 for one spin): hyperconjugation σ(C–H) → σ*(C–C) of 2–5 kcal/mol,
    conjugation π → π* of 15–30, a lone pair n → π* of an amide of 50 and more (Reed, Curtiss, Weinhold, Chem. Rev. 88,
    899 (1988)). The printed table has only E(2) above a threshold (0.50 kcal/mol by default).
§2 ALGORITHM
    The NBO program (NBO 3.1 of Gaussian, NBO 5–7 linked to ORCA with «! NBO», Gaussian with «Pop=NBO») writes its
    analysis into the output. The last analysis is read (an optimization may print one at the start and one at the
    end): from the last «N A T U R A L   B O N D   O R B I T A L   A N A L Y S I S» on. In it: the natural charges —
    the first «Summary of Natural Population Analysis» (of all the electrons; an open shell prints one for each spin
    after it) and the natural electron configurations; then the part of each spin — the whole analysis for a closed
    shell, the parts after «Alpha spin orbitals» and «Beta  spin orbitals» for an open one: the orbitals with their
    hybrids («(Occupancy) Bond orbital / Coefficients / Hybrids»: the polarization and the hybrid of every centre),
    the table «Second Order Perturbation Theory Analysis of Fock Matrix in NBO Basis» (donor, acceptor, E(2) kcal/mol,
    E(j) − E(i) a.u., F(i,j) a.u.; the lines «within unit 1», «from unit 1 to unit 2» say the molecules), the summary
    «Natural Bond Orbitals (Summary)» (occupancy, energy a.u.). A label of an orbital: «4. BD ( 1) O  1- H  2» of
    NBO 7 or «1. BD (   1) O   1 - H   2» of NBO 3.1 (Gaussian puts «/» between donor and acceptor).
§3 APPLICATIONS
    modules/spectrum/views/nbo_view.NboPanel (the tab «NBO» of Spectrum); the natural charges on the model in Compass
    (readers/orca_properties.read_properties, readers/gaussian.py: charges['npa']).
§4 SPECIFICATION
    Center(atom: int from 0, symbol, share: polarization % | None for one centre, hybrid: str 'sp2.05' | None,
        s, p, d: % of s, p, d); Nbo(number, kind 'BD' | 'BD*' | 'LP' | 'CR' | 'RY*' | 'LV' | '3C' …, index (the
        number in parentheses), atoms (from 0), occupancy, energy (a.u.) | None, centers: tuple of Center);
    Interaction(donor: int, acceptor: int — numbers of Nbo, e2 kcal/mol, gap a.u., fock a.u., units: str);
    Part(spin: '' | 'alpha' | 'beta', orbitals {number: Nbo}, interactions: tuple, the largest E(2) first);
    Analysis(charges: tuple of floats | None, symbols, configurations: tuple of str, parts: tuple of Part, version,
        spins: the natural spin densities of an open shell | None).
    read(text) -> Analysis | None (None: no NBO analysis in the text); label(nbo) -> 'BD(1) O1–H2';
    lewis(kind) -> bool (a Lewis orbital: CR, LP, BD, 3C …; not the starred ones, LV, RY);
    add_charges(text, symbols, charges, spins) — the natural charges into the dicts of the properties ('npa').
§6 NOTES
    The formats are those of real outputs: NBO 7.0.10 with ORCA 5.0 (divinylbenzene closed and open shell, water MP2;
    cclib test data, github.com/cclib/cclib, data/NBO/basicNBO7.0/basicORCA5.0, BSD-3-Clause; in tests/data/nbo) and
    NBO 3.1 of Gaussian 16 (water and its cation; cclib-data, checked here, a short excerpt of the format in the
    tests).
§7 TESTS
    tests/spectrum/test_nbo.py.
"""

from dataclasses import dataclass
import re

NUMBER = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)'
BANNER = re.compile(r'N A T U R A L\s+B O N D\s+O R B I T A L\s+A N A L Y S I S')
SPIN = re.compile(r'\*+\s+(Alpha|Beta)\s+spin orbitals\s+\*+')
ATOM = r'[A-Z][a-z]?\s*\d+'
# «4. BD ( 1) O  1- H  2», «1. BD (   1) O   1 - H   2», «12. 3C ( 1) B  1- H  3- B  2», «7. LP*( 1) B  1»,
# «57. 3Cn( 1)C1-C12-C16» (a three-centre orbital in the table of E(2): no spaces)
ITEM = rf'(\d+)\.\s*([A-Z0-9]{{2}}[*n]?)\s*\(\s*(\d+)\)\s*((?:{ATOM})(?:\s*-\s*{ATOM})*)'
INTERACTION = re.compile(rf'^\s*{ITEM}\s*/?\s*{ITEM}\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$')
SUMMARY = re.compile(rf'^\s*{ITEM}\s+({NUMBER})\s+({NUMBER})\b')
HEADER = re.compile(rf'^\s*(\d+)\.\s*\(\s*({NUMBER})\)\s*([A-Z0-9]{{2}}[*n]?)\s*\(\s*(\d+)\)\s*((?:{ATOM})(?:\s*-\s*{ATOM})*)'
                    r'\s*(.*)$')
CENTER = re.compile(rf'^\s*\(\s*({NUMBER})%\)\s+-?{NUMBER}\*\s*([A-Z][a-z]?)\s*(\d+)\s+(s\(.*)$')
# the charge, core, valence, Rydberg, total and, for an open shell, the natural spin density
CHARGE = re.compile(rf'^\s*([A-Z][a-z]?)\s+(\d+)\s+({NUMBER})\s+{NUMBER}\s+{NUMBER}\s+{NUMBER}\s+{NUMBER}'
                    rf'(?:\s+({NUMBER}))?\s*$')
CONFIGURATION = re.compile(r'^\s*([A-Z][a-z]?)\s+(\d+)\s+(\S.*\(.*)$')
UNIT = re.compile(r'^\s*(within unit\s+\d+|from unit\s+\d+\s+to unit\s+\d+)\s*$', re.I)


PURE = 0.5  # % of s below which a hybrid is named «p» or «d», not «sp200» and more


@dataclass(frozen=True)
class Center:
    atom: int
    symbol: str
    share: float | None
    hybrid: str | None
    s: float
    p: float
    d: float


@dataclass(frozen=True)
class Nbo:
    number: int
    kind: str
    index: int
    atoms: tuple
    occupancy: float
    energy: float | None
    centers: tuple = ()


@dataclass(frozen=True)
class Interaction:
    donor: int
    acceptor: int
    e2: float
    gap: float
    fock: float
    units: str


@dataclass(frozen=True)
class Part:
    spin: str
    orbitals: dict
    interactions: tuple
    vectors: object = None  # NBO computed here (natural_bonds.py): the orbitals in the basis of the file, a column each
    # computed here too: the NBOs in the NAO basis, the density there, the NAOs in the basis of the file, the atom of
    # each NAO — what the NLMOs are made from (natural_nlmo.py)
    nao: object = None
    density: object = None
    basis: object = None
    owners: object = None
    core_columns: object = None  # {atom: [NAO columns of its core]}, {atom: [the others]} — natural_resonance.py
    valence_columns: object = None


@dataclass(frozen=True)
class Analysis:
    charges: tuple | None
    symbols: tuple
    configurations: tuple
    parts: tuple
    version: str
    spins: tuple | None = None  # the natural spin density of an open shell
    wiberg: object = None  # computed here (0.374.0): the Wiberg indices in the NAO basis, natoms × natoms (natural.wiberg)


def lewis(kind):
    """A Lewis orbital: CR, LP, BD, 3C — not the antibonds (BD*, 3C*), the non-bonding 3Cn, LV, RY*."""
    return not kind.endswith('*') and kind not in ('LV', 'RY', '3Cn')


def _atoms(text):
    return tuple(int(n) - 1 for _, n in re.findall(r'([A-Z][a-z]?)\s*(\d+)', text))


def _symbols(text):
    return [s for s, _ in re.findall(r'([A-Z][a-z]?)\s*(\d+)', text)]


def label(nbo, symbols=None):
    """'BD(1) O1–H2' — the atoms from 1 as the NBO program numbers them."""
    names = symbols or ()
    atoms = '–'.join(f'{names[a] if a < len(names) else ""}{a + 1}' for a in nbo.atoms)
    return f'{nbo.kind}({nbo.index}) {atoms}'


def hybrid(text):
    """'s( 16.64%)p 5.01( 83.36%)d 0.01(  0.01%)' -> ('sp5.01', s, p, d %)."""
    shares = {kind: float(value) for kind, value in re.findall(rf'([spdf])\s*(?:{NUMBER})?\(\s*({NUMBER})%\)', text)}
    s, p, d = shares.get('s', 0.0), shares.get('p', 0.0), shares.get('d', 0.0)
    if s < PURE:
        name = 'p' if p >= d else 'd'
    else:
        name = 's' if p < 0.5 and d < 0.5 else f'sp{p / s:.2f}'
        if d >= 0.5:
            name += f'd{d / s:.2f}'
    return name, s, p, d


def _charges(lines):
    head = next((k for k, line in enumerate(lines) if 'Summary of Natural Population Analysis' in line), None)
    if head is None:
        return None, (), None
    rows, symbols, spins = [], [], []
    for line in lines[head + 1:head + 400]:
        m = CHARGE.match(line)
        if m:
            if int(m[2]) != len(rows) + 1:
                break
            rows.append(float(m[3]))
            symbols.append(m[1])
            spins.append(float(m[4]) if m[4] else None)
        elif rows and ('====' in line or 'Total' in line):
            break
    if not rows:
        return None, (), None
    return tuple(rows), tuple(symbols), tuple(spins) if all(v is not None for v in spins) else None


def _configurations(lines, count):
    head = next((k for k, line in enumerate(lines) if 'Natural Electron Configuration' in line), None)
    if head is None:
        return ()
    out = []
    for line in lines[head + 2:head + 2 + count]:
        m = CONFIGURATION.match(line)
        if not m:
            break
        out.append(m[3].strip())
    return tuple(out)


def _part(lines, spin):
    orbitals, centers, interactions = {}, {}, []
    k = 0
    while k < len(lines):  # the orbitals with their hybrids
        m = HEADER.match(lines[k])
        if m:
            number, kind = int(m[1]), m[3]
            found = []
            rest = m[6]
            if rest.startswith('s('):  # one centre: the hybrid on the line of the label
                atom = _atoms(m[5])[0]
                name, s, p, d = hybrid(rest)
                found.append(Center(atom, _symbols(m[5])[0], None, name, s, p, d))
            j = k + 1
            # its lines go on to the next label, a rule or an empty line (the next section)
            while j < len(lines) and lines[j].strip() and not HEADER.match(lines[j]) \
                    and lines[j].strip()[:4] not in ('----', '===='):
                c = CENTER.match(lines[j])
                if c:
                    name, s, p, d = hybrid(c[4])
                    found.append(Center(int(c[3]) - 1, c[2], float(c[1]), name, s, p, d))
                j += 1
            centers[number] = (tuple(found), float(m[2]), kind, int(m[4]), _atoms(m[5]))
            k = j
            continue
        if 'Second Order Perturbation Theory Analysis' in lines[k] or 'SECOND ORDER PERTURBATION' in lines[k]:
            break
        k += 1
    units = ''
    for j in range(k, len(lines)):
        line = lines[j]
        if 'Natural Bond Orbitals (Summary)' in line or 'NATURAL BOND ORBITALS (Summary)' in line:
            k = j
            break
        u = UNIT.match(line)
        if u:
            units = ' '.join(u[1].split())
            continue
        m = INTERACTION.match(line)
        if m:
            interactions.append(Interaction(int(m[1]), int(m[5]), float(m[9]), float(m[10]), float(m[11]), units))
    else:
        k = len(lines)
    for line in lines[k:]:  # the summary: the energies (and the orbitals without a printed hybrid)
        m = SUMMARY.match(line)
        if m:
            number = int(m[1])
            kept = centers.get(number, ((),))
            orbitals[number] = Nbo(number, m[2], int(m[3]), _atoms(m[4]), float(m[5]), float(m[6]), kept[0])
        elif '$CHOOSE' in line or 'NBO analysis completed' in line:
            break
    for number, (found, occupancy, kind, index, atoms) in centers.items():
        orbitals.setdefault(number, Nbo(number, kind, index, atoms, occupancy, None, found))
    interactions.sort(key=lambda x: -x.e2)
    return Part(spin, dict(sorted(orbitals.items())), tuple(interactions))


def read(text):
    starts = [m.start() for m in BANNER.finditer(text)]
    if not starts:
        return None
    block = text[starts[-1]:]
    version = re.search(r'NBO\s+(?:Version\s+)?(\d+\.\d+(?:\.\d+)?)', text[max(0, starts[-1] - 400):starts[-1] + 2000])
    lines = block.splitlines()
    marks = [(k, m[1].lower()) for k, line in enumerate(lines) if (m := SPIN.search(line))]
    charges, symbols, spins = _charges(lines[:marks[0][0]] if marks else lines)
    configurations = _configurations(lines[:marks[0][0]] if marks else lines, len(symbols))
    if marks:  # an open shell: the parts of the two spins (one pair — the last one, as the analysis)
        ends = [k for k, _ in marks[1:]] + [len(lines)]
        parts = tuple(_part(lines[k:end], spin) for (k, spin), end in zip(marks, ends))
    else:
        parts = (_part(lines, ''),)
    parts = tuple(p for p in parts if p.orbitals or p.interactions)
    if not parts and charges is None:
        return None
    return Analysis(charges, symbols, configurations, parts, version[1] if version else '', spins)


def add_charges(text, symbols, charges, spins):
    """The natural charges (and spin densities) of the last NBO analysis of text into the dicts of
    orca_properties.Properties as 'npa', when its atoms are those of the geometry (symbols)."""
    if 'N A T U R A L' not in text:
        return
    analysis = read(text)
    if analysis is None or analysis.charges is None or list(analysis.symbols) != list(symbols):
        return
    charges['npa'] = analysis.charges
    if analysis.spins is not None and any(abs(v) > 0 for v in analysis.spins):
        spins['npa'] = analysis.spins
