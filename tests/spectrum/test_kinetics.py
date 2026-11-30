"""Kinetics of a mechanism (kinetics.py).

Oracles, the solutions of the rate equations in closed form:
  * A → B, k = 1 s⁻¹: c_A = e⁻ᵗ, t½ = ln 2;
  * A ⇌ B, k₊ = 2, k₋ = 1 s⁻¹: equilibrium c_A = k₋/(k₊ + k₋) = 1/3, approached as e^−(k₊+k₋)t;
  * A → I → P (Bateman): k₁ = 1, k₂ = 2 — c_I = k₁/(k₂ − k₁)(e^−k₁t − e^−k₂t); k₁ = k₂ = 1 (a defective matrix) —
    c_I = t e⁻ᵗ;
  * exp of a matrix against numpy's eigen decomposition for a diagonalizable one; a rate below 10⁻³⁰ s⁻¹ refused.
"""

import math

import numpy as np
import pytest

from modules.spectrum.analysis import kinetics as kn


def test_first_order_and_equilibrium():
    t = np.array([0.0, 0.5, 1.0, 3.0])
    c = kn.simulate(2, [(0, 1, 1.0)], [1, 0], t)
    assert np.allclose(c[:, 0], np.exp(-t)) and np.allclose(c.sum(axis=1), 1)
    c = kn.simulate(2, [(0, 1, 2.0), (1, 0, 1.0)], [1, 0], t)
    assert np.allclose(c[:, 0], 1 / 3 + 2 / 3 * np.exp(-3 * t))
    found = kn.run(kn.Network(('A', 'B'), (0, 2), ((0, 1, 1.0),), ()))
    assert abs(found.half_life - math.log(2)) < 2e-3 and found.determining is None


def test_consecutive_steps():
    t = np.linspace(0, 6, 13)
    c = kn.simulate(3, [(0, 1, 1.0), (1, 2, 2.0)], [1, 0, 0], t)
    assert np.allclose(c[:, 1], (np.exp(-t) - np.exp(-2 * t)))
    c = kn.simulate(3, [(0, 1, 1.0), (1, 2, 1.0)], [1, 0, 0], t)
    assert np.allclose(c[:, 1], t * np.exp(-t), atol=1e-10)


def test_the_matrix_exponential_and_limits():
    a = np.array([[-3.0, 1.0], [3.0, -1.0]])
    w, v = np.linalg.eig(a)
    assert np.allclose(kn.expm(a * 2.5), (v @ np.diag(np.exp(w * 2.5)) @ np.linalg.inv(v)).real)
    with pytest.raises(ValueError):
        kn.run(kn.Network(('A', 'B'), (0, 2), ((0, 1, 1e-40),), ()))


def test_a_diagram_becomes_a_network():
    # A → TS (ΔG‡ = 0.03 Eh = 18.83 kcal/mol) → B (−0.01 Eh): two states, k₊ of Eyring forward, the reverse k₋ over
    # the 0.04 Eh barrier back; t½ of A = ln 2 / (k₊ + k₋) within 0.1 % (k₋ is 10⁻⁵ of k₊); the TS determines
    from modules.spectrum.analysis import reaction

    def stage(label, energy, ts=False):
        return reaction.Stage(label, (reaction.typed_species(label, energy, 0.0, 0.0, 0.0, formula='H2', ts=ts),))

    stages = [stage('A', 0.0), stage('TS', 0.03, True), stage('B', -0.01)]
    result = reaction.profile(stages, 'G', 'kcal', 0, 298.15)
    network = kn.from_profile(result, stages, 298.15)
    assert network.labels == ('A', 'B') and len(network.steps) == 2
    forward = reaction.eyring(0.03)
    assert abs(network.steps[0][2] / forward - 1) < 1e-12
    assert abs(network.steps[1][2] / reaction.eyring(0.04) - 1) < 1e-12
    found = kn.run(network)
    assert abs(found.half_life * (forward + reaction.eyring(0.04)) / math.log(2) - 1) < 1e-3
    assert found.determining[0] == 'TS' and abs(found.determining[1] - 0.03 * 627.5094740631) < 1e-6
