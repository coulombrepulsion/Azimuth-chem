"""Point defects in a supercell — a vacancy, a substituted atom, an interstitial atom — and the formation energy of a
defect from the energies of two calculations: «Кристалл → Ячейка и решётка → Дефект в суперячейке…».

§1 THEORY
    A point defect is modelled in a supercell large enough that it does not see its own periodic images (3–4 cells
    of a small crystal per edge, 8–12 Å between the copies; a test: the energy no longer changes with the size). The
    formation energy of a neutral defect E_f = E(defect) − E(host) − Σ Δnᵢ μᵢ, Δnᵢ — the atoms of element i added
    (+1 for an interstitial, −1 for the atom taken away by a vacancy, −1 and +1 for a substitution), μᵢ — its chemical
    potential: the energy per atom of its element in its standard state (the metal, half of O₂ …) or of the conditions
    of growth (Freysoldt et al., Rev. Mod. Phys. 2014, 86, 253). The calculations must be of the same method,
    basis/cutoff and k-points, the supercell the same (the defect relaxed in it).
§2 ALGORITHM
    The supercell n₁ × n₂ × n₃ (crystal.supercell: group P 1, the atoms of every cell); the defect at the site k of it
    (the order of crystal.unit_cell, the first cell first): a vacancy takes the site away, a substitution changes its
    element and label, an interstitial adds an atom at a fractional position — refused closer than MIN_GAP Å to an
    atom. free_point(crystal): the point of a grid of about STEP Å in the cell farthest from every atom and its images
    (the centre of the largest void — the tetrahedral hole of rock salt), refined by a finer grid around it.
§4 SPECIFICATION
    MIN_GAP, STEP; KINDS = ('vacancy', 'substitution', 'interstitial'); make(crystal, n=(2, 2, 2), kind='vacancy',
    site=0, symbol='', position=None) -> Defect(crystal, changes {element: Δn}, note); free_point(crystal) ->
    ((x, y, z) fractions, distance Å to the nearest atom); formation_energy(e_defect, e_host, changes, potentials) -> eV
    (the energies in eV; a missing μ — ValueError).
§7 TESTS tests/compass/test_crystal_defects.py.
§8' ROBUSTNESS / ERRORS
    ValueError: an unknown kind or element, a site outside the supercell, an interstitial too close to an atom or
    outside 0 ≤ f < 1, a vacancy of the last atom.
"""

from dataclasses import dataclass, replace

import numpy as np

from azimuth.i18n import tr

MIN_GAP = 1.0  # Å
STEP = 0.3  # Å, the first grid of free_point
KINDS = ('vacancy', 'substitution', 'interstitial')


@dataclass(frozen=True)
class Defect:
    crystal: object
    changes: dict
    note: str


def _gaps(cell, sites, points):
    """The distance of every fractional point to the nearest site (and its images in the 27 cells around)."""
    rows = np.array(cell.vectors(), dtype=float)
    frac = np.array([(s.x, s.y, s.z) for s in sites], dtype=float)
    shifts = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)], dtype=float)
    images = ((frac[:, None, :] + shifts[None, :, :]).reshape(-1, 3)) @ rows
    best = np.full(len(points), np.inf)
    xyz = np.asarray(points, dtype=float) @ rows
    for start in range(0, len(images), 2000):
        chunk = images[start:start + 2000]
        best = np.minimum(best, np.min(np.linalg.norm(xyz[:, None, :] - chunk[None, :, :], axis=2), axis=1))
    return best


def free_point(crystal):
    from modules.compass.chemistry import crystal as cr

    sites = [cr.Site(label, symbol, fx, fy, fz) for symbol, fx, fy, fz, label in cr.unit_cell(crystal)]
    c = crystal.cell
    counts = [max(4, int(np.ceil(length / STEP))) for length in (c.a, c.b, c.c)]
    axes = [np.arange(n) / n for n in counts]
    grid = np.array(np.meshgrid(*axes, indexing='ij')).reshape(3, -1).T
    gaps = _gaps(c, sites, grid)
    best = grid[int(np.argmax(gaps))]
    span = np.array([1.0 / n for n in counts])
    fine = np.array(np.meshgrid(*[np.linspace(-s, s, 9) for s in span], indexing='ij')).reshape(3, -1).T + best
    fine %= 1.0
    gaps = _gaps(c, sites, fine)
    k = int(np.argmax(gaps))
    return tuple(float(x) for x in fine[k]), float(gaps[k])


def make(crystal, n=(2, 2, 2), kind='vacancy', site=0, symbol='', position=None):
    from azimuth.core import Z
    from modules.compass.chemistry import crystal as cr

    if kind not in KINDS:
        raise ValueError(tr('Неизвестный вид дефекта: {}.').format(kind))
    big = cr.supercell(crystal, n)
    if big is crystal:  # 1 × 1 × 1: the cell itself, in P 1
        cell_sites = tuple(cr.Site(label, s, fx, fy, fz) for s, fx, fy, fz, label in cr.unit_cell(crystal))
        big = replace(crystal, sites=cell_sites, operations=(cr.operation('x, y, z'),), space_group='P 1', number=1)
    sites = list(big.sites)
    size = 'x'.join(str(int(k)) for k in n)
    if kind == 'interstitial':
        element = str(symbol).strip().capitalize()
        if element not in Z:
            raise ValueError(tr('Нет элемента {}.').format(symbol))
        f = tuple(float(x) for x in position)
        if len(f) != 3 or any(not 0 <= x < 1 for x in f):
            raise ValueError(tr('Положение междоузлия — доли суперячейки от 0 до 1.'))
        gap = float(_gaps(big.cell, sites, [f])[0])
        if gap < MIN_GAP:
            raise ValueError(tr('Междоузлие ближе {} Å к атому ({} Å) — выберите другое место.').format(
                MIN_GAP, f'{gap:.2f}'))
        sites.append(cr.Site(f'{element}{len(sites) + 1}', element, *f))
        changes, note = {element: 1}, tr('{} в междоузлии ({}), до ближайшего атома {} Å').format(
            element, ', '.join(f'{x:.4f}' for x in f), f'{gap:.2f}')
        title = f'{crystal.title or "crystal"} {size} {element}_i'
    else:
        if not 0 <= int(site) < len(sites):
            raise ValueError(tr('Нет атома с номером {} в суперячейке ({} атомов).').format(int(site) + 1, len(sites)))
        old = sites[int(site)]
        if kind == 'vacancy':
            if len(sites) == 1:
                raise ValueError(tr('Нельзя убрать единственный атом.'))
            del sites[int(site)]
            changes, note = {old.symbol: -1}, tr('вакансия {} ({})').format(old.symbol, old.label)
            title = f'{crystal.title or "crystal"} {size} V_{old.symbol}'
        else:
            element = str(symbol).strip().capitalize()
            if element not in Z:
                raise ValueError(tr('Нет элемента {}.').format(symbol))
            if element == old.symbol:
                raise ValueError(tr('Атом {} уже {}.').format(old.label, element))
            sites[int(site)] = replace(old, symbol=element, label=f'{element}{int(site) + 1}')
            changes = {old.symbol: -1, element: 1}
            note = tr('{} на месте {} ({})').format(element, old.symbol, old.label)
            title = f'{crystal.title or "crystal"} {size} {element}_{old.symbol}'
    made = replace(big, title=title, sites=tuple(sites), formula_sum='', formula_z=0)
    return Defect(made, changes, note)


def formation_energy(e_defect, e_host, changes, potentials):
    missing = [element for element in changes if element not in potentials]
    if missing:
        raise ValueError(tr('Нужен химический потенциал: {}.').format(', '.join(missing)))
    return float(e_defect) - float(e_host) - sum(dn * float(potentials[element]) for element, dn in changes.items())
