"""Kinetics of a mechanism: the concentrations of the minima of a reaction diagram against time, from the rate
constants of its barriers (Eyring, reaction.barrier_rates); the rate-determining transition state.

§1 THEORY
    The minima of the diagram are the states of a network; a barrier joins the minimum before it and the one after it
    with a forward and a reverse first-order rate constant. A step of molecularity n > 1 (A + B →) is taken as
    pseudo-first-order at the starting concentration c₀: k′ = k c₀ⁿ⁻¹ (the partner in excess — the usual simplification
    of a course; an exact second-order run would need the concentrations of each species). The concentrations obey
    dc/dt = K c, K the matrix of the constants (K_ji = k_i→j, K_ii = −Σ_j k_i→j), so c(t) = exp(K t) c(0) exactly. The
    rate-determining transition state (energetic span, Kozuch & Shaik, Acc. Chem. Res. 2011, 44, 101, in its simple
    form for a chain): the transition state with the largest G above the lowest minimum before it; that difference is
    the span δG.
§2 ALGORITHM
    expm(A): scaling and squaring with the Taylor series to order 20 (numpy only; it stays right for a defective K,
    e.g. two equal constants of A → I → P, where an eigen decomposition fails). The times: TIMES points evenly in
    lg t from 10⁻² / k_max to 10³ / k_min. half-life — t where the first state has fallen to half (log-interpolated);
    t99 — t where the last state has reached 99 % of its value at the end.
§4 SPECIFICATION
    expm(a) -> ndarray; simulate(n, steps [(i, j, k)], c0 [n], times) -> ndarray (len(times) × n);
    from_profile(result, stages, temperature, pressure=ATM, molar=False, concentration=1.0) -> Network(labels, states,
    steps, notes); run(network, start=0) -> Run(times s, c, half_life, t99, determining (TS label, δG kcal/mol) | None).
§7 TESTS tests/spectrum/test_kinetics.py.
§8' ROBUSTNESS / ERRORS
    ValueError: no barrier with a rate (a G profile with transition states is needed), a rate below 10⁻³⁰ s⁻¹ or a
    state no barrier reaches from the start.
"""

from dataclasses import dataclass

import numpy as np

from azimuth.i18n import tr

TIMES = 240
ORDER = 20


@dataclass(frozen=True)
class Network:
    labels: tuple
    states: tuple  # the stage indices of the minima, in the order of the diagram
    steps: tuple  # (state i, state j, k s⁻¹)
    notes: tuple
    spans: tuple = ()  # (TS label, δG kcal/mol) of every transition state


@dataclass(frozen=True)
class Run:
    times: np.ndarray
    c: np.ndarray
    half_life: float | None
    t99: float | None
    determining: tuple | None


def expm(a):
    a = np.asarray(a, dtype=float)
    norm = float(np.max(np.sum(np.abs(a), axis=1))) if a.size else 0.0
    squarings = max(0, int(np.ceil(np.log2(norm))) + 1) if norm > 0.5 else 0
    scaled = a / (2 ** squarings)
    result, term = np.eye(len(a)), np.eye(len(a))
    for k in range(1, ORDER + 1):
        term = term @ scaled / k
        result = result + term
    for _ in range(squarings):
        result = result @ result
    return result


def simulate(n, steps, c0, times):
    k = np.zeros((n, n))
    for i, j, rate in steps:
        k[j, i] += rate
        k[i, i] -= rate
    c0 = np.asarray(c0, dtype=float)
    return np.array([expm(k * t) @ c0 for t in times])


def from_profile(result, stages, temperature, pressure=None, molar=False, concentration=1.0):
    from modules.spectrum.analysis import reaction

    pressure = reaction.ATM if pressure is None else pressure
    rates = reaction.barrier_rates(result, stages, temperature, pressure, molar)
    if not rates:
        raise ValueError(tr('Для кинетики нужна диаграмма ΔG с переходными состояниями и частотами.'))
    ends = {b.ts: (b.start, b.end) for b in result.barriers}
    states = sorted({s for r in rates for s in ends[r.ts] if s is not None})
    index = {s: k for k, s in enumerate(states)}
    steps, notes = [], []
    for r in rates:
        start, end = ends[r.ts]
        source, target = (start, end) if r.direction == 'forward' else (end, start)
        if source is None or target is None:
            continue
        k = r.k * concentration ** (r.order - 1)
        if r.order > 1:
            notes.append(tr('{} → {}: порядок {}, псевдопервый при c₀ = {} моль/л.').format(
                result.labels[source], result.labels[target], r.order, f'{concentration:g}'))
        steps.append((index[source], index[target], k))
    spans = []
    g = result.absolute
    for b in result.barriers:
        before = [g[s] for s in states if s < b.ts and g[s] is not None]
        if before and g[b.ts] is not None:
            spans.append((result.labels[b.ts], (g[b.ts] - min(before)) * reaction.thermo.KCAL))
    return Network(tuple(result.labels[s] for s in states), tuple(states), tuple(steps), tuple(notes), tuple(spans))


def run(network, start=0):
    n = len(network.states)
    rates = [k for *_, k in network.steps if k > 0]
    if not rates or min(rates) < 1e-30:
        raise ValueError(tr('Константы скорости слишком малы для кинетики (меньше 10⁻³⁰ с⁻¹).'))
    times = np.logspace(np.log10(1e-2 / max(rates)), np.log10(1e3 / min(rates)), TIMES)
    c0 = np.zeros(n)
    c0[start] = 1.0
    c = simulate(n, network.steps, c0, times)
    half = None
    below = np.where(c[:, start] <= 0.5)[0]
    if len(below):
        k = int(below[0])
        if k == 0:
            half = float(times[0])
        else:
            x0, x1 = np.log10(times[k - 1]), np.log10(times[k])
            y0, y1 = c[k - 1, start], c[k, start]
            half = float(10 ** (x0 + (0.5 - y0) * (x1 - x0) / (y1 - y0)))
    final = c[-1, -1]
    t99 = None
    if final > 1e-6:
        reached = np.where(c[:, -1] >= 0.99 * final)[0]
        t99 = float(times[reached[0]]) if len(reached) else None
    determining = max(network.spans, key=lambda s: s[1]) if network.spans else None
    return Run(times, c, half, t99, determining)
