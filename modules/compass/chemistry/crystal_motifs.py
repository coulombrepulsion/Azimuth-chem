"""A contact of a given pair of elements searched in a crystal — Cl···Cl, S···O, C···C up to a chosen distance — as a
list and on the model (as the contact search of Mercury's «Motif search»).

§1 THEORY
    A packing motif is often told by one kind of contact: halogen···halogen (types I and II), S···O of thiophenes,
    O···O of peroxides, the stacking C···C. The contacts window finds the contacts nearer than the sum of the van der
    Waals radii plus a margin; here a pair of elements is asked for up to any distance — the longer contacts of the
    pair and their number in the cell are seen too.
§2 ALGORITHM
    crystal_contacts.contacts with the margin d_max − (r_A + r_B) (its kinds, angles and the types of halogen pairs
    kept), then only the pairs of the two elements (either order) with d_min ≤ d ≤ d_max; the atoms within three bonds
    of each other are not contacts there either.
§4 SPECIFICATION
    MAX_DISTANCE; pair_contacts(crystal, a, b, d_max, d_min=0.0, factor=None) -> (CrystalContact, …) by distance.
§7 TESTS tests/compass/test_crystal_motifs.py.
§8' ROBUSTNESS / ERRORS
    ValueError: an unknown element, d_max outside 0.5–MAX_DISTANCE Å, d_min above d_max.
"""

from azimuth.i18n import tr

MAX_DISTANCE = 6.0  # Å


def pair_contacts(crystal, a, b, d_max, d_min=0.0, factor=None):
    from azimuth.core import Z
    from modules.compass.chemistry import crystal_contacts as cc
    from modules.spectrum.analysis import contacts as mc

    a, b = str(a).strip().capitalize(), str(b).strip().capitalize()
    for element in (a, b):
        if element not in Z:
            raise ValueError(tr('Нет элемента {}.').format(element))
    d_max, d_min = float(d_max), float(d_min)
    if not 0.5 <= d_max <= MAX_DISTANCE or d_min > d_max:
        raise ValueError(tr('Расстояние — до {} Å, «от» не больше «до».').format(MAX_DISTANCE))
    margin = d_max - mc.VDW.get(a, 1.8) - mc.VDW.get(b, 1.8)
    symbols = [atom[0] for atom in cc.cs.walk(crystal, factor).atoms]
    wanted = {a, b}
    found = [c for c in cc.contacts(crystal, factor, margin)
             if {symbols[c.i], symbols[c.j]} == wanted and d_min - 1e-9 <= c.distance <= d_max + 1e-9]
    return tuple(sorted(found, key=lambda c: c.distance))
