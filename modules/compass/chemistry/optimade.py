"""Calculated crystal structures from Materials Project and OQMD — the search through OPTIMADE and the CIF of an entry.

§1 THEORY
    Materials Project (Jain et al., APL Mater. 1, 011002, 2013) and the Open Quantum Materials Database (Saal et al.,
    JOM 65, 1501, 2013; Kirklin et al., npj Comput. Mater. 1, 15010, 2015) hold structures relaxed by DFT (PBE, PBE+U)
    with their energies: the formation energy per atom ΔHf and the distance to the convex hull of the phases of the
    same elements (0 — stable, a few hundredths of eV/atom — metastable, more — unlikely to be made). Both speak
    OPTIMADE (Andersen et al., Sci. Data 8, 217, 2021; Evans et al., Digital Discovery 3, 1509, 2024): the same
    filter language and the same fields at <base>/structures, without a key:
        chemical_formula_reduced — the elements in alphabetical order, the counts divided by their common divisor, 1
            not written («O2Ti», «ClNa»); elements, nelements; nsites; lattice_vectors (Å, rows a, b, c);
            cartesian_site_positions (Å); species_at_sites; space_group_symbol_hermann_mauguin; meta.data_returned —
            the number found.
        Materials Project (optimade.materialsproject.org/v1, read 2026-12-04): _mp_stability = {'gga_gga+u': {
            'formation_energy_per_atom', 'energy_above_hull'}, 'gga_gga+u_r2scan': {…}} (eV/atom); ids «mp-…». Its
            server (Cloudflare) refuses the default signature of Python (403, error code 1010): a User-Agent of the
            program is sent.
        OQMD (oqmd.org/optimade/v1, info/structures read 2026-12-04, qmpy 1.6.0, OPTIMADE 1.2.0): _oqmd_delta_e
            (ΔHf, eV/atom), _oqmd_stability (to the hull, eV/atom), _oqmd_band_gap (eV), _oqmd_spacegroup,
            _oqmd_prototype, _oqmd_entry_id (the page oqmd.org/materials/entry/<it>).
§2 ALGORITHM
    reduced(text) turns «TiO2», «Ti O2», «Ti2O4» into «O2Ti». query(formula, elements, exact) joins the filter:
    chemical_formula_reduced="…"; elements HAS ALL "A","B"; with exact AND nelements=N. search() asks one page
    (page_limit = limit) with the fields of the table, reads the entries and sorts them by the distance to the hull
    (the stable first; unknown last). fetch() asks /structures/<id> and writes a CIF of space group P 1: the cell
    from the lengths and angles of lattice_vectors, each site in fractional coordinates (the inverse of the lattice
    matrix) — opened as any CIF; Compass finds the symmetry itself.
§3 APPLICATIONS
    modules/compass/actions/optimade_window.py: «Файл → Найти кристалл в Materials Project или OQMD…».
§4 SPECIFICATION
    PROVIDERS {'mp', 'oqmd'} -> Provider(key, name, base, page); reduced(text) -> str (ValueError);
    query(formula='', elements=(), exact=False) -> str (ValueError without a criterion);
    url(provider, formula='', elements=(), exact=False, limit=LIMIT) -> str; entry_url(provider, id) -> str;
    Entry(provider, id, formula, group, sites, formation, hull, gap, prototype, page);
    search(provider, formula='', elements=(), exact=False, timeout=60.0, urlopen=pubchem._urlopen, limit=LIMIT)
        -> (entries, number found); fetch(provider, id, timeout=60.0, urlopen=...) -> the text of a CIF;
    cif(name, lattice, species, cartesian) -> str.
§6 NOTES
    Only when the user asks, in a worker thread; nothing but the formula and the elements is sent.
§7 TESTS
    tests/compass/test_optimade.py — with a fake server (an answer of Materials Project as it came on 2026-12-04).
§8' ROBUSTNESS / ERRORS
    OSError (URLError, timeout, 502 of a busy server) — the window says which (pubchem.reason); an answer without the
    fields of a structure — ValueError.
"""

from dataclasses import dataclass
import json
import math
import re
import urllib.parse
import urllib.request

from azimuth.i18n import tr
from modules.compass.chemistry import pubchem

LIMIT = 100
ELEMENT = re.compile(r'([A-Z][a-z]?)(\d*)')


@dataclass(frozen=True)
class Provider:
    key: str
    name: str
    base: str
    page: str  # the page of an entry: .format(id of the page)


PROVIDERS = {
    'mp': Provider('mp', 'Materials Project', 'https://optimade.materialsproject.org/v1',
                   'https://next-gen.materialsproject.org/materials/{}'),
    'oqmd': Provider('oqmd', 'OQMD', 'https://oqmd.org/optimade/v1', 'https://oqmd.org/materials/entry/{}'),
}
FIELDS = {
    'mp': ('chemical_formula_reduced', 'nsites', 'space_group_symbol_hermann_mauguin', '_mp_stability'),
    'oqmd': ('chemical_formula_reduced', 'nsites', 'space_group_symbol_hermann_mauguin', '_oqmd_spacegroup',
             '_oqmd_delta_e', '_oqmd_stability', '_oqmd_band_gap', '_oqmd_prototype', '_oqmd_entry_id'),
}


@dataclass(frozen=True)
class Entry:
    provider: str
    id: str
    formula: str
    group: str
    sites: int | None
    formation: float | None  # eV/atom
    hull: float | None  # eV/atom above the convex hull
    gap: float | None  # eV
    prototype: str
    page: str  # the address of its page


def _provider(provider):
    if isinstance(provider, Provider):
        return provider
    if provider not in PROVIDERS:
        raise ValueError(tr('Неизвестная база: {}.').format(provider))
    return PROVIDERS[provider]


def reduced(text):
    squeezed = re.sub(r'[\s\-·]+', '', text or '')
    if not squeezed:
        return ''
    count, position = {}, 0
    for m in ELEMENT.finditer(squeezed):
        if m.start() != position or not m.group(0):
            break
        count[m.group(1)] = count.get(m.group(1), 0) + (int(m.group(2)) if m.group(2) else 1)
        position = m.end()
    if position != len(squeezed) or not count or not all(count.values()):
        raise ValueError(tr('Формула «{}» не читается: напишите её как TiO2 или SrTiO3.').format(text))
    divisor = 0
    for n in count.values():
        divisor = math.gcd(divisor, n)
    return ''.join(e + ('' if count[e] // divisor == 1 else str(count[e] // divisor)) for e in sorted(count))


def _elements(elements):
    chosen = []
    for e in elements:
        e = e.strip()
        if not e:
            continue
        e = e[0].upper() + e[1:].lower()
        if not re.fullmatch(r'[A-Z][a-z]?', e):
            raise ValueError(tr('Элемент «{}» не читается: пишите символы через пробел, например Ti O.').format(e))
        if e not in chosen:
            chosen.append(e)
    return chosen


def query(formula='', elements=(), exact=False):
    parts = []
    if (formula or '').strip():
        parts.append(f'chemical_formula_reduced="{reduced(formula)}"')
    chosen = _elements(elements)
    if chosen:
        parts.append('elements HAS ALL ' + ','.join(f'"{e}"' for e in chosen))
        if exact:
            parts.append(f'nelements={len(chosen)}')
    if not parts:
        raise ValueError(tr('Задайте формулу или элементы.'))
    return ' AND '.join(parts)


def url(provider, formula='', elements=(), exact=False, limit=LIMIT):
    provider = _provider(provider)
    fields = ','.join(FIELDS[provider.key])
    return (provider.base + '/structures?' +
            urllib.parse.urlencode({'filter': query(formula, elements, exact), 'page_limit': str(limit),
                                    'response_fields': fields}, quote_via=urllib.parse.quote))


def entry_url(provider, ident):
    provider = _provider(provider)
    ident = str(ident).strip()
    if not ident or '/' in ident:
        raise ValueError(tr('Неверный номер записи: «{}».').format(ident))
    return provider.base + '/structures/' + urllib.parse.quote(ident)


def _request(address):
    from azimuth import __version__

    return urllib.request.Request(address, headers={
        'User-Agent': f'Azimuth/{__version__} (+https://azimuth-chem.com)', 'Accept': 'application/json'})


def _read(address, timeout, urlopen, pause=2.0):
    """The JSON of an address; a server busy for a moment (5xx — OQMD answered 502 now and then on 2026-12-04) is
    asked once more after pause seconds."""
    import time
    from urllib.error import HTTPError

    for attempt in (1, 2):
        try:
            with urlopen(_request(address), timeout) as response:
                body = response.read().decode('utf-8', errors='replace')
            break
        except HTTPError as error:
            if attempt == 2 or not 500 <= error.code < 600:
                raise
            time.sleep(pause)
    return json.loads(body) if body.strip() else {}


def _float(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def entry(provider, record):
    provider = _provider(provider)
    a = record.get('attributes') or {}
    ident = str(record.get('id', ''))
    group = str(a.get('space_group_symbol_hermann_mauguin') or a.get('_oqmd_spacegroup') or '')
    if provider.key == 'mp':
        stability = a.get('_mp_stability') or {}
        thermo = stability.get('gga_gga+u') or next((v for v in stability.values() if isinstance(v, dict)), {})
        formation, hull, gap = _float(thermo.get('formation_energy_per_atom')), \
            _float(thermo.get('energy_above_hull')), None
        page = provider.page.format(ident)
        prototype = ''
    else:
        formation, hull, gap = _float(a.get('_oqmd_delta_e')), _float(a.get('_oqmd_stability')), \
            _float(a.get('_oqmd_band_gap'))
        number = a.get('_oqmd_entry_id')
        page = provider.page.format(number) if number not in (None, '') else 'https://oqmd.org'
        prototype = str(a.get('_oqmd_prototype') or '')
    sites = a.get('nsites')
    return Entry(provider.key, ident, str(a.get('chemical_formula_reduced') or ''), group,
                 int(sites) if isinstance(sites, (int, float)) else None, formation, hull, gap, prototype, page)


def _order(e):
    return (e.hull is None, e.hull if e.hull is not None else 0.0, e.formation if e.formation is not None else 0.0)


def search(provider, formula='', elements=(), exact=False, timeout=60.0, urlopen=pubchem._urlopen, limit=LIMIT):
    provider = _provider(provider)
    answer = _read(url(provider, formula, elements, exact, limit), timeout, urlopen)
    records = answer.get('data') or []
    if isinstance(records, dict):
        records = [records]
    entries = [entry(provider, r) for r in records if isinstance(r, dict) and r.get('id')]
    meta = answer.get('meta') or {}
    found = meta.get('data_returned')
    found = int(found) if isinstance(found, (int, float)) else len(entries)
    return sorted(entries, key=_order), max(found, len(entries))


def cif(name, lattice, species, cartesian):
    """A CIF of space group P 1 with the cell of lattice (3 × 3, rows a, b, c, Å) and the sites (Å)."""
    import numpy as np

    lattice = np.asarray(lattice, float)
    positions = np.asarray(cartesian, float)
    if lattice.shape != (3, 3) or positions.ndim != 2 or positions.shape[1] != 3 or len(positions) != len(species) \
            or not len(species) or abs(np.linalg.det(lattice)) < 1e-6:
        raise ValueError(tr('В ответе базы нет ячейки или атомов.'))
    a, b, c = (float(np.linalg.norm(v)) for v in lattice)

    def angle(u, v):
        return math.degrees(math.acos(max(-1.0, min(1.0, float(u @ v) / (np.linalg.norm(u) * np.linalg.norm(v))))))

    alpha, beta, gamma = angle(lattice[1], lattice[2]), angle(lattice[0], lattice[2]), angle(lattice[0], lattice[1])
    fractional = positions @ np.linalg.inv(lattice)
    fractional -= np.floor(fractional + 1e-9)
    safe = re.sub(r'[^A-Za-z0-9_.-]', '_', name) or 'structure'
    elements = [m.group(0) if m else 'X' for m in (re.match(r'[A-Z][a-z]?', str(s)) for s in species)]
    total = {e: elements.count(e) for e in sorted(set(elements))}
    formula = ' '.join(e + ('' if n == 1 else str(n)) for e, n in total.items())
    lines = [f'data_{safe}', f"_chemical_formula_sum '{formula}'", f'_cell_length_a {a:.6f}', f'_cell_length_b {b:.6f}', f'_cell_length_c {c:.6f}',
             f'_cell_angle_alpha {alpha:.6f}', f'_cell_angle_beta {beta:.6f}', f'_cell_angle_gamma {gamma:.6f}',
             "_symmetry_space_group_name_H-M 'P 1'", '_symmetry_Int_Tables_number 1', 'loop_',
             '_symmetry_equiv_pos_as_xyz', "'x, y, z'", 'loop_', '_atom_site_label', '_atom_site_type_symbol',
             '_atom_site_fract_x', '_atom_site_fract_y', '_atom_site_fract_z']
    numbers = {}
    for element, (x, y, z) in zip(elements, fractional):
        numbers[element] = numbers.get(element, 0) + 1
        lines.append(f'{element}{numbers[element]} {element} {x:.6f} {y:.6f} {z:.6f}')
    return '\n'.join(lines) + '\n'


def fetch(provider, ident, timeout=60.0, urlopen=pubchem._urlopen):
    provider = _provider(provider)
    answer = _read(entry_url(provider, ident), timeout, urlopen)
    record = answer.get('data') or {}
    if isinstance(record, list):
        record = record[0] if record else {}
    a = record.get('attributes') or {}
    species = a.get('species_at_sites') or []
    # a species named otherwise than its element (OPTIMADE allows it): the element of its 'species' entry
    names = {s.get('name'): (s.get('chemical_symbols') or [s.get('name')])[0] for s in (a.get('species') or [])
             if isinstance(s, dict)}
    species = [names.get(s, s) for s in species]
    return cif(f'{provider.key}_{ident}', a.get('lattice_vectors'), species, a.get('cartesian_site_positions') or [])
