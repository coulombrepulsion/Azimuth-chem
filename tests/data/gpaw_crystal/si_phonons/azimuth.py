# Azimuth (Compass, crystal): a GPAW job — 9008565 primitive · Фононные ветви и плотность состояний
# The log of GPAW goes to the output; the lines «@@AZIMUTH {json}» are what Azimuth reads.
import json
import os

SETTINGS = {'task': 'phonons', 'cell': [[3.8400847966, 0.0, 0.0], [1.9200423983, 3.3256109865, 0.0], [1.9200423983, 1.1085369955, 3.1354161069]], 'atoms': [['Si', 0.0, 0.0, 0.0], ['Si', 0.75, 0.75, 0.75]], 'xc': 'PBE', 'ecut': 299.325248705868, 'kpts': [4, 4, 4], 'metal': False, 'smearing': 'marzari-vanderbilt', 'width': 0.27211386245988, 'spin': False, 'magnetization': 0.5, 'charge': 0.0, 'energy_tolerance': 1.3605693122994e-07, 'fmax': 0.05, 'pressure_gpa': 0.0, 'steps': 200, 'supercell': [2, 2, 2], 'supercell_kpts': [2, 2, 2], 'displacement': 0.01, 'dos_mesh': 60.0, 'qpoints': [[0.0, 0.0, 0.0], [0.01086957, 0.0, 0.01086957], [0.02173913, 0.0, 0.02173913], [0.0326087, 0.0, 0.0326087], [0.04347826, 0.0, 0.04347826], [0.05434783, 0.0, 0.05434783], [0.06521739, 0.0, 0.06521739], [0.07608696, 0.0, 0.07608696], [0.08695652, 0.0, 0.08695652], [0.09782609, 0.0, 0.09782609], [0.10869565, 0.0, 0.10869565], [0.11956522, 0.0, 0.11956522], [0.13043478, 0.0, 0.13043478], [0.14130435, 0.0, 0.14130435], [0.15217391, 0.0, 0.15217391], [0.16304348, 0.0, 0.16304348], [0.17391304, 0.0, 0.17391304], [0.18478261, 0.0, 0.18478261], [0.19565217, 0.0, 0.19565217], [0.20652174, 0.0, 0.20652174], [0.2173913, 0.0, 0.2173913], [0.22826087, 0.0, 0.22826087], [0.23913043, 0.0, 0.23913043], [0.25, 0.0, 0.25], [0.26086957, 0.0, 0.26086957], [0.27173913, 0.0, 0.27173913], [0.2826087, 0.0, 0.2826087], [0.29347826, 0.0, 0.29347826], [0.30434783, 0.0, 0.30434783], [0.31521739, 0.0, 0.31521739], [0.32608696, 0.0, 0.32608696], [0.33695652, 0.0, 0.33695652], [0.34782609, 0.0, 0.34782609], [0.35869565, 0.0, 0.35869565], [0.36956522, 0.0, 0.36956522], [0.38043478, 0.0, 0.38043478], [0.39130435, 0.0, 0.39130435], [0.40217391, 0.0, 0.40217391], [0.41304348, 0.0, 0.41304348], [0.42391304, 0.0, 0.42391304], [0.43478261, 0.0, 0.43478261], [0.44565217, 0.0, 0.44565217], [0.45652174, 0.0, 0.45652174], [0.4673913, 0.0, 0.4673913], [0.47826087, 0.0, 0.47826087], [0.48913043, 0.0, 0.48913043], [0.5, 0.0, 0.5], [0.51086957, 0.01086957, 0.5], [0.52173913, 0.02173913, 0.5], [0.5326087, 0.0326087, 0.5], [0.54347826, 0.04347826, 0.5], [0.55434783, 0.05434783, 0.5], [0.56521739, 0.06521739, 0.5], [0.57608696, 0.07608696, 0.5], [0.58695652, 0.08695652, 0.5], [0.59782609, 0.09782609, 0.5], [0.60869565, 0.10869565, 0.5], [0.61956522, 0.11956522, 0.5], [0.63043478, 0.13043478, 0.5], [0.64130435, 0.14130435, 0.5], [0.65217391, 0.15217391, 0.5], [0.66304348, 0.16304348, 0.5], [0.67391304, 0.17391304, 0.5], [0.68478261, 0.18478261, 0.5], [0.69565217, 0.19565217, 0.5], [0.70652174, 0.20652174, 0.5], [0.7173913, 0.2173913, 0.5], [0.72826087, 0.22826087, 0.5], [0.73913043, 0.23913043, 0.5], [0.75, 0.25, 0.5], [0.75, 0.2578125, 0.4921875], [0.75, 0.265625, 0.484375], [0.75, 0.2734375, 0.4765625], [0.75, 0.28125, 0.46875], [0.75, 0.2890625, 0.4609375], [0.75, 0.296875, 0.453125], [0.75, 0.3046875, 0.4453125], [0.75, 0.3125, 0.4375], [0.75, 0.3203125, 0.4296875], [0.75, 0.328125, 0.421875], [0.75, 0.3359375, 0.4140625], [0.75, 0.34375, 0.40625], [0.75, 0.3515625, 0.3984375], [0.75, 0.359375, 0.390625], [0.75, 0.3671875, 0.3828125], [0.75, 0.375, 0.375], [0.73469388, 0.36734694, 0.36734694], [0.71938776, 0.35969388, 0.35969388], [0.70408163, 0.35204082, 0.35204082], [0.68877551, 0.34438776, 0.34438776], [0.67346939, 0.33673469, 0.33673469], [0.65816327, 0.32908163, 0.32908163], [0.64285714, 0.32142857, 0.32142857], [0.62755102, 0.31377551, 0.31377551], [0.6122449, 0.30612245, 0.30612245], [0.59693878, 0.29846939, 0.29846939], [0.58163265, 0.29081633, 0.29081633], [0.56632653, 0.28316327, 0.28316327], [0.55102041, 0.2755102, 0.2755102], [0.53571429, 0.26785714, 0.26785714], [0.52040816, 0.26020408, 0.26020408], [0.50510204, 0.25255102, 0.25255102], [0.48979592, 0.24489796, 0.24489796], [0.4744898, 0.2372449, 0.2372449], [0.45918367, 0.22959184, 0.22959184], [0.44387755, 0.22193878, 0.22193878], [0.42857143, 0.21428571, 0.21428571], [0.41326531, 0.20663265, 0.20663265], [0.39795918, 0.19897959, 0.19897959], [0.38265306, 0.19132653, 0.19132653], [0.36734694, 0.18367347, 0.18367347], [0.35204082, 0.17602041, 0.17602041], [0.33673469, 0.16836735, 0.16836735], [0.32142857, 0.16071429, 0.16071429], [0.30612245, 0.15306122, 0.15306122], [0.29081633, 0.14540816, 0.14540816], [0.2755102, 0.1377551, 0.1377551], [0.26020408, 0.13010204, 0.13010204], [0.24489796, 0.12244898, 0.12244898], [0.22959184, 0.11479592, 0.11479592], [0.21428571, 0.10714286, 0.10714286], [0.19897959, 0.0994898, 0.0994898], [0.18367347, 0.09183673, 0.09183673], [0.16836735, 0.08418367, 0.08418367], [0.15306122, 0.07653061, 0.07653061], [0.1377551, 0.06887755, 0.06887755], [0.12244898, 0.06122449, 0.06122449], [0.10714286, 0.05357143, 0.05357143], [0.09183673, 0.04591837, 0.04591837], [0.07653061, 0.03826531, 0.03826531], [0.06122449, 0.03061224, 0.03061224], [0.04591837, 0.02295918, 0.02295918], [0.03061224, 0.01530612, 0.01530612], [0.01530612, 0.00765306, 0.00765306], [0.0, 0.0, 0.0], [0.0125, 0.0, 0.0], [0.025, 0.0, 0.0], [0.0375, 0.0, 0.0], [0.05, 0.0, 0.0], [0.0625, 0.0, 0.0], [0.075, 0.0, 0.0], [0.0875, 0.0, 0.0], [0.1, 0.0, 0.0], [0.1125, 0.0, 0.0], [0.125, 0.0, 0.0], [0.1375, 0.0, 0.0], [0.15, 0.0, 0.0], [0.1625, 0.0, 0.0], [0.175, 0.0, 0.0], [0.1875, 0.0, 0.0], [0.2, 0.0, 0.0], [0.2125, 0.0, 0.0], [0.225, 0.0, 0.0], [0.2375, 0.0, 0.0], [0.25, 0.0, 0.0], [0.2625, 0.0, 0.0], [0.275, 0.0, 0.0], [0.2875, 0.0, 0.0], [0.3, 0.0, 0.0], [0.3125, 0.0, 0.0], [0.325, 0.0, 0.0], [0.3375, 0.0, 0.0], [0.35, 0.0, 0.0], [0.3625, 0.0, 0.0], [0.375, 0.0, 0.0], [0.3875, 0.0, 0.0], [0.4, 0.0, 0.0], [0.4125, 0.0, 0.0], [0.425, 0.0, 0.0], [0.4375, 0.0, 0.0], [0.45, 0.0, 0.0], [0.4625, 0.0, 0.0], [0.475, 0.0, 0.0], [0.4875, 0.0, 0.0], [0.5, 0.0, 0.0], [0.50446429, 0.0, 0.01339286], [0.50892857, 0.0, 0.02678571], [0.51339286, 0.0, 0.04017857], [0.51785714, 0.0, 0.05357143], [0.52232143, 0.0, 0.06696429], [0.52678571, 0.0, 0.08035714], [0.53125, 0.0, 0.09375], [0.53571429, 0.0, 0.10714286], [0.54017857, 0.0, 0.12053571], [0.54464286, 0.0, 0.13392857], [0.54910714, 0.0, 0.14732143], [0.55357143, 0.0, 0.16071429], [0.55803571, 0.0, 0.17410714], [0.5625, 0.0, 0.1875], [0.56696429, 0.0, 0.20089286], [0.57142857, 0.0, 0.21428571], [0.57589286, 0.0, 0.22767857], [0.58035714, 0.0, 0.24107143], [0.58482143, 0.0, 0.25446429], [0.58928571, 0.0, 0.26785714], [0.59375, 0.0, 0.28125], [0.59821429, 0.0, 0.29464286], [0.60267857, 0.0, 0.30803571], [0.60714286, 0.0, 0.32142857], [0.61160714, 0.0, 0.33482143], [0.61607143, 0.0, 0.34821429], [0.62053571, 0.0, 0.36160714], [0.625, 0.0, 0.375], [0.6328125, 0.015625, 0.3828125], [0.640625, 0.03125, 0.390625], [0.6484375, 0.046875, 0.3984375], [0.65625, 0.0625, 0.40625], [0.6640625, 0.078125, 0.4140625], [0.671875, 0.09375, 0.421875], [0.6796875, 0.109375, 0.4296875], [0.6875, 0.125, 0.4375], [0.6953125, 0.140625, 0.4453125], [0.703125, 0.15625, 0.453125], [0.7109375, 0.171875, 0.4609375], [0.71875, 0.1875, 0.46875], [0.7265625, 0.203125, 0.4765625], [0.734375, 0.21875, 0.484375], [0.7421875, 0.234375, 0.4921875], [0.75, 0.25, 0.5], [0.74242424, 0.24242424, 0.48484848], [0.73484848, 0.23484848, 0.46969697], [0.72727273, 0.22727273, 0.45454545], [0.71969697, 0.21969697, 0.43939394], [0.71212121, 0.21212121, 0.42424242], [0.70454545, 0.20454545, 0.40909091], [0.6969697, 0.1969697, 0.39393939], [0.68939394, 0.18939394, 0.37878788], [0.68181818, 0.18181818, 0.36363636], [0.67424242, 0.17424242, 0.34848485], [0.66666667, 0.16666667, 0.33333333], [0.65909091, 0.15909091, 0.31818182], [0.65151515, 0.15151515, 0.3030303], [0.64393939, 0.14393939, 0.28787879], [0.63636364, 0.13636364, 0.27272727], [0.62878788, 0.12878788, 0.25757576], [0.62121212, 0.12121212, 0.24242424], [0.61363636, 0.11363636, 0.22727273], [0.60606061, 0.10606061, 0.21212121], [0.59848485, 0.09848485, 0.1969697], [0.59090909, 0.09090909, 0.18181818], [0.58333333, 0.08333333, 0.16666667], [0.57575758, 0.07575758, 0.15151515], [0.56818182, 0.06818182, 0.13636364], [0.56060606, 0.06060606, 0.12121212], [0.5530303, 0.0530303, 0.10606061], [0.54545455, 0.04545455, 0.09090909], [0.53787879, 0.03787879, 0.07575758], [0.53030303, 0.03030303, 0.06060606], [0.52272727, 0.02272727, 0.04545455], [0.51515152, 0.01515152, 0.03030303], [0.50757576, 0.00757576, 0.01515152], [0.5, 0.0, 0.0], [0.50892857, 0.01339286, 0.01339286], [0.51785714, 0.02678571, 0.02678571], [0.52678571, 0.04017857, 0.04017857], [0.53571429, 0.05357143, 0.05357143], [0.54464286, 0.06696429, 0.06696429], [0.55357143, 0.08035714, 0.08035714], [0.5625, 0.09375, 0.09375], [0.57142857, 0.10714286, 0.10714286], [0.58035714, 0.12053571, 0.12053571], [0.58928571, 0.13392857, 0.13392857], [0.59821429, 0.14732143, 0.14732143], [0.60714286, 0.16071429, 0.16071429], [0.61607143, 0.17410714, 0.17410714], [0.625, 0.1875, 0.1875], [0.63392857, 0.20089286, 0.20089286], [0.64285714, 0.21428571, 0.21428571], [0.65178571, 0.22767857, 0.22767857], [0.66071429, 0.24107143, 0.24107143], [0.66964286, 0.25446429, 0.25446429], [0.67857143, 0.26785714, 0.26785714], [0.6875, 0.28125, 0.28125], [0.69642857, 0.29464286, 0.29464286], [0.70535714, 0.30803571, 0.30803571], [0.71428571, 0.32142857, 0.32142857], [0.72321429, 0.33482143, 0.33482143], [0.73214286, 0.34821429, 0.34821429], [0.74107143, 0.36160714, 0.36160714], [0.75, 0.375, 0.375], [0.625, 0.0, 0.375], [0.6171875, 0.0, 0.3828125], [0.609375, 0.0, 0.390625], [0.6015625, 0.0, 0.3984375], [0.59375, 0.0, 0.40625], [0.5859375, 0.0, 0.4140625], [0.578125, 0.0, 0.421875], [0.5703125, 0.0, 0.4296875], [0.5625, 0.0, 0.4375], [0.5546875, 0.0, 0.4453125], [0.546875, 0.0, 0.453125], [0.5390625, 0.0, 0.4609375], [0.53125, 0.0, 0.46875], [0.5234375, 0.0, 0.4765625], [0.515625, 0.0, 0.484375], [0.5078125, 0.0, 0.4921875], [0.5, 0.0, 0.5]], 'freq_file': 'azimuth.freq', 'phdos_file': 'azimuth.phdos'}
HARTREE = 27.211386245988  # eV
THZ_CM = 33.35640951981520  # cm⁻¹ per THz
EV_A3_KBAR = 1602.1766208  # kbar per eV/Å³


def say(kind, **fields):
    print('@@AZIMUTH ' + json.dumps(dict(kind=kind, **fields)), flush=True)


def calculator(kpts=None):
    from gpaw import GPAW, PW

    convergence = {'energy': SETTINGS['energy_tolerance']}
    if SETTINGS['task'] == 'phonons':
        convergence['forces'] = 1e-4  # eV/Å: the forces of a displacement of 0.01 Å are ~0.1 eV/Å
    kw = dict(mode=PW(SETTINGS['ecut']), xc=SETTINGS['xc'], kpts=kpts or SETTINGS['kpts'], charge=SETTINGS['charge'],
              txt='-', convergence=convergence)
    if SETTINGS['metal']:
        kw['occupations'] = {'name': SETTINGS['smearing'], 'width': SETTINGS['width']}
    if SETTINGS['spin']:
        kw['spinpol'] = True
    return GPAW(**kw)


def state(atoms):
    stress = atoms.get_stress(voigt=True)
    forces = atoms.get_forces()
    return {'energy': (atoms.get_potential_energy() + atoms.calc.get_reference_energy()) / HARTREE,
             'cell': atoms.cell.tolist(),
             'atoms': [[s, *[float(x) for x in f]] for s, f in zip(atoms.get_chemical_symbols(),
                                                                   atoms.get_scaled_positions(wrap=False))],
             'pressure': float(-sum(stress[:3]) / 3 * EV_A3_KBAR),
             'fmax': float(max(((f ** 2).sum() ** 0.5 for f in forces), default=0.0))}


def levels(atoms):
    calc = atoms.calc
    out = {}
    try:
        if SETTINGS['metal']:
            out['fermi'] = float(calc.get_fermi_level())
        else:
            homo, lumo = calc.get_homo_lumo()
            out['highest'], out['lowest'] = float(homo), float(lumo)
    except Exception as exc:  # noqa: BLE001 — the levels are extra
        print('levels skipped:', exc, flush=True)
    if SETTINGS['spin']:
        try:
            out['magnetization'] = float(calc.get_magnetic_moment())
        except Exception:  # noqa: BLE001
            pass
    return out


def phonons(atoms):
    """Phonopy: the forces of the displaced supercells, the branches along the path and the density of states, in
    the files of matdyn.x."""
    import numpy as np
    from ase import Atoms

    try:
        from phonopy import Phonopy
        from phonopy.structure.atoms import PhonopyAtoms
    except ImportError:
        raise RuntimeError('Phonopy is not in this GPAW build: install GPAW again (it brings Phonopy)') from None
    unit = PhonopyAtoms(symbols=atoms.get_chemical_symbols(), cell=np.array(atoms.cell),
                        scaled_positions=atoms.get_scaled_positions())
    phonon = Phonopy(unit, supercell_matrix=np.diag(SETTINGS['supercell']), primitive_matrix='auto')
    phonon.generate_displacements(distance=SETTINGS['displacement'])
    cells = phonon.supercells_with_displacements
    moments = atoms.get_initial_magnetic_moments()
    forces = []
    for n, cell in enumerate(cells, 1):
        say('displacement', step=n, total=len(cells), atoms=len(cell.symbols))
        big = Atoms(cell.symbols, cell=cell.cell, scaled_positions=cell.scaled_positions, pbc=True)
        if SETTINGS['spin']:
            big.set_initial_magnetic_moments(np.tile(moments, len(big) // len(atoms)))
        # a grid centred on Γ: the shifted grid of Monkhorst–Pack (even) gave the forces of one displaced atom
        # of the wrong sign of their sum (Si, 2×2×2 — the optical mode at Γ imaginary)
        big.calc = calculator({'size': SETTINGS['supercell_kpts'], 'gamma': True})
        f = big.get_forces()
        forces.append(f - f.mean(axis=0))  # the drift
    phonon.forces = forces
    phonon.produce_force_constants()
    phonon.symmetrize_force_constants()
    q = np.array(SETTINGS['qpoints'], dtype=float) @ np.array(phonon.primitive_matrix, dtype=float)
    phonon.run_qpoints(q)
    nu = np.array(phonon.get_qpoints_dict()['frequencies']) * THZ_CM
    with open(SETTINGS['freq_file'], 'w') as out:
        out.write(' &plot nbnd={:4d}, nks={:4d} /\n'.format(nu.shape[1], nu.shape[0]))
        for point, row in zip(q, nu):
            out.write(''.join('{:10.6f}'.format(x) for x in point) + '\n')
            out.write(''.join('{:12.4f}'.format(x) for x in row) + '\n')
    phonon.run_mesh(SETTINGS['dos_mesh'])
    phonon.run_total_dos()
    dos = phonon.get_total_dos_dict()
    scale = len(atoms) / len(phonon.primitive.symbols) / THZ_CM  # per cm⁻¹ of the cell computed
    with open(SETTINGS['phdos_file'], 'w') as out:
        out.write('# frequency (cm-1)  DOS (states per cm-1 of the cell computed) — Phonopy\n')
        for f, g in zip(dos['frequency_points'], dos['total_dos']):
            out.write('{:14.6f} {:16.8e}\n'.format(f * THZ_CM, g * scale))
    gamma = [float(x) for x in nu[int(np.argmin(np.linalg.norm(q, axis=1)))]]
    return {'displacements': len(cells), 'supercell': SETTINGS['supercell'], 'supercell_atoms': len(phonon.supercell.symbols),
             'gamma_cm': gamma}


def main():
    os.environ.setdefault('OMP_NUM_THREADS', '1')
    import gpaw
    from ase import Atoms

    rows = SETTINGS['atoms']
    atoms = Atoms([r[0] for r in rows], scaled_positions=[r[1:] for r in rows], cell=SETTINGS['cell'], pbc=True)
    if SETTINGS['spin']:
        atoms.set_initial_magnetic_moments([SETTINGS['magnetization'] * 2] * len(atoms))
    say('start', program='GPAW', version=gpaw.__version__, task=SETTINGS['task'], kpts=SETTINGS['kpts'],
        ecut=SETTINGS['ecut'], xc=SETTINGS['xc'])
    atoms.calc = calculator()
    converged = True
    extra = {}
    if SETTINGS['task'] == 'scf':
        found = state(atoms)
    elif SETTINGS['task'] == 'phonons':
        found = state(atoms)
        extra = phonons(atoms)
    else:
        from ase.optimize import BFGS

        if SETTINGS['task'] == 'vc-relax':
            from ase.filters import FrechetCellFilter

            moving = FrechetCellFilter(atoms, scalar_pressure=SETTINGS['pressure_gpa'] / 160.21766208)
        else:
            moving = atoms
        opt = BFGS(moving, logfile='-')
        found = None
        for cycle, _ in enumerate(opt.irun(fmax=SETTINGS['fmax'], steps=SETTINGS['steps']), 1):
            found = state(atoms)
            say('cell_step', cycle=cycle, **found)
        converged = opt.converged() if hasattr(opt, 'converged') else True
        found = found or state(atoms)
    say('result', converged=bool(converged), **found, **levels(atoms), **extra)
    say('done')


try:
    main()
except Exception as exc:  # noqa: BLE001 — the reason goes to the output
    say('error', type=type(exc).__name__, message=str(exc)[-1000:])
    raise
