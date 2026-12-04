"""The optical properties of a crystal of Quantum ESPRESSO (qe_inputs.OPTICS_TASK): ε₁(ω), ε₂(ω) of epsilon.x, the
check of their scale by ε∞ of ph.x, n, k, the absorption and the reflectivity.

§1 THEORY
    The dielectric function of the independent particles (the random phase approximation without local fields):
    ε₂(ω) ∝ Σ |⟨c|p|v⟩|² δ(E_c − E_v − ħω) over the occupied v and the empty c bands, ε₁ by the same sum with the
    dispersion of each transition (epsilon.x of QE: Drude–Lorentz shapes of width intersmear). From ε = ε₁ + iε₂:
    the refractive index n and the extinction k, n + ik = √ε (n = √((|ε| + ε₁)/2), k = √((|ε| − ε₁)/2)); the absorption
    coefficient α = 2ωk/c (cm⁻¹); the reflectivity at normal incidence R = ((n − 1)² + k²)/((n + 1)² + k²). ε∞ = ε₁(0)
    of an insulator; n₀ = √ε∞. DFT (PBE) puts the onset too low (its gap is too small) and, without local fields and
    excitons, ε∞ a little too high (Si: about 13.5 against 11.7 measured).
§2 THE SCALE OF epsilon.x
    epsilon.x of Quantum ESPRESSO 7.6 (the conda-forge build of this computer, checked 2026-12-04) gives ε₂ and ε₁ − 1
    four times too large, whatever the pseudopotentials (norm-conserving PseudoDojo or the US/PAW of SSSP), with or
    without symmetry: silicon ε₁(0) = 51.5 where ph.x (the linear response, the same run) gives ε∞ = 14.0, NaCl 7.89
    (≈ 2.7 expected); the energies of the peaks are right. So the job of an insulator also runs ph.x (ε∞ only) and the
    scale is chosen by the ratio r = (ε₁(0) − 1)/(ε∞(ph.x) − 1): ≈ 4 (SCALE_FOUR) — divided by 4; ≈ 1 (SCALE_ONE) —
    kept (a build that is right); else kept and said. A metal (no ph.x): divided by 4 when the version of epsilon.x is
    one checked here (KNOWN_FOUR), else kept and said.
§4 SPECIFICATION
    Optics(energy (n,), eps1 (n, 3), eps2 (n, 3), scale, how, version, eps_ph); read(folder) -> Optics | None;
    read_columns(text) -> (energy, values (n, 3)); ph_epsilon(text) -> float | None; version(text) -> str;
    scale_of(eps1_0, eps_ph, version) -> (scale, how); derived(energy, eps1, eps2) -> dict of arrays (n, k, alpha,
    reflectivity); eps_infinity(found) -> float; lines(found, measured=None) -> [str]; MEASURED {formula: ε∞}.
§7 TESTS tests/compass/test_optics.py — silicon of pw.x/ph.x/epsilon.x 7.6 (tests/data/qe/optics).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HBARC = 1.973269804e-5  # eV·cm
KNOWN_FOUR = ('7.6',)  # the versions of epsilon.x whose scale was checked against ph.x here (§2)
SCALE_FOUR = (2.8, 5.5)
SCALE_ONE = (0.6, 1.6)
# ε∞ measured (the refractive index squared in the transparent region): semiconductors — O. Madelung, Semiconductors:
# Data Handbook, 3rd ed. (Springer, 2004); the ionic crystals — the handbook values of the CRC Handbook of Chemistry and
# Physics; for a comparison of the order (DFT without local fields and excitons is a few per cent to 15 % higher)
MEASURED = {'C': 5.7, 'Si': 11.7, 'Ge': 16.0, 'GaAs': 10.9, 'SiC': 6.52, 'AlP': 7.54, 'ZnS': 5.13, 'BN': 4.46,
            'NaCl': 2.34, 'NaF': 1.74, 'LiF': 1.96, 'LiCl': 2.75, 'MgO': 2.96}


@dataclass(frozen=True)
class Optics:
    energy: np.ndarray  # eV
    eps1: np.ndarray  # (n, 3), the scale chosen applied
    eps2: np.ndarray
    scale: float  # what epsilon.x was divided by
    how: str  # 'ph' | 'version' | 'unclear' | 'unknown'
    version: str
    eps_ph: float | None  # ε∞ of ph.x (mean of the diagonal)
    raw_eps0: float  # ε₁(0) as epsilon.x printed it (the mean of x, y, z)


def read_columns(text):
    rows = []
    for line in (text or '').splitlines():
        words = line.split()
        if not words or words[0].startswith('#'):
            continue
        try:
            rows.append([float(w) for w in words[:4]])
        except ValueError:
            continue
    if not rows or any(len(r) < 4 for r in rows):
        raise ValueError('файл epsilon.x не читается')
    data = np.array(rows)
    return data[:, 0], data[:, 1:4]


_PH = re.compile(r'Dielectric constant in cartesian axis\s*\n\s*\n?((?:\s*\(.*\)\s*\n){3})')


def ph_epsilon(text):
    """ε∞ of ph.x: the mean of the diagonal of its last «Dielectric constant in cartesian axis»."""
    found = _PH.findall(text or '')
    if not found:
        return None
    rows = [[float(v) for v in line.strip().strip('()').split()] for line in found[-1].strip().splitlines()]
    return float(np.mean([rows[k][k] for k in range(3)]))


def version(text):
    found = re.findall(r'Program EPSILON v\.(\d+\.\d+(?:\.\d+)?)', text or '', re.I)
    return found[-1] if found else ''


def _known(number):
    return any(number == v or number.startswith(v + '.') for v in KNOWN_FOUR)


def scale_of(eps1_0, eps_ph, number):
    if eps_ph is not None and eps_ph > 1.0:
        r = (eps1_0 - 1.0) / (eps_ph - 1.0)
        if SCALE_FOUR[0] <= r <= SCALE_FOUR[1]:
            return 4.0, 'ph'
        if SCALE_ONE[0] <= r <= SCALE_ONE[1]:
            return 1.0, 'ph'
        return 1.0, 'unclear'
    if number and _known(number):
        return 4.0, 'version'
    return 1.0, 'unknown'


def read(folder):
    from modules.sextant import qe_inputs

    folder = Path(folder)
    real, imaginary = (folder / name for name in qe_inputs.EPS_FILES)
    if not real.is_file() or not imaginary.is_file():
        return None
    energy, eps1 = read_columns(real.read_text(encoding='utf-8', errors='replace'))
    energy2, eps2 = read_columns(imaginary.read_text(encoding='utf-8', errors='replace'))
    if len(energy) != len(energy2):
        raise ValueError('у ε₁ и ε₂ разные сетки энергий')
    pw = folder / 'pw.out'
    ph = folder / 'ph-eps.out'
    eps_ph = ph_epsilon(ph.read_text(encoding='utf-8', errors='replace')) if ph.is_file() else None
    number = version(pw.read_text(encoding='utf-8', errors='replace')) if pw.is_file() else ''
    raw = float(np.mean(eps1[0]))
    scale, how = scale_of(raw, eps_ph, number)
    return Optics(energy, 1.0 + (eps1 - 1.0) / scale, eps2 / scale, scale, how, number, eps_ph, raw)


def derived(energy, eps1, eps2):
    modulus = np.hypot(eps1, eps2)
    n = np.sqrt(np.maximum(0.0, (modulus + eps1) / 2))
    k = np.sqrt(np.maximum(0.0, (modulus - eps1) / 2))
    alpha = 2 * np.asarray(energy) * k / HBARC  # cm⁻¹
    reflectivity = ((n - 1) ** 2 + k ** 2) / ((n + 1) ** 2 + k ** 2)
    return {'n': n, 'k': k, 'alpha': alpha, 'reflectivity': reflectivity}


def eps_infinity(found):
    return float(np.mean(found.eps1[0]))


def isotropic(found):
    """ε₁, ε₂ averaged over x, y, z (the response of a powder, a cubic crystal exactly)."""
    return found.eps1.mean(axis=1), found.eps2.mean(axis=1)


def lines(found, measured=None):
    from azimuth.i18n import tr

    eps1, eps2 = isotropic(found)
    out = []
    eps0 = eps_infinity(found)
    metal = float(eps2[0]) > 0.5 or eps0 < 1.0  # absorption at ω → 0: the Drude term of a metal
    if not metal:
        out.append(tr('ε∞ = {} (n₀ = {}) по epsilon.x — независимые частицы, без локальных полей').format(
            f'{eps0:.2f}', f'{np.sqrt(max(eps0, 0.0)):.2f}'))
    if found.eps_ph is not None:
        out.append(tr('ε∞ по ph.x (линейный отклик, с локальными полями): {}').format(f'{found.eps_ph:.2f}'))
    if measured is not None:
        out.append(tr('Опыт: ε∞ = {} — PBE обычно немного выше (щель мала, нет экситонов).').format(f'{measured:g}'))
    peak = int(np.argmax(eps2))
    out.append(tr('Максимум ε₂: {} эВ ({}).').format(f'{found.energy[peak]:.2f}', f'{eps2[peak]:.1f}'))
    raw = f'{found.raw_eps0:.2f}'
    how = {
        'ph': tr('epsilon.x {} дал ε₁(0) = {}; по сравнению с ph.x его ε₂ и ε₁ − 1 поделены на 4 — известная ошибка '
                 'масштаба этой версии.').format(found.version, raw) if found.scale == 4 else
        tr('Масштаб epsilon.x {} совпал с ph.x — спектр взят как есть.').format(found.version),
        'version': tr('ε₂ и ε₁ − 1 поделены на 4: так завышает epsilon.x {} (проверено на изоляторах по ph.x; у металла '
                      'сверки нет).').format(found.version),
        'unclear': tr('epsilon.x и ph.x разошлись не в 1 и не в 4 раза (ε₁(0) = {}) — спектр взят как есть, проверьте '
                      'сетку k и число зон.').format(raw),
        'unknown': tr('Масштаб epsilon.x {} здесь не проверен и не с чем сверить (металл) — спектр как есть.').format(
            found.version or '?'),
    }[found.how]
    out.append(how)
    return out


def measured_for(entry):
    return MEASURED.get(entry.get('formula')) if entry else None
