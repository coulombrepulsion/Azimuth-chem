"""pKa of an acid in water from the thermodynamic cycle: G of the gas (a frequency calculation) and ΔG of solvation.

§1 THEORY
    HA(aq) → A⁻(aq) + H⁺(aq), pKa = ΔG_aq / (RT ln 10) (1.364 kcal/mol per unit at 298.15 K).
    G_aq(X) = G_gas(X; 1 atm) + RT ln(RT c°/P) + ΔG*_solv(X): the gas from 1 atm to 1 mol/L (1.894 kcal/mol at
    298.15 K; reaction.molar_shift), then into the solution at 1 mol/L (ΔG*_solv — COSMO-RS of ORCA,
    analysis/cosmors.py, or typed in).
    Absolute: G_aq(H⁺) = G_gas(H⁺) + RT ln(RT c°/P) + ΔG*_solv(H⁺); G_gas(H⁺) = 5/2 RT − T S (Sackur–Tetrode, a
    structureless particle of the mass of the proton: −6.28 kcal/mol at 298.15 K and 1 atm), ΔG*_solv(H⁺) =
    −265.9 kcal/mol (Tissandier et al., J. Phys. Chem. A 102 (1998) 7787; Kelly, Cramer, Truhlar, J. Phys. Chem. B
    110 (2006) 16066) — measured at 298 K only, so the absolute pKa is computed at 298.15 K.
    Relative (an exchange of the proton with a reference acid HB of a known pKa): HA + B⁻ → A⁻ + HB,
    pKa(HA) = pKa(HB) + ΔG_exch/(RT ln 10); the proton and the 1 atm → 1 M steps cancel, and so do much of the
    errors of the solvation of the two anions when the reference is alike (a carboxylic acid for a carboxylic acid).
§2 ALGORITHM
    State(g, solvation): g — G of the gas at 1 atm (hartree), solvation — ΔG*_solv (kcal/mol).
    aqueous(state, T) -> kcal/mol; proton(T) -> kcal/mol; absolute(acid, base) -> pKa; relative(acid, base,
    reference_acid, reference_base, reference_pka) -> pKa; check(acid, base) -> [warnings] (the charge and the atoms
    of the two species: A⁻ = HA − H⁺).
§3 REFERENCES (aqueous, 25 °C; CRC Handbook of Chemistry and Physics, «Dissociation constants of organic acids and
    bases»): REFERENCES {name: (pKa, the acid, the base)}.
§8 ERROR ANALYSIS
    An error of 1.36 kcal/mol in ΔG is one unit of pKa. Absolute: the solvation of an anion by a continuum model is
    wrong by several kcal/mol — 2–5 units; relative with an alike reference — about one unit.
§7 TESTS tests/spectrum/test_pka.py — by hand, and a real case: acetic acid against formic acid (B3LYP-D3(BJ)/
    def2-TZVP, COSMO-RS of ORCA 6.1.1): relative 5.29 (measured 4.76), absolute 1.14.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from modules.spectrum.analysis import thermo

KCAL = 627.5094740631  # kcal/mol per hartree
ATM = 101325.0
PROTON_SOLVATION = -265.9  # kcal/mol, 1 M → 1 M (Tissandier et al. 1998)
PROTON_MASS = 1.007276466621  # u
REFERENCES = {  # pKa, the acid, its base
    'уксусная кислота': (4.756, 'CH3COOH', 'CH3COO⁻'),
    'муравьиная кислота': (3.75, 'HCOOH', 'HCOO⁻'),
    'пропионовая кислота': (4.87, 'C2H5COOH', 'C2H5COO⁻'),
    'хлоруксусная кислота': (2.87, 'ClCH2COOH', 'ClCH2COO⁻'),
    'бензойная кислота': (4.204, 'C6H5COOH', 'C6H5COO⁻'),
    'фенол': (9.99, 'C6H5OH', 'C6H5O⁻'),
    '4-нитрофенол': (7.15, 'O2NC6H4OH', 'O2NC6H4O⁻'),
    'ион аммония': (9.25, 'NH4⁺', 'NH3'),
    'ион метиламмония': (10.66, 'CH3NH3⁺', 'CH3NH2'),
    'ион пиридиния': (5.23, 'C5H5NH⁺', 'C5H5N'),
    'ион имидазолия': (6.99, 'C3H5N2⁺', 'C3H4N2'),
    'ион анилиния': (4.60, 'C6H5NH3⁺', 'C6H5NH2'),
}


@dataclass(frozen=True)
class State:
    g: float  # G of the gas at 1 atm, hartree
    solvation: float  # ΔG*_solv, kcal/mol (1 M → 1 M)
    charge: int | None = None
    counts: tuple = ()


def to_molar(temperature=298.15, pressure=ATM):
    """RT ln(RT c°/P), kcal/mol: the gas from P to 1 mol/L."""
    r = thermo.R
    return r * temperature * math.log(r * temperature * 1000.0 / pressure) / 4184.0


def aqueous(state, temperature=298.15):
    return state.g * KCAL + to_molar(temperature) + state.solvation


def proton(temperature=298.15, pressure=ATM):
    """G of H⁺ in the gas at P (kcal/mol): 5/2 RT − T S, S of Sackur–Tetrode (no internal states)."""
    k, h = thermo.KB, 6.62607015e-34
    m = PROTON_MASS * 1.66053906660e-27
    volume = k * temperature / pressure
    entropy = thermo.R * (math.log((2 * math.pi * m * k * temperature / h ** 2) ** 1.5 * volume) + 2.5)
    return (2.5 * thermo.R * temperature - temperature * entropy) / 4184.0


def unit(temperature=298.15):
    return thermo.R * temperature * math.log(10) / 4184.0


def absolute(acid, base, temperature=298.15):
    proton_aq = proton(temperature) + to_molar(temperature) + PROTON_SOLVATION
    return (aqueous(base, temperature) + proton_aq - aqueous(acid, temperature)) / unit(temperature)


def relative(acid, base, reference_acid, reference_base, reference_pka, temperature=298.15):
    exchange = (aqueous(base, temperature) + aqueous(reference_acid, temperature) - aqueous(acid, temperature)
                - aqueous(reference_base, temperature))
    return reference_pka + exchange / unit(temperature)


def check(acid, base):
    """What is wrong with a pair HA / A⁻: the charge must drop by one and the atoms by one hydrogen."""
    from azimuth.i18n import tr

    out = []
    if acid.charge is not None and base.charge is not None and base.charge != acid.charge - 1:
        out.append(tr('заряд основания ({}) должен быть на единицу меньше заряда кислоты ({})').format(base.charge,
                                                                                                    acid.charge))
    if acid.counts and base.counts:
        a, b = dict(acid.counts), dict(base.counts)
        a['H'] = a.get('H', 0) - 1
        if {k: v for k, v in a.items() if v} != {k: v for k, v in b.items() if v}:
            out.append(tr('основание должно отличаться от кислоты ровно одним атомом водорода'))
    return out
