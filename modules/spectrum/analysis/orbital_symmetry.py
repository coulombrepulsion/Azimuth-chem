"""The irreducible representation of every orbital of an ORCA calculation with UseSym, from the orbitals themselves:
ORCA labels in «ORBITAL ENERGIES» the occupied orbitals and the first ten virtual ones only.

§1 THEORY
    An orbital ψ of a non-degenerate irreducible representation Γ of an abelian group (ORCA labels in D2h and its
    subgroups) obeys ψ(R r) = χ_Γ(R) ψ(r) with χ = ±1 for every operation R. ORCA keeps the molecule with the
    elements along the axes through the origin (its «Symmetry-perfected Cartesians»), so R is a diagonal matrix: C₂(z)
    diag(−1, −1, 1), σ(xz) diag(1, −1, 1), i −1 … The characters of Γ — the table of the group
    (azimuth/character_tables.py, Cotton, the same names of the classes).
§2 ALGORITHM
    The values of all the orbitals at SAMPLE points about the atoms (gto.basis_at @ coefficients) and at their images;
    χ(R) — the ratio where |ψ| is above a tenth of its largest value, accepted when every ratio is within TOLERANCE of
    +1 or of −1; the representation — the row of the table with those characters. The labels ORCA printed are the
    check: when the representation found for any of them differs, or a group's classes are not along the axes as
    named, nothing is added (the frame is not the one assumed). The others get the representation and the number of
    their kind in the order of energy within the spin — as ORCA numbers them (3a₁ is the third a₁).
§4 SPECIFICATION
    complete(orbital_set) -> OrbitalSet (all the orbitals labelled, or the same set); characters(orbital_set, operations)
    -> (norbitals, noperations) array of ±1 or 0 (not an eigenfunction); OPERATIONS {class label: 3×3 matrix}.
§7 TESTS tests/spectrum/test_orbital_symmetry.py.
"""

from dataclasses import replace

import numpy as np

from modules.spectrum.analysis import gto

SAMPLE = 48
TOLERANCE = 1e-3
OPERATIONS = {
    'E': np.eye(3), 'i': -np.eye(3),
    'C₂': np.diag([-1.0, -1.0, 1.0]), 'C₂(z)': np.diag([-1.0, -1.0, 1.0]), 'C₂(y)': np.diag([-1.0, 1.0, -1.0]),
    'C₂(x)': np.diag([1.0, -1.0, -1.0]),
    'σh': np.diag([1.0, 1.0, -1.0]), 'σ(xy)': np.diag([1.0, 1.0, -1.0]), 'σ(xz)': np.diag([1.0, -1.0, 1.0]),
    'σ(yz)': np.diag([-1.0, 1.0, 1.0]), 'σv(xz)': np.diag([1.0, -1.0, 1.0]), "σv'(yz)": np.diag([-1.0, 1.0, 1.0]),
}


def characters(orbital_set, operations):
    rng = np.random.default_rng(20261201)
    centres = np.asarray(orbital_set.centres, dtype=float)
    points = centres[rng.integers(len(centres), size=SAMPLE)] + rng.normal(scale=1.2, size=(SAMPLE, 3))
    psi = gto.basis_at(orbital_set.shells, centres, points) @ orbital_set.coefficients
    found = np.zeros((psi.shape[1], len(operations)))
    for k, R in enumerate(operations):
        moved = gto.basis_at(orbital_set.shells, centres, points @ R.T) @ orbital_set.coefficients
        for n in range(psi.shape[1]):
            big = np.abs(psi[:, n]) > 0.1 * np.abs(psi[:, n]).max()
            ratio = moved[big, n] / psi[big, n]
            for sign in (1.0, -1.0):
                if big.any() and np.all(np.abs(ratio - sign) < TOLERANCE):
                    found[n, k] = sign
    return found


def _kind(label):
    """«3a₁» -> «a₁»."""
    return label.lstrip('0123456789')


def complete(orbital_set):
    from azimuth import character_tables
    from modules.spectrum.readers.orbital_files import mulliken

    group = character_tables.GROUPS.get(orbital_set.point_group)
    orbitals = orbital_set.orbitals
    if group is None or all(o.symmetry for o in orbitals) or not any(o.symmetry for o in orbitals):
        return orbital_set
    labels = [label for _, label, _, _ in group.classes]
    if any(label not in OPERATIONS for label in labels):
        return orbital_set
    chi = characters(orbital_set, [OPERATIONS[label] for label in labels])
    names = {tuple(float(x) for x in characters_): mulliken(name) for name, characters_, _ in group.irreps}
    kinds = [names.get(tuple(row)) for row in chi]
    if any(o.symmetry and _kind(o.symmetry) != kind for o, kind in zip(orbitals, kinds)):
        return orbital_set  # the frame or the group is not the one assumed: ORCA's labels are kept as they are
    counts, done = {}, []
    for o, kind in zip(orbitals, kinds):
        if kind is None:
            done.append(o)
            continue
        counts[(o.spin, kind)] = counts.get((o.spin, kind), 0) + 1
        label = f'{counts[(o.spin, kind)]}{kind}'
        if o.symmetry and o.symmetry != label:
            return orbital_set  # ORCA numbers otherwise: keep its labels
        done.append(replace(o, symmetry=label))
    return replace(orbital_set, orbitals=tuple(done))
