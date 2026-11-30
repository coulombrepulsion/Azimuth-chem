"""Analysis of a trajectory of molecular dynamics in a periodic box: the radial distribution function g(r), the running
coordination number and the mean square displacement with the diffusion coefficient.

§1 THEORY
    g_AB(r) — the density of atoms B at the distance r from an atom A over the mean density of B: g = 1 for an ideal
    gas, peaks at the shells of neighbours in a liquid (the first peak of O–O of water at 2.8 Å), sharp lines in a
    crystal. n_AB(r) = 4π ρ_B ∫₀ʳ g(s) s² ds — the number of B within r (the coordination number at the first
    minimum). MSD(τ) = ⟨|r(t + τ) − r(t)|²⟩ over the atoms and the origins t; in a liquid at long τ MSD = 6 D τ
    (Einstein), D — the self-diffusion coefficient (water at 298 K: 2.3·10⁻⁵ cm²/s).
    Allen & Tildesley, «Computer Simulation of Liquids» (2017), ch. 2 and 8.
§2 ALGORITHM
    rdf: every frame with its orthogonal box (a, b, c), the vectors between A and B by the minimum image (d − L
    round(d / L)), the pairs of an atom with itself left out, a histogram up to r_max ≤ half the smallest side (beyond
    it the images count twice), each bin divided by its shell 4π/3 (r₂³ − r₁³), by N_A and by ρ_B = N_B / V (N_B − 1
    when A = B), averaged over the frames. msd: the frames unwrapped — every step of an atom taken by the minimum image
    of the box — then the squares over all origins for every lag; D = slope / 6 of a line through the second half of
    the lags (the first is ballistic, the last noisy), Å² per time unit.
§4 SPECIFICATION
    rdf(frames, boxes, a, b, r_max=None, bins=100) -> (r [], g [], n []); msd(frames, boxes, element, times=None) ->
    (τ [], MSD [] Å²); diffusion(taus, values) -> D Å²/unit; frames — [Molecule] of the same atoms, boxes — [(a, b, c)]
    Å per frame.
§7 TESTS tests/compass/test_md_analysis.py.
§8' ROBUSTNESS / ERRORS
    ValueError: no box (a molecule in vacuum — xtb, ORCA — has no density) or a triclinic one, an element not in the
    frames, fewer than two frames for MSD.
"""

import numpy as np

from azimuth.i18n import tr


def _boxes(frames, boxes):
    if not frames:
        raise ValueError(tr('В траектории нет кадров.'))
    if not boxes or len(boxes) != len(frames) or any(b is None for b in boxes):
        raise ValueError(tr('Нужна прямоугольная ячейка каждого кадра (траектории GROMACS и LAMMPS): у молекулы в '
                            'вакууме нет плотности, RDF и MSD не определены.'))
    return np.array(boxes, dtype=float)


def _indices(frame, element):
    found = [k for k, atom in enumerate(frame.atoms) if atom.symbol == element]
    if not found:
        raise ValueError(tr('В кадрах нет атомов {}.').format(element))
    return np.array(found)


def rdf(frames, boxes, a, b, r_max=None, bins=100):
    sides = _boxes(frames, boxes)
    ia, ib = _indices(frames[0], a), _indices(frames[0], b)
    limit = float(sides.min()) / 2
    r_max = min(float(r_max or limit), limit)
    edges = np.linspace(0.0, r_max, bins + 1)
    total = np.zeros(bins)
    density = 0.0
    for frame, side in zip(frames, sides):
        xyz = np.array([atom.position for atom in frame.atoms], dtype=float)
        d = xyz[ia][:, None, :] - xyz[ib][None, :, :]
        d -= side * np.round(d / side)
        r = np.linalg.norm(d, axis=2)
        if a == b:
            r = r[~np.eye(len(ia), dtype=bool)]
        total += np.histogram(r.ravel(), bins=edges)[0]
        density += (len(ib) - (1 if a == b else 0)) / float(np.prod(side))
    density /= len(frames)
    shells = 4 * np.pi / 3 * (edges[1:] ** 3 - edges[:-1] ** 3)
    g = total / len(frames) / len(ia) / (density * shells)
    n = np.cumsum(total) / len(frames) / len(ia)
    return (edges[:-1] + edges[1:]) / 2, g, n


def msd(frames, boxes, element, times=None):
    sides = _boxes(frames, boxes)
    if len(frames) < 2:
        raise ValueError(tr('Для MSD нужно хотя бы два кадра.'))
    picked = _indices(frames[0], element)
    path = np.array([[frame.atoms[k].position for k in picked] for frame in frames], dtype=float)
    steps = np.diff(path, axis=0)
    steps -= sides[1:, None, :] * np.round(steps / sides[1:, None, :])
    unwrapped = np.concatenate([path[:1], path[:1] + np.cumsum(steps, axis=0)])
    times = np.arange(len(frames), dtype=float) if times is None or None in times else np.array(times, dtype=float)
    lags, values = [], []
    for lag in range(1, len(frames)):
        shift = unwrapped[lag:] - unwrapped[:-lag]
        values.append(float(np.mean(np.sum(shift ** 2, axis=2))))
        lags.append(float(np.mean(times[lag:] - times[:-lag])))
    return lags, values


def diffusion(taus, values):
    half = len(taus) // 2
    x, y = np.array(taus[half:]), np.array(values[half:])
    if len(x) < 2:
        raise ValueError(tr('Для коэффициента диффузии мало кадров.'))
    return float(np.polyfit(x, y, 1)[0] / 6)
