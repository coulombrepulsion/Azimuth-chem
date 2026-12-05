"""The free energy of solvation by openCOSMO-RS from the surface files of ORCA (.orcacosmo), computed here.

HEADER «! COSMORS(water)» of ORCA 6 runs BP86/def2-TZVPD single points of the solute (gas, CPCM) and of the
    solvent (CPCM), writes <name>.solute.orcacosmo, <name>.solvent.orcacosmo and the job <name>.json, and calls the
    program openCOSMORS — which the ORCA 6.0.1 build for macOS does not have (it stops with «No such file»). This
    module does that last step from the same files and the parameters ORCA wrote into the job, so the answer is the
    same on any computer; where ORCA printed its own value it is shown beside ours. Wilkinson convention, §1-8.

§1 THEORY (openCOSMO-RS: Gerlach et al., Fluid Phase Equilib. 560 (2022) 113472; the solvation energy of version 24a:
    Müller et al., Fluid Phase Equilib. 2024 — and the C++ program of TUHH that ORCA calls; COSMO-RS: Klamt 1995,
    Klamt, Jonas, Bürger, Lohrenz 1998, Klamt and Eckert 2000)
    The surface of the molecule in a perfect conductor is cut into segments ν (area a_ν, screening charge q_ν,
    σ_ν = q_ν/a_ν; ORCA's charges corrected for the outlying charge). σ is averaged over a disk of radius r_av:
    σ̄_ν = Σ_μ σ_μ w_νμ / Σ_μ w_νμ, w_νμ = (r_μ² r_av² / (r_μ² + r_av²)) · exp(−d_νμ² / (r_μ² + r_av²)),
    r_μ² = a_μ/π; with r_av = 0.5 Å — σ, with r_av,corr = 1 Å — σ_corr, and σ⊥ = σ_corr − 0.816 σ.
    A segment of σ < 0 on a donor element is a hydrogen-bond donor; of σ ≥ 0 on an acceptor element — an acceptor
    (hydrogen counted as 100 + Z of its nearest heavy atom where the model says so). The area of each segment is
    split between the two nearest points of a grid of σ (and of σ⊥ or σ_corr) of step 0.001 e/Å², linearly — the
    segment types t, each with the area A_it of molecule i.
    Contact energy of two segment types (J/mol), effective contact area a_eff:
    E_mf = (α a_eff / 2) (σ_t + σ_u) [(σ_t + σ_u) + f_corr (σ⊥_t + σ⊥_u)],
    E_hb = c_hb(T) a_eff [min(0, σ_don + σ_hb) · max(0, σ_acc − σ_hb)] (both orders), c_hb(T) = c_hb (1 − C_T + C_T
    298.15/T). Segment activity coefficients of the mixture with the segment fractions X_t = Σ_i x_i A_it / Σ_i x_i A_i
    (COSMOSPACE, solved by damped substitution): 1/Γ_t = Σ_u X_u Γ_u exp(−E_tu/RT).
    ln γ_i (residual, the conductor as reference) = Σ_t (A_it / a_eff) ln Γ_t;
    combinatorial (Staverman–Guggenheim): φ_i = V_i/Σ x V, θ_i = A_i/Σ x A,
    ln γ_i = ln φ_i + 1 − φ_i − (z/2)(A_i/A_std)(ln(φ_i/θ_i) + 1 − φ_i/θ_i) (A_i, V_i of the cavity).
    Free energy of solvation of a solute at infinite dilution (kcal/mol; gas 1 mol/L → solution 1 mol/L):
    ΔG_solv = (E_COSMO − E_gas) + RT ln γ_i − Σ_el τ_el A_el − ω_ring n_ring − RT ln(V_ig/V_solvent) − η,
    A_el — the area of the segments of element el, n_ring — the atoms in rings, V_ig = RT/101325 Pa, V_solvent — the
    molar volume of the solvent at 25 °C (water 18.0686 cm³/mol; others the QSPR of the C++ program of TUHH from the
    number of atoms, the cavity area and the second and fourth moments of σ; for BP86/def2-TZVPD only).
    The surface of the solute is that of a perfect conductor and E_COSMO, E_gas do not depend on the solvent: one run
    gives ΔG in every solvent whose surface is known. The partition between two solvents at equal concentrations:
    log K = (ΔG_1 − ΔG_2) / (RT ln 10); logP (octanol/water) with 1 = water, 2 = dry 1-octanol (measured logP is for
    water-saturated octanol — a few tenths for polar molecules).
§2 ALGORITHM
    read(path) -> Surface; segments(surface, model) -> (keys of the types, their areas); activity(surfaces, x, T,
    model) -> (ln γ residual, ln γ combinatorial) in the conductor reference; solvation(solutes, solvent, e_gas,
    rings, T, model) -> [ΔG kcal/mol]; job(path of <name>.json) -> Job (the files, the energies in the gas, the
    rings, the model with ORCA's numbers) and solvation_of_job(job) -> the ΔG of the solute; solvation_in(job, solvent)
    — in another solvent kept here (SOLVENTS: water, octanol), log_p(job) -> (logP, ΔG water, ΔG octanol).
§3 PARAMETERS
    ORCA_24A — openCOSMO-RS 24a as ORCA 6 writes it into its job (a_eff 5.925 Å², ln of α and c_hb over the original
    5950 and 36700 kJ/mol Å² e², σ_hb 0.009611, A_std 41.624 Å², z 10, τ, η, ω_ring), with what the job does not say
    as the program openCOSMORS of ORCA does it: σ_corr (not σ⊥) on the grid and the hydrogen-bond classes of the C++
    program (0.318.1: with σ⊥ and any element a donor or an acceptor, as the Python 24a of TUHH, the anions were 0.1–0.14
    kcal/mol off ORCA 6.1.1, the neutral molecules a few thousandths).
    DEFAULT_ORCA — the first openCOSMO-RS parameters for ORCA files (σ⊥, hydrogen donors only, the classic acceptors).
    MODEL_25A_NO_POLARIZABILITY — 25a without the dispersion of the polarizabilities (σ_corr as the descriptor, the
    hydrogen-bond classes of the C++ program, Flory–Huggins); kept for the comparison with the C++ program in tests.
§4 SPECIFICATION
    Surface(name, method, energy (Eh, with the corrected dielectric energy), area (Å²), volume (Å³), numbers (Z),
    atoms (n,3 Å), positions (m,3 Å), areas (m Å²), charges (m e), owners (m)); Model (frozen dataclass); Job.
§7 TESTS tests/spectrum/test_cosmors.py — the numbers of the C++ program (tests/data/cosmors).
§8 ERROR ANALYSIS
    Against ORCA 6.1.1 with its own openCOSMORS on its own files (2026-12-05; acetic and formic acid, acetate, formate,
    phenol, hexane): within 0.0002 kcal/mol. The model itself: about 0.5 kcal/mol for neutral molecules (24a), several
    kcal/mol for ions.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

BOHR = 0.52917721092  # Å (the value of the openCOSMO-RS programs)
HARTREE_KJ = 2625.499639479
KCAL = 4.184
R = 8.314462618  # J/(mol K)
P0 = 101325.0
GRID_MIN, GRID_STEP, GRID_N = -0.15, 0.001, 301
CPP_DONORS = frozenset((1, 3, 4, 11, 12, 13, 19, 20, 24, 26, 27, 29, 30, 37, 38, 48, 55, 56))


@dataclass(frozen=True)
class Model:
    name: str
    a_eff: float  # Å²
    alpha: float  # J/mol Å² e²
    c_hb: float
    sigma_hb: float  # e/Å²
    c_hb_t: float = 1.5
    r_av: float = 0.5
    r_av_corr: float = 1.0
    f_corr: float = 2.4
    descriptor: str = 'orth'  # 'orth' (σ⊥ on the grid) or 'corr' (σ_corr on the grid)
    differentiate_hydrogens: bool = True
    hb: str = 'any'  # 'any' | 'classic' | 'cpp'
    z: float = 10.0
    a_std: float = 47.999
    tau: dict = field(default_factory=dict)  # kcal/mol Å² by Z
    eta: float = 0.0
    omega_ring: float = 0.0

    def donor(self, z):
        if self.hb == 'any':
            return True
        if self.hb == 'classic':
            return z == 1 or z > 100
        return z in CPP_DONORS or z > 100

    def acceptor(self, z):
        if self.hb == 'any':
            return True
        if self.hb == 'classic':
            return z in (6, 7, 8, 9, 15, 16, 17, 35, 53)
        return not (z in CPP_DONORS or z > 100)


TAU_24A = {1: 0.02933803, 6: 0.02287904, 7: 0.0007007681, 8: 0.003545052, 9: 0.005608829, 14: 0.004215503,
           15: 0.003607977, 16: 0.034987, 17: 0.03414282, 35: 0.04085111}
ORCA_24A = Model('24a', 5.925, 5950e3 * math.exp(0.202), 36700e3 * math.exp(0.166), 0.009611, descriptor='corr',
                 hb='cpp', a_std=41.624, tau={**TAU_24A, 53: 0.213}, eta=-4.448, omega_ring=0.263)
DEFAULT_ORCA = Model('default_orca', 6.226, 7.579075e6, 2.7488747e7, 7.686e-3, hb='classic')
MODEL_25A_NO_POLARIZABILITY = Model('25a', 4.90825, 7.876e6, 4.9318e7, 9.953e-3, descriptor='corr',
                                    differentiate_hydrogens=False, hb='cpp', z=0.0, a_std=1.0, tau=TAU_24A,
                                    eta=-4.448499, omega_ring=0.2630251)


@dataclass(frozen=True)
class Surface:
    name: str
    method: str
    energy: float
    area: float
    volume: float
    numbers: tuple
    atoms: np.ndarray
    positions: np.ndarray
    areas: np.ndarray
    charges: np.ndarray
    owners: np.ndarray


_FLOAT = r'([-+0-9.eE]+)'


def read(path):
    path = Path(path)
    if path.suffix == '.gz':
        import gzip

        text = gzip.decompress(path.read_bytes()).decode('utf-8', errors='replace')
    else:
        text = path.read_text(encoding='utf-8', errors='replace')
    lines = text.splitlines()
    head = lines[0].split(':', 1)
    name, method = head[0].strip(), (head[1].strip() if len(head) > 1 else '')

    def number(pattern):
        found = re.search(pattern, text)
        if not found:
            raise ValueError(f'в файле {Path(path).name} нет: {pattern}')
        return float(found.group(1))

    energy = number(r'FINAL SINGLE POINT ENERGY\s+' + _FLOAT)
    area = number(_FLOAT + r'\s+#\s*Area') * BOHR ** 2
    volume = number(_FLOAT + r'\s+#\s*Volume') * BOHR ** 3
    dielectric = number(_FLOAT + r'\s+#\s*CPCM dielectric energy')
    from azimuth.core_bases import Z

    k = lines.index('#XYZ_FILE') + 1
    count = int(lines[k].split()[0])
    numbers, atoms = [], []
    for line in lines[k + 2:k + 2 + count]:
        words = line.split()
        numbers.append(Z[words[0].title()])
        atoms.append([float(w) for w in words[1:4]])
    k = next(i for i, line in enumerate(lines) if 'SURFACE POINTS (A.U.)' in line) + 3
    rows = []
    while k < len(lines) and lines[k].strip() and not lines[k].startswith('#'):
        rows.append([float(w) for w in lines[k].split()])
        k += 1
    data = np.array(rows)
    charges = data[:, 5]
    for marker in ('#COSMO_corrected', '#CPCM_corrected'):
        if marker in lines:
            k = lines.index(marker)
            corrected = float(re.search(r'Corrected dielectric energy\s*=\s*' + _FLOAT, lines[k + 1]).group(1))
            energy = energy - dielectric + corrected
            start = next(i for i in range(k, len(lines)) if 'corrected charges' in lines[i]) + 1
            charges = np.array([float(lines[i]) for i in range(start, start + len(rows))])
            break
    return Surface(name, method, energy, area, volume, tuple(numbers), np.array(atoms), data[:, :3] * BOHR,
                   data[:, 3] * BOHR ** 2, charges, data[:, -1].astype(int))


def averaged(radius, positions, areas, sigma):
    r2 = areas / math.pi
    inverse = 1.0 / (r2 + radius ** 2)
    d2 = ((positions[:, None, :] - positions[None, :, :]) ** 2).sum(axis=2)
    weight = radius ** 2 * inverse * np.exp(-d2 * inverse)  # [ν, μ] with μ's radius
    return (weight * (sigma * r2)).sum(axis=1) / (weight * r2).sum(axis=1)


def labels(surface, model):
    """The element of each atom; a hydrogen as 100 + Z of its nearest atom that is not hydrogen (H₂: its partner)."""
    numbers = np.array(surface.numbers)
    if not model.differentiate_hydrogens:
        return numbers
    out = numbers.copy()
    d2 = ((surface.atoms[:, None, :] - surface.atoms[None, :, :]) ** 2).sum(axis=2)
    np.fill_diagonal(d2, np.inf)
    for i, z in enumerate(numbers):
        if z != 1:
            continue
        row = d2[i].copy()
        if len(numbers) != 2:
            row[numbers == 1] = np.inf
        out[i] = 100 + numbers[int(np.argmin(row))]
    return out


def descriptors(surface, model):
    """σ, the second descriptor (σ⊥ or σ_corr) and the element label of every segment."""
    raw = surface.charges / surface.areas
    sigma = averaged(model.r_av, surface.positions, surface.areas, raw)
    corr = averaged(model.r_av_corr, surface.positions, surface.areas, raw)
    second = corr - 0.816 * sigma if model.descriptor == 'orth' else corr
    return sigma, second, labels(surface, model)[surface.owners]


def _split(value):
    position = (value - GRID_MIN) / GRID_STEP
    left = int(math.floor(position + 1e-12))
    if left < 0 or left >= GRID_N - 1:
        raise ValueError(f'σ = {value:.4f} e/Å² вне сетки ±0,15')
    fraction = position - left  # the share of the right point
    return ((left, 1.0 - fraction), (left + 1, fraction))


def segments(surface, model):
    """{(i_σ, i_2, donor, acceptor): area} — the segment types of a molecule."""
    sigma, second, elements = descriptors(surface, model)
    types = {}
    for s, t, z, a in zip(sigma, second, elements, surface.areas):
        donor = bool(s < 0 and model.donor(int(z)))
        acceptor = bool(s >= 0 and model.acceptor(int(z)))
        for i, wi in _split(s):
            for j, wj in _split(t):
                key = (i, j, donor, acceptor)
                types[key] = types.get(key, 0.0) + a * wi * wj
    return types


def energies(keys, model, temperature):
    """E_mf + E_hb of every pair of segment types, J/mol."""
    grid = GRID_MIN + GRID_STEP * np.arange(GRID_N)
    sigma = grid[[k[0] for k in keys]]
    second = grid[[k[1] for k in keys]]
    orth = second if model.descriptor == 'orth' else second - 0.816 * sigma
    pair = sigma[:, None] + sigma[None, :]
    misfit = model.alpha * model.a_eff / 2 * pair * (pair + model.f_corr * (orth[:, None] + orth[None, :]))
    donor = np.array([k[2] for k in keys]) * np.minimum(0.0, sigma + model.sigma_hb)
    acceptor = np.array([k[3] for k in keys]) * np.maximum(0.0, sigma - model.sigma_hb)
    product = donor[:, None] * acceptor[None, :]
    factor = 1.0 - model.c_hb_t + model.c_hb_t * 298.15 / temperature
    c_hb = model.c_hb * factor if factor > 0 else 0.0
    return misfit + c_hb * model.a_eff * (product + product.T)


def cosmospace(fractions, tau, tolerance=1e-6, limit=2000):
    gamma = np.ones(len(fractions))
    for _ in range(limit):
        new = 1.0 / ((fractions * gamma) @ tau.T)
        if np.all(np.abs(new - gamma) / gamma < tolerance):
            return new
        gamma = gamma + 0.7 * (new - gamma)
    raise ValueError('COSMOSPACE не сошёлся')


def activity(surfaces, x, temperature=298.15, model=ORCA_24A):
    """(ln γ residual, ln γ combinatorial) of every molecule in the mixture x, the conductor as the reference."""
    x = np.asarray(x, dtype=float)
    by_molecule = [segments(s, model) for s in surfaces]
    keys = sorted({k for types in by_molecule for k in types})
    index = {k: n for n, k in enumerate(keys)}
    a = np.zeros((len(surfaces), len(keys)))
    for i, types in enumerate(by_molecule):
        for k, area in types.items():
            a[i, index[k]] = area
    totals = x @ a
    tau = np.exp(-energies(keys, model, temperature) / (R * temperature))
    gamma = cosmospace(totals / totals.sum(), tau)
    residual = (a / model.a_eff) @ np.log(gamma)
    area = np.array([s.area for s in surfaces])
    volume = np.array([s.volume for s in surfaces])
    phi = volume / (x @ volume)
    theta = area / (x @ area)
    ratio = phi / theta
    combinatorial = np.log(phi) + 1 - phi - model.z / 2 * area / model.a_std * (np.log(ratio) + 1 - ratio)
    return residual, combinatorial


def molar_volume(surface, model):
    """The QSPR of the C++ program of TUHH for the molar volume at 25 °C, cm³/mol (BP86/def2-TZVPD only)."""
    numbers = np.array(surface.numbers)
    if len(numbers) == 3 and (numbers == 1).sum() == 2 and (numbers == 8).sum() == 1:
        return 18.06863632
    sigma = descriptors(surface, model)[0]
    second = (sigma ** 2 * surface.areas).sum() * 1e4
    fourth = (sigma ** 4 * surface.areas).sum() * 1e8
    return (0.9430785419976806 * len(numbers) + 0.6977322963011842 * surface.area - 0.3161763939689293 * second
            + 0.032441059832647084 * fourth + 8.113026329415828 * (numbers == 14).sum() - 0.07066832029215675)


def solvation(solutes, solvent, e_gas, rings, temperature=298.15, model=ORCA_24A):
    """ΔG_solv (kcal/mol, 1 M → 1 M) of each solute at infinite dilution in the pure solvent."""
    surfaces = list(solutes) + [solvent]
    x = np.zeros(len(surfaces))
    x[-1] = 1.0
    residual, combinatorial = activity(surfaces, x, temperature, model)
    rt = R * temperature / 1000 / KCAL
    volume = molar_volume(solvent, model) / 1e6
    reference = rt * math.log(R * temperature / P0 / volume)
    out = []
    for k, (surface, energy, ring) in enumerate(zip(solutes, e_gas, rings)):
        elements = labels(surface, model)[surface.owners]
        dispersion = 0.0
        for z in np.unique(elements):
            element = 1 if z > 100 else int(z)
            if element not in model.tau:
                raise ValueError(f'для элемента Z = {element} нет параметра τ COSMO-RS')
            dispersion += abs(model.tau[element]) * surface.areas[elements == z].sum()
        dielectric = (surface.energy - energy) * HARTREE_KJ / KCAL
        out.append(dielectric + rt * (residual[k] + combinatorial[k]) - dispersion - model.omega_ring * ring
                   - reference - model.eta)
    return out


@dataclass(frozen=True)
class Job:
    folder: Path
    solute: Path
    solvent: Path
    e_gas: float
    rings: int
    temperature: float
    model: Model


def model_of(data):
    """ORCA's numbers of the job over 24a (ORCA writes α and c_hb as the ln of their ratio to 5950 and 36700)."""
    tau = {int(k): float(v) for k, v in data.get('dGsolv_tau', {}).items()} or ORCA_24A.tau
    return replace(ORCA_24A, a_eff=data.get('Aeff', ORCA_24A.a_eff),
                   alpha=5950e3 * math.exp(data['ln_alpha']) if 'ln_alpha' in data else ORCA_24A.alpha,
                   c_hb=36700e3 * math.exp(data['ln_CHB']) if 'ln_CHB' in data else ORCA_24A.c_hb,
                   c_hb_t=data.get('CHBT', 1.5), sigma_hb=data.get('SigmaHB', ORCA_24A.sigma_hb),
                   r_av=data.get('Rav', 0.5), f_corr=data.get('fCorr', 2.4), r_av_corr=data.get('RavCorr', 1.0),
                   a_std=data.get('comb_SG_A_std', ORCA_24A.a_std), z=data.get('comb_SG_z_coord', 10.0),
                   eta=data.get('dGsolv_eta', ORCA_24A.eta), omega_ring=data.get('dGsolv_omega_ring', 0.263), tau=tau)


def job(path):
    path = Path(path)
    data = json.loads(path.read_text(encoding='utf-8'))
    files = [path.parent / p for p in data['componentPaths']]
    calculation = data['calculations'][0]
    x = calculation['concentrations'][0]
    k = x.index(0.0)
    return Job(path.parent, files[k], files[x.index(1.0)], data['dGsolv_E_gas'][k],
               int(data.get('dGsolv_numberOfAtomsInRing', [0, 0])[k]), float(calculation['temperatures'][0]),
               model_of(data))


def solvation_of_job(found):
    return solvation([read(found.solute)], read(found.solvent), [found.e_gas], [found.rings], found.temperature,
                     found.model)[0]


def find_job(folder, stem=None):
    """<stem>.json of a COSMORS run of ORCA in the folder (the one with componentPaths), or None."""
    folder = Path(folder)
    names = [folder / f'{stem}.json'] if stem else sorted(folder.glob('*.json'))
    for p in names:
        try:
            if p.is_file() and 'componentPaths' in json.loads(p.read_text(encoding='utf-8')):
                return p
        except (ValueError, OSError):
            continue
    return None


SOLVENT_DATA = Path(__file__).resolve().parent / 'data' / 'cosmors'
SOLVENTS = ('water', 'octanol')  # the surfaces kept here: ORCA 6.0.1 «! COSMORS(water)» and «! COSMORS(octanol)»


def solvent_surface(name):
    """The surface of a solvent kept with the program (SOLVENT_DATA/<name>.orcacosmo.gz)."""
    if name not in SOLVENTS:
        raise ValueError(f'нет поверхности растворителя «{name}»')
    return read(SOLVENT_DATA / f'{name}.orcacosmo.gz')


def solvation_in(found, solvent, temperature=None):
    """ΔG of solvation (kcal/mol) of the solute of a job in another solvent: the surface of the solute is that of the
    conductor and does not depend on the solvent (§1), so one run of ORCA serves every solvent kept here."""
    surface = solvent if isinstance(solvent, Surface) else solvent_surface(solvent)
    return solvation([read(found.solute)], surface, [found.e_gas], [found.rings], temperature or found.temperature,
                     found.model)[0]


def log_p(found):
    """(logP of octanol/water, ΔG in water, ΔG in octanol): logP = (ΔG_water − ΔG_octanol) / (RT ln 10) — the
    partition between water and dry 1-octanol, both 1 mol/L (§1)."""
    water, octanol = solvation_in(found, 'water'), solvation_in(found, 'octanol')
    rt = R * found.temperature / 1000 / KCAL
    return (water - octanol) / (rt * math.log(10)), water, octanol


def orca_value(text):
    """ΔG_solv printed by ORCA's own openCOSMORS (kcal/mol), or None: ORCA 6.1.1 for Linux, «Free energy of solvation
    (dGsolv)  :  -0.011786820690 Eh  -7.396343 kcal/mol» (tests/data/cosmors/acoh_orca611.out.gz)."""
    found = re.findall(r'Free energy of solvation[^\n]*?' + _FLOAT + r'\s*kcal', text or '', re.I)
    return float(found[-1]) if found else None
