"""Read a single ORCA output. Missing evidence is kept distinct from success."""

import re
from math import isfinite
from azimuth.core import read_xyz
from azimuth.i18n import tr
from modules.spectrum.readers.orca_properties import read_properties
from modules.spectrum.readers.orca_scan import read_scan
from modules.spectrum.readers.orca_spectra import read_absorption, read_couplings, read_hyperfine, read_shieldings
# the general model of a result lives in results.py; re-exported here for the old imports
from modules.spectrum.readers.results import MAX_BYTES, NUMBER, OptimizationStep, Output, number, too_large  # noqa: F401


def optimization_steps(text):
    """Pair only explicit cycles; never zip independent energy/coordinate lists."""
    headers = list(re.finditer(r'GEOMETRY OPTIMIZATION CYCLE\s+(\d+)', text))
    steps = []
    signature = None
    for i, header in enumerate(headers):
        block = text[header.end() : headers[i + 1].start() if i + 1 < len(headers) else len(text)]
        # Relaxation and frequency calculations may print other geometries/energies.
        block = re.split(
            r'ORCA GEOMETRY RELAXATION STEP|THE OPTIMIZATION HAS CONVERGED|VIBRATIONAL FREQUENCIES|FINAL ENERGY EVALUATION|NUMERICAL FREQUENCIES',
            block,
        )[0]
        coords = re.search(r'CARTESIAN COORDINATES\s*\(ANGSTROE?M\)', block)
        geometry = None
        if coords:
            rows = []
            for line in block[coords.end() :].splitlines():
                if not rows and (not line.strip() or set(line.strip()) == {'-'}):
                    continue
                if not line.strip():
                    break
                if not re.fullmatch(r'\s*[A-Z][a-z]?\s+' + NUMBER + r'\s+' + NUMBER + r'\s+' + NUMBER + r'\s*', line):
                    rows = []  # A truncated or unsupported coordinate block is not a molecule.
                    break
                f = line.split()
                rows.append(' '.join([f[0], *(str(number(v)) for v in f[1:])]))
            if rows:
                try:
                    geometry = read_xyz(tr(f'{len(rows)}\nЦикл {header[1]} ORCA\n') + '\n'.join(rows))
                except ValueError:
                    pass
        values = final_energies(block)
        energy = number(values[0]) if len(values) == 1 else None
        gradient = _cycle_gradient(block, len(geometry.atoms) if geometry else 0)
        if energy is not None and not isfinite(energy):
            energy = None
        if geometry:
            current = tuple(a.symbol for a in geometry.atoms)
            if signature is None:
                signature = current
            elif current != signature:
                geometry = None
        steps.append(OptimizationStep(int(header[1]), energy, geometry, gradient if geometry else None))
    return tuple(steps)


def _cycle_gradient(block, count):
    """The last «CARTESIAN GRADIENT» block of a cycle (rows «n El : gx gy gz»), or None if it does not have
    one row per atom."""
    found = list(re.finditer(r'CARTESIAN GRADIENT\s*\n-+\s*\n', block))
    if not found or not count:
        return None
    rows = []
    for line in block[found[-1].end():].splitlines():
        m = re.fullmatch(r'\s*\d+\s+[A-Za-z]+\s*:\s*(' + NUMBER + r')\s+(' + NUMBER + r')\s+(' + NUMBER + r')\s*', line)
        if m:
            rows.append(tuple(number(v) for v in m.groups()))
        elif rows or line.strip():
            break
    return tuple(rows) if len(rows) == count and all(isfinite(c) for r in rows for c in r) else None


def input_geometry(text):
    """The geometry of the input file echoed at the top of an ORCA output.

    ORCA prints the input as lines '| n> ...'; the block '* xyz charge mult' ... '*' gives the
    starting coordinates in angstrom. Other forms (xyzfile, internal coordinates, Bohr units) give None.
    """
    lines = [m[1] for m in re.finditer(r'^\|\s*\d+>\s?(.*)$', text, re.M)]
    rows, inside = [], False
    for line in lines:
        bare = line.split('#')[0].strip()
        if not inside:
            if re.match(r'^\*\s*xyz\s+[+-]?\d+\s+\d+\s*$', bare, re.I):
                inside = True
            elif re.match(r'^!.*\bbohrs?\b', bare, re.I):
                return None
            continue
        if bare == '*':
            break
        fields = bare.split()
        if (
            len(fields) >= 4
            and re.fullmatch(r'[A-Z][a-z]?', fields[0])
            and all(re.fullmatch(NUMBER, f) for f in fields[1:4])
        ):
            rows.append(' '.join([fields[0], *(str(number(v)) for v in fields[1:4])]))
        elif bare:
            return None  # dummy atoms, ghost atoms, extra columns: not a plain geometry
    if not inside or not rows:
        return None
    try:
        return read_xyz(tr(f'{len(rows)}\nВходной файл ORCA\n') + '\n'.join(rows))
    except ValueError:
        return None


def read_cbs(text):
    """The block «Extrapolation of energy» of an ORCA Extrapolate job: (scheme, SCF, correlation, total) or None."""
    found = re.search(
        r'Extrapolated CBS SCF energy\s+\((\d/\d)\)\s*:\s*(' + NUMBER + r').*?'
        r'Extrapolated CBS Correlation energy\s+\(\d/\d\)\s*:\s*(' + NUMBER + r').*?'
        r'Extrapolated CBS Total energy\s+\(\d/\d\)\s*:\s*(' + NUMBER + ')', text, re.S)
    return (found[1], number(found[2]), number(found[3]), number(found[4])) if found else None


def read_spin_squared(text):
    """The last «UHF SPIN CONTAMINATION» block of an open shell: (⟨S²⟩, S(S+1) of the pure state) or None
    (tests/data/orca_open_shell, ORCA 6.0.1: «Expectation value of <S**2>     :     2.005309» and «Ideal value
    S*(S+1) for S=1.0   :     2.000000»). After an optimization the block of the final geometry is the last one."""
    found = re.findall(r'Expectation value of <S\*\*2>\s*:\s*(' + NUMBER + r')\s*\n\s*Ideal value S\*\(S\+1\)'
                       r' for S=\s*' + NUMBER + r'\s*:\s*(' + NUMBER + ')', text)
    if not found:
        return None
    value, ideal = number(found[-1][0]), number(found[-1][1])
    return (value, ideal) if isfinite(value) and isfinite(ideal) else None


def read_polarizability(text):
    """The last «STATIC POLARIZABILITY TENSOR (Dipole/Dipole)» of ORCA (%elprop Polar 1): (the Cartesian tensor as
    three rows, its principal values in increasing order, the isotropic mean) in atomic units (bohr³), or None
    (tests/data/orca_polar, ORCA 6.0.1: water B3LYP/def2-SVP — 3.1199, 7.1817, 5.3224, mean 5.20800)."""
    blocks = re.split(r'STATIC POLARIZABILITY TENSOR \(Dipole/Dipole\)', text)[1:]
    for block in reversed(blocks):
        raw = re.search(r'raw cartesian tensor[^\n]*\n((?:\s*(?:' + NUMBER + r'\s+){2}' + NUMBER + r'\s*\n){3})', block)
        diagonal = re.search(r'diagonalized tensor:\s*\n\s*(' + NUMBER + r')\s+(' + NUMBER + r')\s+(' + NUMBER + ')', block)
        mean = re.search(r'Isotropic polarizability\s*:\s*(' + NUMBER + ')', block)
        if not (raw and mean):
            continue
        tensor = tuple(tuple(number(v) for v in row.split()) for row in raw[1].strip().splitlines())
        principal = tuple(sorted(number(v) for v in diagonal.groups())) if diagonal else ()
        values = [v for row in tensor for v in row] + list(principal) + [number(mean[1])]
        if len(tensor) == 3 and all(len(r) == 3 for r in tensor) and all(isfinite(v) for v in values):
            return tensor, principal, number(mean[1])
    return None


def read_cas(text):
    """CASSCF and NEVPT2 of ORCA (tests/data/orca_casscf, ORCA 6.0.1): (the occupation numbers of the active natural
    orbitals at the last CASSCF iteration — «N(occ)=  1.91171 0.08829», E(CASSCF) of «Final CASSCF energy», the NEVPT2
    correction of «Total Energy Correction : dE = …» or None) in hartree, or None without CASSCF."""
    final = re.findall(r'Final CASSCF energy\s*:\s*(' + NUMBER + r')\s*Eh', text)
    if not final:
        return None
    occupations = re.findall(r'^\s*N\(occ\)=((?:\s+' + NUMBER + r')+)\s*$', text, re.M)
    correction = re.findall(r'Total Energy Correction\s*:\s*dE\s*=\s*(' + NUMBER + ')', text)
    values = tuple(number(v) for v in occupations[-1].split()) if occupations else ()
    return values, number(final[-1]), number(correction[-1]) if correction else None


def read_broken_symmetry(text):
    """«BROKEN SYMMETRY MAGNETIC COUPLING ANALYSIS» of ORCA (%scf BrokenSym; tests/data/orca_casscf, twisted ethylene
    B3LYP): {'e_hs', 'e_bs' (hartree), 's2_hs', 's2_bs', 'j1', 'j2', 'j3' (cm⁻¹, H = −2J·SA·SB; J(3) — Yamaguchi)} or
    None."""
    block = text.rsplit('BROKEN SYMMETRY MAGNETIC COUPLING ANALYSIS', 1)
    if len(block) < 2:
        return None
    found = {}
    for key, pattern in (('s2_hs', r'<S\*\*2>\(High-Spin\)\s*='), ('s2_bs', r'<S\*\*2>\(BrokenSym\)\s*='),
                         ('e_hs', r'E\(High-Spin\)\s*='), ('e_bs', r'E\(BrokenSym\)\s*='),
                         ('j1', r'J\(1\)\s*='), ('j2', r'J\(2\)\s*='), ('j3', r'J\(3\)\s*=')):
        match = re.search(pattern + r'\s*(' + NUMBER + ')', block[1])
        if not match or not isfinite(number(match[1])):
            return None
        found[key] = number(match[1])
    return found


def final_energies(text):
    """The «FINAL SINGLE POINT ENERGY» values; of a QM/QM2 run (ONIOM) those of the whole system — «FINAL SINGLE POINT
    ENERGY (QM/QM2)», not the plain line before it, which is the high level alone (ORCA 6.0.1, NH₄⁺·H₂O with NH₄⁺ by
    B3LYP and the water by HF-3c: −56.8317 and −132.3610, tests/data/orca_qmqm2)."""
    if 'FINAL SINGLE POINT ENERGY (QM/QM2)' in text:
        return re.findall(r'FINAL SINGLE POINT ENERGY \(QM/QM2\)\s+(' + NUMBER + ')', text)
    return re.findall(r'FINAL SINGLE POINT ENERGY\s+(' + NUMBER + ')', text)


def read_cosmors(text):
    """The run of «! COSMORS(solvent)» (ORCA 6): the solvent, the BP86/def2-TZVPD energies of its three single points
    (hartree), ORCA's own ΔG if it printed one and whether the program openCOSMORS was missing (the build of ORCA 6.0.1
    for macOS: «ORCA finished by error termination in OpenCOSMO-RS», «openCOSMORS: No such file or directory»)."""
    if 'OPENCOSMO-RS CALCULATION' not in text:
        return None
    from modules.spectrum.analysis import cosmors

    def energy(label):
        found = re.findall(r'FINAL SINGLE POINT ENERGY \(' + label + r'\)\s+(' + NUMBER + ')', text)
        return number(found[-1]) if found else None

    solvent = re.findall(r'COSMORS\(([^)]*)\)', text, re.I)
    return {'solvent': solvent[0].strip() if solvent else '', 'gas': energy('Solute-gas-phase'),
            'cpcm': energy('Solute-CPCM'), 'solvent_cpcm': energy('Solvent-CPCM'), 'orca': cosmors.orca_value(text),
            'missing': 'error termination in OpenCOSMO-RS' in text}


def last_stage(text):
    """The output of the two jobs of core_orca.orca_two_stage (0.386.0: the SCF in a small basis, then the calculation
    from its orbitals) as that of the calculation alone: the head of the file and the part of the second job. Known by
    the name of the files of the first stage in the input ORCA echoes; any other output is returned as it is."""
    if '%base "pre-basis"' not in text[:200_000]:
        return text
    marks = [m.start() for m in re.finditer(r'^.*\$+\s*JOB NUMBER\s+\d+\s*\$+.*$', text, re.M)]
    if len(marks) != 2:
        return text  # the second job has not begun (or more jobs than the two stages): as it is
    return text[:marks[0]] + text[marks[1]:]


def read_output(text):
    if len(text) > MAX_BYTES:
        raise too_large()
    text = last_stage(text)
    if text.count('ORCA TERMINATED NORMALLY') > 1 or len(re.findall(r'JOB NUMBER\s+\d+', text)) > 1:
        raise ValueError(tr('Обнаружено несколько заданий. Откройте выходной файл одного задания.'))
    energies = tuple(number(v) for v in final_energies(text))
    if not energies:  # the total energies of the SCF of each geometry
        energies = tuple(number(v) for v in re.findall(r'^Total Energy\s*:\s*(' + NUMBER + r')\s*Eh', text, re.M))
    # after TD-DFT the «FINAL SINGLE POINT ENERGY» is E(tot) of the root
    # followed (ground + excitation, -76.0408 for water instead of -76.3210); for a single point the energy of the
    # result is the ground state E(SCF) — the excited one is kept apart. An excited-state optimization keeps E(tot).
    excited = None
    totals = re.findall(r'E\(SCF\)\s*=\s*(' + NUMBER + r')\s*Eh\s*\n\s*DE\(CIS\)\s*=\s*' + NUMBER
                        + r'\s*Eh\s*\(Root\s+(\d+)\)\s*\n[\s-]*\n\s*E\(tot\)\s*=\s*(' + NUMBER + ')', text)
    if totals and energies and 'GEOMETRY OPTIMIZATION' not in text:
        ground, root, total = totals[-1]
        if abs(number(total) - energies[-1]) < 1e-6:
            energies = energies[:-1] + (number(ground),)
            excited = (int(root), number(total))
    frequency_blocks = text.split('VIBRATIONAL FREQUENCIES')
    frequencies = []
    if len(frequency_blocks) > 1:
        block = frequency_blocks[-1]
        started = False
        for line in block.splitlines():
            match = re.match(r'\s*(\d+)\s*:\s*(' + NUMBER + r')\s+cm(?:\*\*|\^)?-1', line)
            if match:
                frequencies.append((int(match[1]), number(match[2])))
                started = True
            elif started and line.strip():
                break
    geometry = None
    blocks = re.split(r'CARTESIAN COORDINATES\s*\(ANGSTROE?M\)', text)[1:]
    if 'OPENCOSMO-RS CALCULATION' in text:  # «! COSMORS»: the solute first, then the solvent (water) — the solute's
        blocks = blocks[:1]
    for block in blocks:
        atoms = []
        for line in block.splitlines():
            if re.fullmatch(r'\s*[A-Z][a-z]?\s+' + NUMBER + r'\s+' + NUMBER + r'\s+' + NUMBER + r'\s*', line):
                fields = line.split()
                atoms.append(' '.join([fields[0], *(str(number(v)) for v in fields[1:])]))
            elif atoms:
                break
        if atoms:
            try:
                geometry = read_xyz(tr(f'{len(atoms)}\nИз выходного файла ORCA\n') + '\n'.join(atoms))
            except ValueError:
                geometry = None
    if not energies and not frequencies and geometry is None and 'ORCA' not in text:
        raise ValueError(tr('Не найдены узнаваемые разделы выходного файла ORCA.'))
    from modules.spectrum.readers.vibration_data import read_vibrations

    vibration_geometry, modes = read_vibrations(text, frequencies)
    errors = re.findall(r'^\s*ORCA finished by error termination in ([A-Za-z][A-Za-z0-9_-]*)\s*$', text, re.M)
    return Output(
        'ORCA TERMINATED NORMALLY' in text,
        'THE OPTIMIZATION HAS CONVERGED' in text,
        bool(
            re.search(
                r'SCF (?:NOT CONVERGED|DID NOT CONVERGE)|SCF CONVERGENCE FAILURE|SCF has not converged', text, re.I
            )
        ),
        energies,
        tuple(frequencies),
        geometry,
        'QCC-STUDIO-SYNTHETIC-DEMO' in text,
        optimization_steps(text),
        vibration_geometry,
        modes,
        errors[-1] if errors else None,
        bool(re.search(r"^.*Failed to get [^\r\n]+ cpu set\s*$", text, re.M)),
        input_geometry(text),
        read_properties(text),
        read_scan(text),
        read_absorption(text),
        read_shieldings(text),
        excited_energy=excited,
        raman_skipped='Analytical Hessian not available for calculation of RAMAN' in text,  # 0.90.1 (ORCA 6.0.1)
        couplings=read_couplings(text),
        hyperfine=read_hyperfine(text),
        cbs=read_cbs(text),
        spin_squared=read_spin_squared(text),
        polarizability=read_polarizability(text),
        cas=read_cas(text),
        broken_symmetry=read_broken_symmetry(text),
        scf_cycles=int(cycles[-1]) if (cycles := re.findall(r'SCF CONVERGED AFTER\s+(\d+)\s+CYCLES', text)) else None,
        cosmors=read_cosmors(text),
    )
