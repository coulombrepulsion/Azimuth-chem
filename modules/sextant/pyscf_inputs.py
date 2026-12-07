"""The input of PySCF — a Python script written for the Sextant settings (0.359.0).

§1 PURPOSE
    The owner, 2026-12-07: «Те, что можно поставить, — реализуем внутри программы» — PySCF (Sun et al., J. Chem. Phys.
    153, 024109, 2020; Apache 2.0) is a library of Python with builds for macOS arm64, Linux and Windows on conda-forge.
    Its «input» is a script; the one written here prints, besides the log of PySCF, lines «@@AZIMUTH {json}» that the
    reader of Spectrum (modules/spectrum/readers/pyscf_out.py) takes the result from — the energies of the steps, the
    geometries, the frequencies with their modes and IR intensities, the TD-DFT states, the charges, the dipole — and
    writes the orbitals of the final geometry as <name>.molden (pyscf.tools.molden).
§2 ALGORITHM
    The molecule: gto.M(atom, basis, charge, spin = 2S, unit Å, max_memory = processes × memory per process);
    lib.num_threads(processes). The method: scf.RHF/UHF (HF and the reference of MP2, CCSD(T), CASSCF), dft.RKS/UKS
    with mf.xc (the names of Libxc as PySCF parses them, PYSCF_METHODS of azimuth/core_bases.py), the dispersion as
    mf.disp ('d3bj', 'd3zero', 'd4' — pyscf-dispersion; not on Windows), the solvent as mf.PCM() with C-PCM and the
    dielectric constant of the solvent (EPSILON), conv_tol by Calculation.scf, the grid level 5 for «fine». Correlated
    energies on the SCF: mp.MP2, cc.CCSD + ccsd_t(), mcscf.CASSCF(norb, nelec) (+ mrpt.NEVPT). The tasks:
      «Энергия» — the energy; «Оптимизация» — geomeTRIC (pyscf.geomopt.geometric_solver.optimize) with the callback
      printing every step, the constraints frozen in its constraints file ($freeze xyz / distance / angle /
      dihedral, 1-based), maxsteps = max_cycles; «Частоты и термохимия» and «Оптимизация + частоты» — the analytic
      Hessian of HF/DFT (mf.Hessian()), pyscf.hessian.thermo.harmonic_analysis (frequencies, Cartesian modes); the
      IR intensities by central differences of the dipole along each mode, I = 974.864·|dμ/dQ|² km/mol
      (dμ/dQ in e·amu^−1/2, Q in amu^1/2·bohr; 974.864 = 4.80320² × 42.2561, the factor of (D/Å)²/amu); a step of
      DQ = 0.02 amu^1/2·bohr. «Спектр UV-Vis (TD-DFT)» — tdscf.TDA or TDDFT of the SCF, nstates, the oscillator
      strengths; triplets — a second run with singlet = False.
    The end: «@@AZIMUTH {"kind": "done"}»; an exception — «@@AZIMUTH {"kind": "error", …}» and exit code 1.
§4 SPECIFICATION
    PYSCF_TASKS; EPSILON {solvent: ε}; pyscf_script(molecule, calculation, constraints=(), windows=None) -> str;
    validate(molecule, calculation, constraints=(), windows=None) — ValueError for what is not written here.
§6 NOTES
    Checked on PySCF 2.15.1 (pip, Linux, 2026-12-07): the names of the methods and basis sets, the energy of water.
    ASSUMPTION: the conda-forge build of macOS arm64 behaves as that of Linux (the same version).
§7 TESTS tests/sextant/test_pyscf_inputs.py; the reader: tests/spectrum/test_pyscf_out.py.
"""

import os

from azimuth.core import FREQ_TASK, TDDFT_TASK, file_base, program_names, task_keywords
from azimuth.i18n import tr

PYSCF_TASKS = ('Энергия', 'Оптимизация', 'Оптимизация + частоты', FREQ_TASK, TDDFT_TASK)
CORRELATED = ('MP2', 'CCSD(T)', 'CASSCF', 'NEVPT2')
# the static dielectric constants of the CRC Handbook (20–25 °C), as for MOPAC (inputs.MOPAC_EPS) — C-PCM needs ε only
EPSILON = {'water': 78.36, 'methanol': 32.6, 'ethanol': 24.6, 'acetonitrile': 35.7, 'dmso': 46.7, 'acetone': 20.7,
           'chloroform': 4.81, 'dichloromethane': 8.93, 'thf': 7.58, 'toluene': 2.38, 'benzene': 2.27,
           'hexane': 1.89}
CONV_TOL = {'normal': 1e-8, 'tight': 1e-9, 'verytight': 1e-11}
DISPERSION = {'D3BJ': 'd3bj', 'D3ZERO': 'd3zero', 'D4': 'd4'}
IR_FACTOR = 974.864  # km/mol per (e·amu^-1/2)²
STEP_Q = 0.02  # amu^1/2·bohr


def validate(molecule, calculation, constraints=(), windows=None):
    c = calculation
    windows = os.name == 'nt' if windows is None else windows
    c.validate(molecule)
    if c.task not in PYSCF_TASKS:
        raise ValueError(tr('Эту задачу для PySCF Секстант пока не пишет — выберите ORCA.'))
    program_names('pyscf', c)  # the method and the basis of its tables
    if c.method in CORRELATED and c.task != 'Энергия' and not (c.method == 'MP2' and 'Freq' not in task_keywords(c)):
        raise ValueError(tr('С этим методом PySCF здесь считает только энергию (у MP2 — ещё оптимизацию): геометрию '
                            'найдите DFT.'))
    if c.method in CORRELATED and c.task == TDDFT_TASK:
        raise ValueError(tr('TD-DFT — для HF и функционалов DFT.'))
    if c.solvent and c.solvent not in EPSILON:
        raise ValueError(tr('Для PySCF здесь есть растворители: вода, метанол, этанол, ацетонитрил, ДМСО, ацетон, '
                            'хлороформ, дихлорметан, ТГФ, толуол, бензол, гексан.'))
    if c.solvent and getattr(c, 'solvent_model', 'cpcm') != 'cpcm':
        raise ValueError(tr('В PySCF здесь растворитель — только C-PCM.'))
    if c.dispersion and windows:
        raise ValueError(tr('Дисперсии для PySCF на Windows нет (нет сборки pyscf-dispersion) — уберите её или '
                            'считайте на macOS, Linux или сервере.'))
    if c.dispersion and c.method in ('HF',) + CORRELATED:
        raise ValueError(tr('Дисперсионная поправка — к функционалу DFT.'))
    if getattr(c, 'relativistic', ''):
        raise ValueError(tr('Релятивистские поправки здесь пишутся для ORCA, не для PySCF.'))
    if getattr(c, 'element_basis', ''):
        raise ValueError(tr('Свои базисы элементов здесь пишутся для ORCA и Psi4, не для PySCF.'))
    if getattr(c, 'isotopes', ''):
        raise ValueError(tr('Изотопы здесь пишутся для ORCA и Psi4, не для PySCF.'))
    if c.extra.strip():
        raise ValueError(tr('Свои ключевые слова к PySCF не добавляются: это скрипт Python — правьте его прямо в '
                            'окне входного файла.'))
    if getattr(c, 'ts', False):
        raise ValueError(tr('Переходное состояние PySCF здесь не ищет — выберите ORCA.'))
    if constraints and 'Opt' not in task_keywords(c):
        return
    for kind, atoms in constraints:
        if kind not in ('C', 'B', 'A', 'D'):
            raise ValueError(tr('Ограничение этого вида PySCF (geomeTRIC) не понимает.'))


def _constraints(constraints):
    """The constraints file of geomeTRIC: «$freeze» and one row per constraint, atoms from 1."""
    names = {'C': 'xyz', 'B': 'distance', 'A': 'angle', 'D': 'dihedral'}
    rows = [f'{names[kind]} ' + ' '.join(str(a + 1) for a in atoms) for kind, atoms in constraints]
    return '$freeze\n' + '\n'.join(rows) + '\n' if rows else ''


def pyscf_script(molecule, calculation, constraints=(), windows=None):
    c = calculation
    validate(molecule, c, constraints, windows)
    xc, basis = program_names('pyscf', c)
    keywords = task_keywords(c)
    optimize = 'Opt' in keywords
    frequencies = 'Freq' in keywords
    fixed = _constraints(constraints) if optimize else ''
    atoms = '\n'.join(f'{a.symbol} {a.x:.8f} {a.y:.8f} {a.z:.8f}' for a in molecule.atoms)
    spin = c.multiplicity - 1
    cores = max(1, int(c.cores))
    settings = {
        'method': c.method, 'xc': xc, 'basis': basis, 'charge': c.charge, 'spin': spin, 'cores': cores,
        'memory': cores * int(c.memory_mb), 'conv_tol': CONV_TOL.get(c.scf, 1e-9),
        'grid': 5 if c.grid == 'fine' else 3, 'dispersion': DISPERSION.get(c.dispersion, ''),
        'epsilon': EPSILON.get(c.solvent, 0.0), 'optimize': optimize, 'frequencies': frequencies,
        'max_cycles': int(c.max_cycles) or 300, 'tight': c.opt_conv == 'tight',
        'tddft': c.task == TDDFT_TASK, 'states': int(c.states), 'tda': c.tddft_mode != 'full',
        'triplets': bool(c.triplets), 'cas': (int(c.cas_orbitals), int(c.cas_electrons)),
        'temperature': float(c.temperature), 'base': file_base(molecule, c, 'pyscf'),
    }
    title = f"{file_base(molecule, c, 'pyscf')} · {c.task}"
    return SCRIPT.format(title=title.replace('\n', ' '), settings=repr(settings), atoms=atoms,
                         constraints=repr(fixed))


SCRIPT = '''# Azimuth (Sextant): a PySCF job — {title}
# The log of PySCF goes to the output; the lines «@@AZIMUTH {{json}}» are what Spectrum reads.
import json
import sys
import time

import numpy
import pyscf
from pyscf import gto, lib, scf

SETTINGS = {settings}
ATOMS = """
{atoms}
"""
CONSTRAINTS = {constraints}


def say(kind, **data):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **data)), flush=True)


def geometry(mol):
    xyz = mol.atom_coords(unit='Angstrom')
    return [[mol.atom_symbol(i), *map(float, xyz[i])] for i in range(mol.natm)]


def mean_field(mol):
    s = SETTINGS
    if s['method'] == 'HF' or s['method'] in ('MP2', 'CCSD(T)', 'CASSCF', 'NEVPT2'):
        mf = scf.RHF(mol) if mol.spin == 0 else scf.UHF(mol)
    else:
        from pyscf import dft
        mf = dft.RKS(mol) if mol.spin == 0 else dft.UKS(mol)
        mf.xc = s['xc']
        mf.grids.level = s['grid']
        if s['dispersion']:
            mf.disp = s['dispersion']
    mf.conv_tol = s['conv_tol']
    mf.max_cycle = 200
    if s['epsilon']:
        mf = mf.PCM()
        mf.with_solvent.method = 'C-PCM'
        mf.with_solvent.eps = s['epsilon']
    return mf


def correlated(mf):
    """The energy of the method on the converged SCF (MP2, CCSD(T), CASSCF, NEVPT2); the SCF itself otherwise."""
    s = SETTINGS
    if s['method'] == 'MP2':
        from pyscf import mp
        return mp.MP2(mf).run().e_tot
    if s['method'] == 'CCSD(T)':
        from pyscf import cc
        mycc = cc.CCSD(mf).run()
        return mycc.e_tot + mycc.ccsd_t()
    if s['method'] in ('CASSCF', 'NEVPT2'):
        from pyscf import mcscf
        norb, nelec = s['cas']
        mc = mcscf.CASSCF(mf, norb, nelec).run()
        density = mc.fcisolver.make_rdm1(mc.ci, norb, mc.nelecas)
        occupations = sorted((float(x) for x in numpy.linalg.eigvalsh(density)), reverse=True)
        say('cas', energy=float(mc.e_tot), occupations=occupations)
        if s['method'] == 'NEVPT2':
            from pyscf import mrpt
            return mc.e_tot + mrpt.NEVPT(mc).kernel()
        return mc.e_tot
    return mf.e_tot


def optimize(mol):
    from pyscf.geomopt.geometric_solver import optimize as geometric
    s = SETTINGS
    steps = []

    def callback(envs):
        steps.append(1)
        say('step', cycle=len(steps), energy=float(envs['energy']), atoms=geometry(envs['mol']))

    mf = mean_field(mol)
    method = mf
    if s['method'] == 'MP2':
        from pyscf import mp
        method = mp.MP2(mf)
    params = {{'maxsteps': s['max_cycles'], 'callback': callback}}
    if CONSTRAINTS:
        with open(s['base'] + '.constraints', 'w') as handle:
            handle.write(CONSTRAINTS)
        params['constraints'] = s['base'] + '.constraints'
    if s['tight']:
        params.update(convergence_energy=1e-6, convergence_grms=1e-4, convergence_gmax=3e-4,
                      convergence_drms=4e-4, convergence_dmax=1.2e-3)
    final = geometric(method, **params)
    say('optimized', converged=True, atoms=geometry(final))
    return final


def dipole(mf):
    return numpy.asarray(mf.dip_moment(unit='AU', verbose=0), float)


def frequencies(mf):
    from pyscf.hessian import thermo
    mol = mf.mol
    hessian = mf.Hessian().kernel()
    result = thermo.harmonic_analysis(mol, hessian)
    wavenumbers = numpy.asarray(result['freq_wavenumber'])
    modes = numpy.asarray(result['norm_mode'])  # Cartesian displacements of unit normal coordinate (bohr)
    coords = mol.atom_coords()
    rows = []
    for k in range(len(wavenumbers)):
        value = wavenumbers[k]
        nu = float(-abs(value.imag)) if numpy.iscomplexobj(value) and abs(value.imag) > abs(value.real) else float(numpy.real(value))
        moments = []
        for sign in (1, -1):
            shifted = mol.set_geom_(coords + sign * {step} * modes[k], unit='Bohr', inplace=False)
            other = mean_field(shifted)
            other.verbose = 0
            other.kernel(dm0=mf.make_rdm1())
            moments.append(dipole(other))
        slope = (moments[0] - moments[1]) / (2 * {step})
        rows.append({{'frequency': nu, 'ir': float({factor} * slope @ slope), 'vector': modes[k].tolist()}})
    say('frequencies', atoms=geometry(mol), modes=rows)


def excitations(mf):
    from pyscf import tdscf
    s = SETTINGS
    found = []
    for singlet in ((True, False) if s['triplets'] and mf.mol.spin == 0 else (True,)):
        td = (tdscf.TDA if s['tda'] else tdscf.TDDFT)(mf)
        td.nstates = s['states']
        if mf.mol.spin == 0:
            td.singlet = singlet
        td.kernel()
        strengths = td.oscillator_strength() if singlet else numpy.zeros(len(td.e))
        multiplicity = (1 if singlet else 3) if mf.mol.spin == 0 else None
        found += [{{'energy_ev': float(e * 27.211386245988), 'fosc': float(f), 'multiplicity': multiplicity}}
                  for e, f in zip(td.e, strengths)]
    say('excitations', states=found)


def main():
    s = SETTINGS
    lib.num_threads(s['cores'])
    say('start', program='PySCF', version=pyscf.__version__, method=s['method'], basis=s['basis'],
        charge=s['charge'], multiplicity=s['spin'] + 1)
    mol = gto.M(atom=ATOMS, basis=s['basis'], charge=s['charge'], spin=s['spin'], unit='Angstrom', verbose=4, dump_input=False,
                max_memory=s['memory'])
    say('geometry', atoms=geometry(mol))
    if s['optimize']:
        mol = optimize(mol)
    mf = mean_field(mol)
    mf.kernel()
    if not mf.converged:
        say('scf', converged=False)
    energy = correlated(mf)
    say('energy', method=s['method'], energy=float(energy), scf=float(mf.e_tot), atoms=geometry(mol))
    charges = mf.mulliken_pop(verbose=0)[1] if hasattr(mf, 'mulliken_pop') else None
    if charges is not None:
        say('charges', mulliken=[float(q) for q in charges])
    say('dipole', au=[float(x) for x in dipole(mf)])
    try:
        from pyscf.tools import molden
        molden.from_scf(mf, s['base'] + '.molden')
    except Exception as exc:  # the orbitals help; the result stands without them
        print('no molden file: ' + str(exc), flush=True)
    if s['frequencies']:
        frequencies(mf)
    if s['tddft']:
        excitations(mf)
    say('done')


if __name__ == '__main__':
    start = time.time()
    try:
        main()
    except Exception as exc:
        say('error', type=type(exc).__name__, message=str(exc))
        raise
    finally:
        print('Azimuth: the PySCF job took %.1f s' % (time.time() - start), flush=True)
'''.replace('{step}', repr(STEP_Q)).replace('{factor}', repr(IR_FACTOR))
