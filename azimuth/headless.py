"""Azimuth without its window: a molecule, the settings of a calculation, its input file, the run on this computer, its
state and its result — the same code Sextant and Spectrum use; and the checks of the program (tools/test.py) as jobs.

§1 PURPOSE
    Commands for scripts, for a language model through tools/azimuth_mcp.py, and for series of calculations: nothing
    here imports Qt (tests/core/test_architecture_boundaries.py). A calculation is prepared by modules/sextant/runner
    (the folder of the jobs, the input of modules/sextant/inputs, the environment of the program) and read by
    modules/spectrum/readers/outputs, so it is the calculation Sextant would make and the result Spectrum would show.
§2 RULES
    1. molecule(spec): {'smiles'} (formats.from_smiles), {'xyz'} (the text of an XYZ file), or {'path'} — a structure
       file (XYZ, MOL/SDF — the first record, PDB, MOL2, an ORCA or Gaussian input, an output — its last geometry);
       'title' names it. An input file brings its charge and multiplicity (returned beside the molecule).
    2. calculation(settings): the fields of azimuth.core.Calculation by name; an unknown name or a wrong type is a
       ValueError that names it; Calculation.validate is the check of the program.
    3. Jobs live in the process (Jobs): an id, a kind ('calculation' | 'tests' | 'server' | 'qtaim'), the folder, the start; the state is
       read when asked (Job.poll). A calculation runs in a session of its own, so it outlives the process; its folder
       stays readable by result(folder).
    4. Only the programs Sextant knows are run (runner.find_program, or the path given); the checks of the program —
       only tools/test.py with a profile of PROFILES and the options of SAFE_OPTIONS (no shell, a list of arguments).
    5. A calculation on a server (Jobs.start_server, resume_server) goes by azimuth/headless_server.py: the login by
       the key only, the cores and the memory within what the server says is free, a journal of what was sent; stop
       is scancel of its own number.
§3 INTERFACE
    programs(configured=None) -> {kind: path | None}; options(kind) -> {tasks, methods, bases, solvents, dispersions};
    molecule(spec) -> (Molecule, charge | None, multiplicity | None); calculation(settings, base=None) -> Calculation;
    preview(kind, spec, settings) -> text; Jobs: start_calculation(kind, spec, settings, root=None, program=None),
    start_tests(profile, area=None, options=()), start_qtaim(paths, out_folder, cores=7, metals=True, server=None,
    hours=None, after=None) (here: one after another), start_calculation(…, qtaim=None), start_server(…, qtaim=None)
    (qtaim: true | {where 'here' | 'server', cores, metals, out_folder} — QTAIM when the calculation ends),
    status(id, lines=40), stop(id), listing(); the queues, wait and the journal — azimuth/headless_queue.py (0.354.0:
    start_queue, resume_queue, wait; Jobs(journal=path) keeps and restores the jobs); result(path, kind=None,
    settings=None) -> dict (energy, convergence, frequencies, thermochemistry, problems and the doctor's remedies).
§7 TESTS tests/core/test_headless.py.
"""

from dataclasses import fields
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
PROFILES = ('quick', 'affected', 'area', 'full', 'isolated', 'list')
SAFE_OPTIONS = re.compile(r'^(-x|-q|-v|-vv|-ra|-rf|--lf|--ff|--tb=(short|line|no|long)|--maxfail=\d{1,3}|-k|--timeout|'
                          r'\d{1,4}(\.\d+)?|tests/[\w/.\-]+(::[\w\[\]\-.,]+)*|[\w(][\w\s()\-]{0,119})$')
# the last form is a -k expression («crystal and not slow»): it never begins with «-», so no other option of pytest
# (-p, --rootdir, -c …) gets through
SEMIEMPIRICAL = ('xtb', 'crest', 'mopac')
NO_BASIS = SEMIEMPIRICAL + ('dftbplus', 'sparrow')  # DFTB+ (0.360.0), Sparrow (0.362.0): the method alone
STRUCTURE_SUFFIXES = ('.xyz', '.mol', '.sdf', '.pdb', '.mol2', '.inp', '.gjf', '.com', '.out', '.log')


def programs(configured=None):
    """Where each program of Sextant is (the path chosen in the settings first — configured {kind: path})."""
    from modules.sextant import inputs, runner

    configured = configured or {}
    found = {}
    for kind in inputs.KINDS:
        path = runner.find_program(kind, configured.get(kind))
        found[kind] = str(path) if path else None
    from modules.sextant import install_tools  # the programs of crystals (azimuth/headless_crystal.py)

    for kind, path in (('qe', install_tools.qe_program()), ('cp2k', install_tools.cp2k_program())):
        found[kind] = str(path) if path else None
    return found


def options(kind):
    """What a program can be asked: its tasks, methods and basis sets as Sextant lists them."""
    from azimuth import core
    from modules.sextant import inputs

    if kind not in inputs.KINDS:
        raise ValueError(f'unknown program {kind!r}; known: {", ".join(inputs.KINDS)}')
    methods = core.methods_for(kind) if hasattr(core, 'methods_for') else ()
    if kind in inputs.SOLVENT_COLUMN:  # only the solvents the program has a name for
        solvents = [k for k, row in core.SOLVENTS.items() if not k or row[inputs.SOLVENT_COLUMN[kind]]]
    elif kind == 'mopac':  # COSMO by the dielectric constant
        solvents = [''] + list(inputs.MOPAC_EPS)
    else:
        solvents = list(core.SOLVENTS)
    bases = core.bases_for(kind) if hasattr(core, 'bases_for') else core.BASES  # GAMESS and NWChem — their own tables
    found = {'tasks': list(inputs.tasks_for(kind)), 'methods': list(methods), 'bases': list(bases),
             'solvents': solvents, 'dispersions': [d for d in core.DISPERSIONS
                                                    if not (d == 'D4' and kind in ('gaussian', 'psi4'))]}  # no D4 there
    found['checked'] = kind not in inputs.UNVERIFIED  # outside the beta: inputs never run by the real program
    if kind in SEMIEMPIRICAL:  # no basis set; the dispersion is a part of the method (D4 of GFN2, PM6-D3H4)
        found.update(bases=[], dispersions=[])
    if kind == 'dftbplus':  # no basis set and no solvent; D3(BJ) with DFTB3/3ob (modules/sextant/dftb_inputs.py)
        found.update(bases=[], solvents=[''], dispersions=['', 'D3BJ'])
        found['note'] = ('No basis set: the method names its Slater-Koster set (3ob: H C N O F P S Cl Br I Na K Mg Ca Zn; '
                         'mio: H C N O P S). Closed shells only; D3BJ only with DFTB3 (3ob).')
    if kind == 'aimnet2':  # AIMNet2 (0.371.0): a neural-network potential, its D3 inside, no solvent
        found.update(dispersions=[''])
        found['note'] = ('A neural-network potential trained on DFT (wB97M-D3 or B97-3c); no basis set. Elements H, B, C, '
                         'N, O, F, Si, P, S, Cl, As, Se, Br, I; open shells by AIMNet2-NSE. No solvent.')
    if kind == 'siesta':  # SIESTA (0.367.0): PBE with the pseudopotentials of PseudoDojo, no dispersion, no solvent
        found.update(dispersions=[''])
        found['note'] = 'Numerical atomic orbitals (SZP, DZP), PBE pseudopotentials of PseudoDojo. No dispersion, no solvent.'
    if kind == 'gpaw':  # GPAW (0.366.0): no dispersion, no solvent; the «basis» is the mode (LCAO, FD, PW)
        found.update(dispersions=[''])
        found['note'] = 'PAW: the basis is the representation (LCAO dzp, FD grid, PW cut-off). No dispersion, no solvent.'
    if kind == 'veloxchem':  # VeloxChem (0.363.0): D4 only, C-PCM by ε
        found.update(dispersions=['', 'D4'])
        found['note'] = 'Dispersion: D4 only (dftd4). Solvent: C-PCM. UV-Vis results carry ECD rotatory strengths.'
    if kind == 'sparrow':  # SCINE Sparrow (0.362.0): NDDO and DFTB methods, no basis set, no solvent, no dispersion
        found.update(bases=[], solvents=[''], dispersions=[''])
        found['note'] = ('No basis set. NDDO methods (MNDO, AM1, RM1, PM3, PM6) and DFTB0/DFTB2 (mio), DFTB3 (3ob); '
                         'UV-Vis by NDDO-CIS or TD-DFTB; no solvent or dispersion.')
    if kind in ('xtb', 'crest'):
        found['methods'] = ['GFN2-xTB']
        found['note'] = 'GFN2-xTB is the only method; settings "method" and "basis" are ignored.'
    if kind == 'crest':  # it always searches the conformers (iMTD-GC); Sextant does not read a task for it
        found['tasks'] = []
        found['note'] = ('CREST always runs its conformer search (iMTD-GC, GFN2-xTB); "task", "method" and "basis" '
                         'are ignored — charge, multiplicity, cores and solvent are used.')
    return found


def molecule(spec):
    """(Molecule, charge or None, multiplicity or None) of {'smiles' | 'xyz' | 'path', 'title'}."""
    from dataclasses import replace

    from azimuth.core import read_xyz
    from modules.compass.chemistry import formats

    if not isinstance(spec, dict) or not any(spec.get(k) for k in ('smiles', 'xyz', 'path')):
        raise ValueError('a molecule is {"smiles": …}, {"xyz": …} or {"path": …}')
    charge = multiplicity = None
    if spec.get('smiles'):
        made = formats.from_smiles(str(spec['smiles']))
    elif spec.get('xyz'):
        made = read_xyz(str(spec['xyz']))
    else:
        path = Path(str(spec['path'])).expanduser()
        if not path.is_file():
            raise ValueError(f'no file {path}')
        suffix = path.suffix.lower()
        if suffix not in STRUCTURE_SUFFIXES:
            raise ValueError(f'not a structure file: {path.name} (known: {", ".join(STRUCTURE_SUFFIXES)})')
        text = formats.read_text(path)
        if suffix == '.xyz':
            made = read_xyz(text)
        elif suffix in ('.mol', '.sdf'):
            records = formats.read_sdf_records(text) if suffix == '.sdf' else [formats.read_mol(text)]
            if not records:
                raise ValueError(f'no structure in {path.name}')
            made = records[0]
        elif suffix == '.pdb':
            made = formats.read_pdb(text)
        elif suffix == '.mol2':
            made = formats.read_mol2(text)
        elif suffix == '.inp':
            made, charge, multiplicity = formats.read_orca_input(text)
        elif suffix in ('.gjf', '.com'):
            made, charge, multiplicity = formats.read_gaussian_input(text)
        else:
            from modules.spectrum.readers.outputs import read_any

            output = read_any(text, path)
            if output.geometry is None:
                raise ValueError(f'no geometry in {path.name}')
            made = output.geometry
    if isinstance(made, tuple):  # some readers return (molecule, …)
        made = made[0]
    if spec.get('title'):
        made = replace(made, title=str(spec['title']))
    return made, charge, multiplicity


def calculation(settings, base=None):
    """A Calculation of base (or the defaults) with the fields of settings; ValueError names a wrong one."""
    from dataclasses import replace

    from azimuth.core import Calculation

    calc = base or Calculation()
    known = {f.name: f for f in fields(Calculation)}
    changes = {}
    for name, value in (settings or {}).items():
        if name not in known:
            raise ValueError(f'unknown setting {name!r}; known: {", ".join(sorted(known))}')
        current = getattr(calc, name)
        try:
            if isinstance(current, bool):
                value = value if isinstance(value, bool) else str(value).lower() in ('1', 'true', 'yes', 'да')
            elif isinstance(current, int):
                value = int(value)
            elif isinstance(current, float):
                value = float(value)
            elif isinstance(current, str):
                value = str(value)
        except (TypeError, ValueError):
            raise ValueError(f'{name}: {value!r} is not a {type(current).__name__}') from None
        changes[name] = value
    made = replace(calc, **changes)
    if base is None and 'dispersion' not in (settings or {}):
        # the default of a new window of Sextant (core.DEFAULT_DISPERSION): without it a calculation sent from here was
        # B3LYP without D3(BJ) — the same molecule gave other numbers than in the window (the matrix of 2026-11-23)
        from azimuth.core import default_dispersion

        made = replace(made, dispersion=default_dispersion(made.method))
    return made


def _neb(kind, made, calc, end, images, guess=None):
    """(the end Molecule, the number of images, the guess of the saddle | None) of the task «Путь реакции (NEB-CI)»
    from the settings neb_end, neb_guess (molecules, as the start is given) and neb_images; None for another task.
    ValueError says what is wrong — also a path whose ends lie on one line and that has no guess: the first path
    would go through the atoms (HCN → HNC: ORCA 6.0.1 stopped at the first image)."""
    from azimuth.core import NEB_TASK

    if calc.task != NEB_TASK:
        if end is not None or images is not None or guess is not None:
            raise ValueError(f'neb_end, neb_guess and neb_images are for the task {NEB_TASK!r}, not {calc.task!r}')
        return None
    if kind != 'orca':
        raise ValueError(f'{NEB_TASK}: ORCA only')
    if end is None:
        raise ValueError(f'{NEB_TASK}: settings.neb_end is needed — the end structure of the path, given as a '
                         'molecule ({"xyz": …}, {"file": …}), the same atoms in the same order as the start')
    last = molecule(end)[0]
    first, second = [a.symbol for a in made.atoms], [a.symbol for a in last.atoms]
    if first != second:
        raise ValueError(f'{NEB_TASK}: the end has to hold the same atoms in the same order as the start '
                         f'({" ".join(first)}), it holds {" ".join(second)}')
    try:
        count = 8 if images is None else int(images)
    except (TypeError, ValueError):
        raise ValueError(f'neb_images: {images!r} is not a number') from None
    if not 3 <= count <= 40:
        raise ValueError('neb_images: from 3 to 40 structures between the ends')
    middle = None
    if guess is not None:
        middle = molecule(guess)[0]
        if [a.symbol for a in middle.atoms] != first:
            raise ValueError(f'{NEB_TASK}: neb_guess has to hold the same atoms in the same order as the start')
    elif len(first) > 2:
        import numpy as np

        points = np.array([(a.x, a.y, a.z) for a in (*made.atoms, *last.atoms)], dtype=float)
        if np.linalg.svd(points - points.mean(axis=0), compute_uv=False)[1] < 1e-3:
            raise ValueError(f'{NEB_TASK}: all atoms of the start and of the end lie on one line — the first path '
                             'between them goes through the atoms. Give settings.neb_guess: a structure near the '
                             'transition state (bent), the same atoms in the same order')
    return last, count, middle


def _prepared(kind, spec, settings):
    return _prepared_path(kind, spec, settings)[:2]


def _prepared_path(kind, spec, settings):
    """(the molecule, the Calculation, the end of a reaction path — _neb) of a request."""
    return _request(kind, spec, settings)[:3]


def _request(kind, spec, settings):
    """(the molecule, the Calculation, the end of a reaction path, the 0-based ghost atoms, the atoms of molecule A
    of a counterpoise pair as given | None). 0.379.0: ghosts (headless_ghosts) and the refusal of the tasks that are
    queues of the window — they were computed as one single point, silently (the owner, 2026-12-16)."""
    from azimuth import headless_ghosts

    spec, written = headless_ghosts.from_xyz(spec)
    made, charge, multiplicity = molecule(spec)
    settings = dict(settings or {})
    ghosts = headless_ghosts.numbers(settings.pop('ghosts', None), written, len(made.atoms))
    fragment_a = settings.pop('fragment_a', None)
    end, images, guess = settings.pop('neb_end', None), settings.pop('neb_images', None), settings.pop('neb_guess', None)
    if charge is not None:
        settings.setdefault('charge', charge)
    if multiplicity is not None:
        settings.setdefault('multiplicity', multiplicity)
    calc = calculation(settings)
    try:
        known = options(kind)
    except ValueError:  # a program not known here — said by whoever checks it next (the server: what it runs)
        known = {'methods': [], 'bases': [], 'dispersions': None}
    if 'method' not in settings and known['methods'] and calc.method not in known['methods']:
        # 0.374.1: the default B3LYP where the program has its own methods (MOPAC — PM7, DFTB+, Sparrow, AIMNet2):
        # the first of them, as the window of Sextant takes when the program is chosen
        from dataclasses import replace

        calc = replace(calc, method=known['methods'][0])
        if 'dispersion' not in settings:
            from azimuth.core import default_dispersion

            calc = replace(calc, dispersion=default_dispersion(calc.method))
    if 'basis' not in settings and known['bases'] and calc.basis not in known['bases']:
        from dataclasses import replace

        calc = replace(calc, basis=known['bases'][0])
    if 'dispersion' not in settings and calc.dispersion and known['dispersions'] is not None \
            and calc.dispersion not in known['dispersions']:
        # 0.374.1: the default D3(BJ) where the program has none or only D4 (VeloxChem, GPAW, SIESTA): no dispersion,
        # as the window of Sextant does — not a refusal of a calculation nobody asked a dispersion for
        from dataclasses import replace

        calc = replace(calc, dispersion='')
    if 'dispersion' not in settings and calc.dispersion.startswith('D3') and kind == 'orca':
        from azimuth.core import Z

        if any(Z.get(a.symbol, 0) > 94 for a in made.atoms):  # 0.381.0: D3 ends at Pu — the default becomes D4
            from dataclasses import replace

            calc = replace(calc, dispersion='D4')
    from azimuth.core import INTERACTION_TASK

    if calc.task in headless_ghosts.queue_tasks():
        raise ValueError(f'the task {calc.task!r} is a queue of several calculations made by the window of Sextant; '
                         'it is not run from here (one single point would be computed instead)')
    if fragment_a is not None and calc.task != INTERACTION_TASK:
        raise ValueError(f'fragment_a is for the task {INTERACTION_TASK!r}')
    if ghosts:
        if kind != 'orca' or calc.task == INTERACTION_TASK or end is not None:
            raise ValueError('ghosts: ORCA only, not with a reaction path; the task '
                             f'{INTERACTION_TASK!r} sets the ghosts itself')
        headless_ghosts.check(made, calc, ghosts)
    else:
        calc.validate(made)
    if calc.task == INTERACTION_TASK and kind != 'orca':
        raise ValueError(f'{INTERACTION_TASK}: ORCA only (the ghost atoms)')
    return made, calc, _neb(kind, made, calc, end, images, guess), ghosts, fragment_a


def without_path(settings):
    """settings without the keys of a reaction path (neb_end, neb_images, neb_guess) — those are not fields of a Calculation."""
    return {k: v for k, v in (settings or {}).items() if k not in ('neb_end', 'neb_images', 'neb_guess', 'ghosts', 'fragment_a')}


def preview(kind, spec, settings=None):
    """The input file Sextant would write (the main one; for xtb — its command and files)."""
    from modules.sextant import inputs

    from azimuth import headless_ghosts
    from azimuth.core import INTERACTION_TASK

    made, calc, neb, ghosts, fragment_a = _request(kind, spec, settings)
    if calc.task == INTERACTION_TASK:  # the five inputs of the counterpoise queue, one after another
        return '\n'.join(f'# ===== {n}. {item["title"]}\n' + preview(kind, item['molecule'], item['settings'])
                         for n, item in enumerate(headless_ghosts.items(made, calc, settings, fragment_a), 1))
    if ghosts:
        return headless_ghosts.text(kind, made, calc, ghosts)
    return inputs.preview(kind, made, calc, (), neb)


def _brief(output):
    return {k: v for k, v in output.items() if v not in (None, [], {}, '')}


def _experiment(output):
    """What «Опыт» of Spectrum shows (modules/spectrum/analysis/measured.py), without the network: the molecule of the
    course or one found before in CCCBDB (cccbdb.cached); None for another molecule."""
    from modules.spectrum.analysis import cccbdb, measured

    geometry = output.geometry or getattr(output, 'vibration_geometry', None)
    try:
        entry = measured.identify(geometry) or (cccbdb.cached(geometry) if measured.searchable(geometry) else None)
    except Exception:  # noqa: BLE001 — no comparison rather than a failed result
        entry = None
    if entry is None:
        return None
    found = measured.compare(entry, output)
    out = {'molecule': measured.name(entry, 'en'), 'formula': entry.get('formula'), 'source': measured.SOURCE,
           'page': measured.url(entry), 'measured': {
               'dipole_debye': entry.get('dipole_debye'), 'ionization_energy_ev': entry.get('ie_ev'),
               'hf298_kj_mol': entry.get('hf298_kj'), 'hf_source': entry.get('hf_source')},
           'bonds': [{'pair': r.pair, 'measured_A': r.measured, 'computed_A': None if r.computed is None else
                      round(r.computed, 4), 'count': r.count} for r in found.bonds]}
    if found.dipole is not None and found.dipole[0] is not None:
        out['dipole_computed_debye'] = round(found.dipole[0], 3)
    vib = found.vibrations
    if vib is not None:
        out['frequencies'] = ({'pairs_in_order': [[round(w, 1), nu, label] for w, nu, label in vib.pairs],
                               'mean_abs_cm1': round(vib.mean_abs, 1), 'factor': round(vib.factor, 4),
                               'mean_abs_scaled_cm1': round(vib.mean_abs_scaled, 1)}
                              if vib.pairs else {'reason': vib.reason})
    if found.harmonic is not None:
        out['harmonic_mean_abs_cm1'] = round(found.harmonic.mean_abs, 1)
    return out


def result(path, kind=None, settings=None, code=None):
    """What a finished (or running) calculation gave: path — its output or its folder; code — the exit code of the
    program when it is known (the doctor reads a killed run by it)."""
    from modules.sextant import doctor, runner
    from modules.spectrum.readers.outputs import program, read_any

    path = Path(str(path)).expanduser()
    crystal = kind in ('qe', 'cp2k', 'mace') or path.name in ('pw.out', 'cp2k.out', 'mace.out') or (
        path.is_dir() and any((path / name).is_file() for name in ('pw.out', 'cp2k.out', 'mace.out')))
    if crystal:  # a calculation of a crystal: its own readers (azimuth/headless_crystal.py)
        from azimuth import headless_crystal

        return headless_crystal.result(path)
    if path.is_dir():
        candidates = sorted((p for p in path.iterdir() if p.suffix in ('.out', '.log') and p.is_file()),
                            key=lambda p: p.stat().st_size, reverse=True)
        if not candidates:
            raise ValueError(f'no output (.out, .log) in {path}')
        path = candidates[0]
    text = path.read_text(encoding='utf-8', errors='replace')
    if kind == 'crest' or CREST_MARK.search(text[:4000]):
        return _brief(crest_result(path, text, code))
    output = read_any(text, path)
    found = (program(text) or output.program or '').lower()
    kind = kind or next((k for k in ('orca', 'gaussian', 'psi4', 'xtb', 'crest', 'mopac', 'gamess', 'nwchem')
                         if k in found), 'orca')
    energy = output.final_energy[1] if output.final_energy else (output.energies[-1] if output.energies else None)
    freqs = [m.frequency for m in (output.modes or ()) if abs(m.frequency) > 1e-6]
    summary = {
        'file': str(path), 'program': output.program, 'normal_exit': output.normal_exit,
        'optimization_converged': output.optimization_converged if output.steps else None,
        'scf_failed': output.scf_failed,
        'energy_hartree': energy, 'correlated_energy': output.final_energy, 'heat_of_formation_kcal': output.heat_of_formation,
        'steps': len(output.steps or ()), 'atoms': len(output.geometry.atoms) if output.geometry else None,
        'frequencies_cm1': freqs[:12], 'imaginary_frequencies': sum(1 for f in freqs if f < 0),
        'notes': list(output.notes or ()),
    }
    if output.geometry is not None:
        summary['geometry_xyz'] = output.geometry.xyz() if hasattr(output.geometry, 'xyz') else None
    # the geometry of the frequencies, as the tab «Термохимия» of Spectrum takes it (MOPAC turns the molecule for FORCE)
    vibrated = getattr(output, 'vibration_geometry', None) or output.geometry
    if output.frequencies and vibrated is not None:
        try:  # as the queue of Sextant does it (batch.py): σ of the point group, 298.15 K, 1 atm
            from modules.spectrum.analysis import thermo

            sigma = 1
            try:
                from modules.compass.chemistry.symmetry import analyze

                point = analyze(vibrated)
                sigma = thermo.symmetry_number(point.get('name', '') if 'err' not in point else '')
            except Exception:  # noqa: BLE001 — no point group: σ = 1
                sigma = 1
            # no total energy (MOPAC: a heat of formation) — the corrections only, H and G stay None. The scheme of S
            # is that of the program (ORCA: quasi-RRHO), G as the program printed it when it did (thermo.standard,
            # 0.249.39: it was pure RRHO — 5.8 kcal/mol off ORCA for a floppy complex)
            summary['thermochemistry_hartree'] = thermo.standard(text, vibrated, output.frequencies, energy, sigma)
        except (ValueError, ZeroDivisionError) as exc:
            summary['thermochemistry_hartree'] = {'error': str(exc)}
    experiment = _experiment(output)  # a molecule of the course, or one found before in CCCBDB: next to experiment
    if experiment is not None:
        summary['experiment'] = experiment
    if getattr(output, 'shieldings', None):  # NMR: the isotropic shielding of each nucleus, ppm (not a shift)
        summary['nmr_shielding_ppm'] = [{'atom': x.atom, 'element': x.element, 'isotropic': x.isotropic,
                                         'anisotropy': x.anisotropy} for x in output.shieldings]
    if getattr(output, 'hyperfine', None):  # a radical: A_iso of each nucleus, MHz (%eprnmr … { aiso })
        summary['hyperfine_mhz'] = [{'atom': i, 'nucleus': nucleus, 'a_iso': value} for i, nucleus, value in output.hyperfine]
    if 'PATH SUMMARY' in text:  # NEB-CI: the images, the barrier, the saddle point
        from modules.spectrum.readers import orca_neb

        found_path = orca_neb.read_path(text)
        if found_path is not None:
            band = path.with_name(path.stem + '_MEP_trj.xyz')
            if band.is_file():
                found_path = orca_neb.with_trajectory(found_path, band.read_text(encoding='utf-8', errors='replace'))
                found_path['trajectory_file'] = str(band)
            summary['reaction_path'] = found_path
    if output.absorption:
        summary['excitations'] = [{'state': e.state, 'nm': e.wavelength, 'ev': e.energy_ev, 'f': e.fosc,
                                   'multiplicity': e.multiplicity} for e in list(output.absorption)[:10]]
    if summary['imaginary_frequencies'] and output.normal_exit:  # a saddle where a minimum was wanted (doctor §2.5)
        calc = calculation(without_path(settings))
        remedy = doctor.imaginary(kind, text, calc, path)
        if remedy is not None:
            moved = doctor.displaced(text, path)
            if moved is not None:  # xtb's modes come from its g98.out: the title of that file is «Gaussian»
                from dataclasses import replace as _replace

                moved = _replace(moved, title=f'{summary.get("program") or kind}: moved along the imaginary mode')
            summary['remedies'] = [{'what': remedy.what, 'why': remedy.why, 'repeat': remedy.label,
                                    'changes': remedy.changes, 'start_xyz': moved.xyz() if moved is not None else None}]
    if not output.normal_exit or output.scf_failed or (output.steps and output.optimization_converged is False):
        calc = calculation(without_path(settings))
        summary['problems'] = [{'what': what, 'why': why} for what, why in runner.diagnose(kind, text, code)]
        summary['remedies'] = [{'what': r.what, 'why': r.why, 'repeat': r.label, 'changes': r.changes,
                                'last_geometry': r.last_geometry} for r in doctor.examine(kind, text, code, calc)]
    return _brief(summary)


HARTREE_KCAL = 627.509474  # kcal/mol per hartree (CODATA 2018, as modules/spectrum)
CREST_MARK = re.compile(r'Conformer-Rotamer Ensemble Sampling Tool|C R E S T')


def crest_result(path, text, code=None):
    """CREST is no program of an energy but a search: its log (crest.out) and the conformers it kept
    (crest_conformers.xyz next to it, the energies in hartree on the comment lines) — the conformers, lowest first,
    their energies above the lowest, the geometry of the lowest, and the problems Sextant knows (its energy window of
    0 in CREST 3.0.2 on macOS keeps one conformer, crest-lab/crest#431)."""
    from modules.compass.chemistry import conformers as cf
    from modules.sextant import runner

    version = re.search(r'Version\s+(\d+(?:\.\d+)+)', text)
    summary = {'file': str(path), 'program': 'CREST' + (f' {version.group(1)}' if version else ''),
               'normal_exit': 'CREST terminated normally' in text}
    ensemble = Path(path).parent / 'crest_conformers.xyz'
    if ensemble.is_file():
        found = [(e, m) for m, e in cf.read_ensemble(ensemble.read_text(encoding='utf-8', errors='replace'))
                 if e is not None]
        found.sort(key=lambda pair: pair[0])
        if found:
            lowest = found[0][0]
            summary.update(conformers=len(found), energy_hartree=lowest, atoms=len(found[0][1].atoms),
                           relative_kcal=[round((e - lowest) * HARTREE_KCAL, 3) for e, _ in found[:20]],
                           geometry_xyz=found[0][1].xyz(), ensemble=str(ensemble))
    problems = runner.diagnose('crest', text, code if code is not None else (0 if summary['normal_exit'] else None))
    if problems and (not summary['normal_exit'] or runner.crest_window_broken(text)):
        summary['problems'] = [{'what': what, 'why': why} for what, why in problems]
    return summary


from azimuth.headless_queue import QueueJobs  # noqa: E402 — queues, waiting, the journal (0.354.0)
from azimuth.headless_registry import RegistryJobs  # noqa: E402 — the jobs of a server and QTAIM across a restart
from azimuth.headless_batch import BatchJobs  # noqa: E402 — many calculations to a server, at most N at once
from azimuth.headless_limit import LimitJobs  # noqa: E402 — the time limit of a server: an extension, a restart
from azimuth.headless_chain import ChainJobs  # noqa: E402 — stages one after another, each from the geometry before


SENT_WAIT = 60.0  # s a call that sends a calculation waits for the number of its job in the queue of the server


class Jobs(BatchJobs, ChainJobs, RegistryJobs, LimitJobs, QueueJobs):
    """The jobs started by this process: calculations of this computer and runs of tools/test.py; with a journal
    (headless_queue.journal_path) — those of an earlier process too."""

    def __init__(self, python=None, journal=None):
        self.jobs = {}
        self.python = python or sys.executable
        self.counter = 0
        self.journal = journal
        self._journal_restore()

    def _id(self, kind):
        self.counter += 1
        return f'{kind[0]}{self.counter}-{time.strftime("%H%M%S")}'

    def start_calculation(self, kind, spec, settings=None, root=None, program=None, configured=None, qtaim=None,
                          queue=None):
        from modules.sextant import runner

        from azimuth import headless_ghosts
        from azimuth.core import INTERACTION_TASK

        made, calc, neb, ghosts, fragment_a = _request(kind, spec, settings)
        if calc.task == INTERACTION_TASK:  # five single points one after another, then ΔE, BSSE, ΔE(CP)
            started = self.start_queue(headless_ghosts.items(made, calc, settings, fragment_a), calc.cores, root=root,
                                       configured=configured)
            return {**started, 'queue': True,
                    'note': 'the counterpoise queue: AB, A and B in the basis of AB, A, B — its status and its result '
                            '(interaction: dE, bsse, dE_cp) by this job id'}
        found = Path(program) if program else runner.find_program(kind, (configured or {}).get(kind))
        if kind == 'xtb' and getattr(calc, 'xtb_method', '') == 'gxtb' and not program:
            # 0.374.1: the xtb of g-xTB (grimme-lab/g-xtb) — the xtb of conda-forge takes «--gxtb» silently and
            # computes GFN2-xTB (water: −5.0705 Eh instead of −76.4376), labelled g-xTB
            from modules.sextant import install_tools

            found = install_tools.gxtb_program()
            if found is None:
                raise ValueError('g-xTB is not installed (install_tools: gxtb)')
        if found is None:
            raise ValueError(f'{kind} is not found on this computer (programs() lists what is)')
        mpirun = runner.find_mpirun(found) if kind == 'orca' and calc.cores > 1 else None
        spec_ = runner.prepare(kind, found, made, calc, (), Path(root) if root else runner.default_jobs_root(),
                               mpirun=mpirun, neb=neb,
                               text=headless_ghosts.text(kind, made, calc, ghosts) if ghosts else None)
        job = runner.Job(spec_)
        job.start()
        ident = self._id('calculation')
        self.jobs[ident] = {'kind': 'calculation', 'program': kind, 'job': job, 'spec': spec_, 'settings': settings,
                            'started': time.time(), 'queue': queue}
        self._journal_calculation(ident, self.jobs[ident])
        out = {'job': ident, 'folder': str(spec_.folder), 'output': str(spec_.output)}
        if qtaim:
            out['qtaim'] = self._qtaim_after(ident, qtaim)
        return out

    def start_crystal(self, kind, spec, settings=None, root=None, tools_root=None):
        """A calculation of a crystal in Quantum ESPRESSO or CP2K on this computer (azimuth/headless_crystal.py)."""
        from azimuth import headless_crystal
        from modules.sextant import runner

        prepared = headless_crystal.prepare(kind, spec, settings, tools_root)
        spec_ = headless_crystal.job(prepared, root, tools_root)
        job = runner.Job(spec_)
        job.start()
        ident = self._id('calculation')
        self.jobs[ident] = {'kind': 'calculation', 'program': kind, 'job': job, 'spec': spec_, 'settings': settings,
                            'started': time.time()}
        return {'job': ident, 'folder': str(spec_.folder), 'output': str(spec_.output), 'task': prepared.task,
                'atoms': prepared.atoms,
                'files': [name for name, _, _ in prepared.steps], 'processes': prepared.processes}

    # -- a server (azimuth/headless_server.py: the key only, the limits, the journal) ----------------------------------
    def start_server(self, kind, spec, settings=None, store=None, server=None, cores=None, memory_mb=None, hours=None,
                     root=None, opener=None, interval=10.0, qtaim=None):
        """One calculation of ORCA or MOPAC sent to the server of a profile of Sextant; the cores and the memory are
        those of the call (within what is free there), not those of settings."""
        from azimuth import headless_server

        from azimuth import headless_ghosts
        from azimuth.core import INTERACTION_TASK

        made, calc, neb, ghosts, _ = _request(kind, spec, settings)
        if calc.task == INTERACTION_TASK:
            raise ValueError(f'{INTERACTION_TASK}: a queue of this computer (azimuth_run). On a server — its five '
                             'single points one by one: the pair, each molecule with "ghosts" (the atoms of the '
                             'other), each molecule alone')
        if qtaim and kind != 'orca':
            raise ValueError('qtaim: only for ORCA (its orbitals by orca_2mkl)')
        job, plan, profile = headless_server.send(kind, made, calc, store, server, cores, memory_mb, hours, root, opener,
                                                  interval, neb=neb,
                                                  text=headless_ghosts.text(kind, made, calc, ghosts) if ghosts else None)
        out = self._watch_server(job, kind, settings, root, profile.title(), plan)
        if qtaim:
            out['qtaim'] = self._qtaim_after(out['job'], qtaim)
        return out

    def start_crystal_server(self, kind, spec, settings=None, store=None, server=None, cores=None, memory_mb=None,
                             hours=None, root=None, opener=None, interval=10.0, tools_root=None):
        """A calculation of a crystal in Quantum ESPRESSO or CP2K sent to the server of a profile of Sextant
        (headless_server.send_crystal); the cores and the memory are those of the call, not those of settings."""
        from azimuth import headless_crystal, headless_server

        prepared = headless_crystal.prepare(kind, spec, settings, tools_root)
        job, plan, profile = headless_server.send_crystal(prepared, store, server, cores, memory_mb, hours, root, opener,
                                                          interval, tools_root)
        out = self._watch_server(job, kind, settings, root, profile.title(), plan)
        out.update(task=prepared.task, atoms=prepared.atoms, files=[name for name, _, _ in prepared.steps])
        return out

    def resume_server(self, folder, store=None, root=None, opener=None, interval=10.0, ident=None, settings=None):
        """A calculation sent from here before this process was restarted, watched again (nothing is sent again)."""
        from azimuth import headless_server

        folder = str(Path(str(folder)).expanduser())
        known = next((k for k, v in self.jobs.items() if v['kind'] == 'server' and str(v['spec'].folder) == folder), None)
        if known is not None:
            return {'job': known, 'folder': folder, 'watched': 'already'}
        job = headless_server.resume(folder, store, root, opener, interval)
        return self._watch_server(job, job.spec.kind, settings, root, job.profile.title(), None, ident=ident)

    def _watch_server(self, job, kind, settings, root, title, plan, ident=None):
        restored = ident is not None  # watched again after a restart: its id and its row of the journal are kept
        ident = ident or self._id('server')
        self.jobs[ident] = {'kind': 'server', 'program': kind, 'job': job, 'spec': job.spec, 'settings': settings,
                            'started': time.time(), 'root': root, 'server': title}
        if not restored:
            self._note_server(ident, self.jobs[ident])
        # the end goes into the journal when the watcher ends, asked or not (the status asked only then wrote it, and a
        # calculation nobody asked about stayed «open»)
        from azimuth import headless_server

        def note_end():
            job.join()
            code = job.poll()
            if code is None:
                return  # not watched (no thread): nothing is known of its end
            try:
                headless_server.ended(root, job.spec.folder, job.state, code)
            except OSError:
                pass

        import threading

        threading.Thread(target=note_end, name='azimuth-server-end', daemon=True).start()
        out = {'job': ident, 'server': title, 'folder': str(job.spec.folder), 'output': str(job.spec.output)}
        if plan is not None:
            out.update(cores=plan.processes, memory_mb_per_process=plan.maxcore, waits_in_queue=bool(plan.queued))
            # 0.382.0: the answer says whether the calculation reached the queue. The upload and sbatch are done by
            # the watcher after this call returned, and the call said «sent» whatever became of them — a calculation
            # was lost that way without a line anywhere (the owner, 2026-12-17: «молча не запустился»)
            deadline = time.time() + SENT_WAIT
            while time.time() < deadline and getattr(job, 'state', 'queued') in ('new', 'sending') and job.poll() is None:
                time.sleep(0.2)
            number = getattr(job, 'job_id', None)
            if job.poll() is not None and not number and getattr(job, 'state', '') not in ('done',):
                why = getattr(job, 'message', '') or getattr(job, 'state', '')
                self.jobs[ident]['not_sent'] = why
                raise ValueError(f'the calculation was not sent to {title}: {why} (its folder here: {job.spec.folder})')
            out['in_queue'] = bool(number)
            if number:
                out['server_job'] = str(number)
            else:
                out['note'] = (f'still being sent after {SENT_WAIT:g} s ({getattr(job, "message", "")}): '
                               'azimuth_status of this job says when it is in the queue or why not')
        return out

    def _server_status(self, ident, entry, lines):
        from azimuth import headless_server
        from modules.sextant import runner

        job = entry['job']
        code = job.poll()
        text = job.text(limit=4_000_000) or ''
        cycles, energy = runner.progress(entry['program'], text, entry['spec'].folder)
        out = {'job': ident, 'where': entry['server'], 'state': job.state, 'message': job.message, 'slurm_job': job.job_id,
               'exit_code': code, 'seconds': round(time.time() - entry['started']), 'cycles': cycles,
               'last_energy_hartree': energy, 'folder': str(entry['spec'].folder), 'tail': runner.tail(text, min(lines, 60))}
        if entry.get('qtaim'):
            out['qtaim'] = dict(entry['qtaim'])
        left = getattr(job, 'time_left', None)
        if code is None and left is not None:  # 0.387.0 (headless_limit §2.1)
            from modules.sextant import cluster

            out['time_left_s'] = left
            if cluster.near_limit(left, getattr(job, 'time_limit', None)):
                out['near_limit'] = True
                out['next'] = ('the server ends the job at its limit: azimuth_server_extend asks for more time (SLURM '
                               'grants it to its administrator only); after the end azimuth_server_restart takes the '
                               'calculation up from its orbitals and last geometry')
        if getattr(job, 'timed_out', False):
            out['timed_out'] = True
            out['next'] = (f'azimuth_server_restart {{"job": "{ident}", "hours": <more>}} — the same calculation from '
                           'the orbitals and the last geometry it saved')
        if code is not None:
            headless_server.ended(entry['root'], entry['spec'].folder, job.state, code)
            try:
                out['result'] = result(entry['spec'].output, entry['program'], entry['settings'], code)
            except (OSError, ValueError) as exc:
                if code == 0:  # a failed run: its message says why; «no recognisable sections» only confused it
                    out['result'] = {'error': str(exc)}
        return out

    def tests_command(self, profile, area=None, options=()):
        """The arguments of tools/test.py for a profile; ValueError for anything not allowed."""
        if profile not in PROFILES:
            raise ValueError(f'profile is one of {", ".join(PROFILES)}')
        if profile == 'area' and not (area and re.fullmatch(r'[\w\-]+', area)):
            raise ValueError('area: the name of an area of tools/test.py list')
        options = [str(o) for o in options or ()]
        bad = [o for o in options if not SAFE_OPTIONS.match(o)]
        if bad:
            raise ValueError(f'not allowed: {bad}')
        args = [self.python, str(ROOT / 'tools' / 'test.py'), profile] + ([area] if profile == 'area' else [])
        return args + ((['--'] + options) if options else [])

    def start_tests(self, profile, area=None, options=()):
        args = self.tests_command(profile, area, options)
        folder = ROOT / 'artifacts' / 'mcp'
        folder.mkdir(parents=True, exist_ok=True)
        ident = self._id('tests')
        log = folder / f'{ident}.log'
        handle = open(log, 'w', encoding='utf-8')
        # a session of its own: a stop ends tools/test.py and the pytest it started together
        group = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {'start_new_session': True}
        process = subprocess.Popen(args, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT,
                                   env={**os.environ, 'PYTHONUNBUFFERED': '1', 'PYTHONIOENCODING': 'utf-8'}, **group)
        self.jobs[ident] = {'kind': 'tests', 'process': process, 'log': log, 'handle': handle, 'args': args[1:],
                            'started': time.time()}
        return {'job': ident, 'log': str(log), 'command': ' '.join(args[1:])}

    def start_qtaim(self, paths, out_folder, cores=7, metals=True, server=None, hours=None, after=None, resume=None,
                    slurm_job=None, ident=None):
        """QTAIM of ORCA outputs (azimuth/headless_qtaim.py) — a process of its own, its log as that of the tests, the
        tables in out_folder. On this computer the QTAIM jobs go one after another (a queue: the owner's rule — one
        calculation at a time on 7 cores); server — its Multiwfn in one SLURM job (azimuth/headless_qtaim_server.py),
        started at once (it mostly waits). after — the calculation it follows (the step «qtaim» of azimuth_run)."""
        paths = [str(Path(p).expanduser()) for p in (paths or [])]
        if resume:  # a job of the server sent before: watched again, nothing sent (0.380.0)
            from azimuth import headless_qtaim_server

            resume = str(Path(resume).expanduser())
            known = headless_qtaim_server.record_of(resume)
            if not Path(resume).is_dir():
                raise ValueError(f'resume: no folder {resume}')
            paths = paths or [str(p) for p in known.get('paths') or []]
            out_folder = out_folder or known.get('out_folder') or str(Path(resume).parent)
            server = server if server is not None else (known.get('server') or '')
        if not paths:
            raise ValueError('paths: no output of ORCA given' + (' (this job has no record of them: give them again)'
                                                                 if resume else ''))
        if not out_folder:
            raise ValueError('out_folder: the folder for the tables is needed')
        out = Path(out_folder).expanduser()
        missing = [p for p in paths if not Path(p).is_file()]
        if missing:
            raise ValueError('no such file: ' + ', '.join(missing))
        if server is not None:
            from azimuth import headless_qtaim_server

            for p in paths:
                headless_qtaim_server.remote_of(p)  # ValueError: not a calculation of a server
        folder = ROOT / 'artifacts' / 'mcp'
        folder.mkdir(parents=True, exist_ok=True)
        ident = ident or self._id('qtaim')
        log = folder / f'{ident}.log'
        module = 'azimuth.headless_qtaim_server' if server is not None else 'azimuth.headless_qtaim'
        args = [self.python, '-m', module, '--out', str(out), '--cores', str(max(1, int(cores)))]
        args += ([] if metals else ['--no-metals'])
        if server is not None:
            args += (['--server', str(server)] if server else []) + (['--hours', str(int(hours))] if hours else [])
            args += (['--resume', resume] if resume else []) + (['--slurm-job', str(int(slurm_job))] if slurm_job else [])
        args += paths
        entry = {'kind': 'qtaim', 'process': None, 'log': log, 'handle': None, 'out': out, 'paths': paths,
                 'started': time.time(), 'args': args, 'where': 'server' if server is not None else 'here',
                 'after': after}
        self.jobs[ident] = entry
        self._note_qtaim(ident, entry)
        if server is not None:
            self._launch(entry)
            return {'job': ident, 'log': str(log), 'out_folder': str(out), 'files': len(paths), 'where': 'server'}
        log.write_text('в очереди QTAIM этого компьютера\n', encoding='utf-8')
        ahead = self._qtaim_waiting()
        self._qtaim_queue().put(ident)
        return {'job': ident, 'log': str(log), 'out_folder': str(out), 'files': len(paths), 'where': 'here',
                'ahead_in_queue': ahead}

    def _launch(self, entry):
        handle = open(entry['log'], 'w', encoding='utf-8')
        group = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {'start_new_session': True}
        entry['process'] = subprocess.Popen(entry['args'], cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT,
                                            env={**os.environ, 'PYTHONUNBUFFERED': '1', 'PYTHONIOENCODING': 'utf-8'},
                                            **group)
        entry['handle'], entry['began'] = handle, time.time()
        self._note_qtaim_pid(entry)
        return entry['process']

    def _qtaim_waiting(self):
        return sum(1 for v in self.jobs.values() if v['kind'] == 'qtaim' and v.get('where') == 'here'
                   and (v['process'] is None and not v.get('stopped') or v['process'] is not None
                        and v['process'].poll() is None))

    def _qtaim_queue(self):
        import queue
        import threading

        if getattr(self, '_queue', None) is None:
            self._queue = queue.Queue()
            threading.Thread(target=self._qtaim_worker, name='azimuth-qtaim-queue', daemon=True).start()
        return self._queue

    def _qtaim_worker(self):
        while True:
            ident = self._queue.get()
            entry = self.jobs.get(ident)
            if entry is None or entry.get('stopped'):
                continue
            try:
                self._launch(entry).wait()
            except OSError as exc:
                entry['error'] = str(exc)
            finally:
                if entry.get('handle') is not None:
                    entry['handle'].close()

    def _qtaim_after(self, ident, options):
        """The step «qtaim» of a calculation: when it ends normally, QTAIM of its output — here (the queue) or by
        Multiwfn of the server it ran on; the job of that QTAIM in the status of the calculation."""
        import threading

        entry = self.jobs[ident]
        options = dict(options) if isinstance(options, dict) else {}
        where = options.get('where') or ('server' if entry['kind'] == 'server' else 'here')
        if where not in ('here', 'server') or (where == 'server' and entry['kind'] != 'server'):
            raise ValueError("qtaim.where: 'here' or, for a calculation of a server, 'server'")
        if entry.get('program') != 'orca':
            raise ValueError('qtaim: only for ORCA (its orbitals by orca_2mkl)')
        entry['qtaim'] = {'state': 'waiting', 'where': where}
        self._note_after(ident, options, entry['qtaim'])

        def note(state):
            entry['qtaim'] = state
            self._note_after(ident, options, state)

        def follow():
            from modules.sextant import runner

            job = entry['job']
            while job.poll() is None:
                time.sleep(5)
            text = job.text(limit=4_000_000) or ''
            if not runner.finished_normally('orca', text, job.poll()):
                note({'state': 'skipped', 'where': where, 'reason': 'the calculation did not end normally'})
                return
            output = Path(entry['spec'].output)
            out = Path(options.get('out_folder') or output.parent / 'qtaim').expanduser()
            try:
                found = self.start_qtaim([output], out, options.get('cores') or (8 if where == 'server' else 7),
                                         options.get('metals', True) is not False,
                                         server=(entry.get('server') or '') if where == 'server' else None,
                                         after=ident)
            except (OSError, ValueError) as exc:
                note({'state': 'failed', 'where': where, 'reason': str(exc)})
                return
            note({'state': 'started', 'where': where, 'job': found['job'], 'out_folder': str(out)})

        waiting = dict(entry['qtaim'])
        threading.Thread(target=follow, name='azimuth-qtaim-after', daemon=True).start()
        return waiting

    def _qtaim_status(self, ident, entry, lines):
        from azimuth import headless_qtaim

        process = entry['process']
        code = process.poll() if process is not None else None
        text = entry['log'].read_text(encoding='utf-8', errors='replace') if entry['log'].is_file() else ''
        if process is None:
            state = 'stopped' if entry.get('stopped') else 'failed' if entry.get('error') else 'queued'
        else:
            # 0.380.2: a job that analysed none of its molecules is failed, one that missed some says so
            state = ('running' if code is None else 'done' if code == 0 else 'stopped' if entry.get('stopped')
                     else 'finished_with_failures' if code == headless_qtaim.SOME_FAILED else 'failed')
        done = len(re.findall(r'^  [✓✗]', text, re.M))  # the line of its outcome for every file finished
        there = re.findall(r'^  на сервере готово (\d+) из (\d+)', text, re.M)  # while the job of the server counts
        out = {'job': ident, 'state': state, 'where': entry.get('where', 'here'), 'exit_code': code,
               'seconds': round(time.time() - entry['started']), 'progress': f'{done}/{len(entry["paths"])}',
               'out_folder': str(entry['out']), 'tail': '\n'.join(text.splitlines()[-lines:])}
        if there and not done:
            out['progress'] = f'{there[-1][0]}/{there[-1][1]}'
            out['progress_note'] = 'counted on the server; the tables are made here after the download'
        if entry.get('after'):
            out['after'] = entry['after']
        if state == 'queued':
            out['ahead_in_queue'] = sum(1 for k, v in self.jobs.items() if k != ident and v['kind'] == 'qtaim'
                                        and v.get('where') == 'here' and not v.get('stopped')
                                        and (v['process'] is None and v['started'] < entry['started']
                                             or v['process'] is not None and v['process'].poll() is None))
        found = entry['out'] / headless_qtaim.RESULT
        if code in (0, headless_qtaim.SOME_FAILED, headless_qtaim.ALL_FAILED) and found.is_file():
            try:
                out['result'] = json.loads(found.read_text(encoding='utf-8'))
            except (OSError, ValueError) as exc:
                out['result'] = {'error': str(exc)}
            errors = {Path(m.get('path', '')).name: m['error'] for m in (out['result'].get('molecules') or [])
                      if isinstance(m, dict) and m.get('error')}
            if errors:
                out['errors'] = errors
        return out

    def status(self, ident, lines=40):
        entry = self.jobs.get(ident)
        if entry is None:
            raise ValueError(f'no job {ident!r}; jobs: {", ".join(self.jobs) or "none"}')
        elapsed = round(time.time() - entry['started'])
        if entry['kind'] == 'tests':
            code = entry['process'].poll()
            text = entry['log'].read_text(encoding='utf-8', errors='replace')
            state = 'running' if code is None else 'passed' if code == 0 else 'stopped' if entry.get('stopped') else 'failed'
            out = {'job': ident, 'state': state,
                   'exit_code': code, 'seconds': elapsed, 'tail': '\n'.join(text.splitlines()[-lines:])}
            summary = re.findall(r'artifacts/tests/[^\s]+', text)
            if code is not None and summary:
                out['artifacts'] = summary[-1]
            return out
        if entry['kind'] == 'qtaim':
            return self._qtaim_status(ident, entry, lines)
        if entry['kind'] == 'tools':  # an installation or a removal of programs (azimuth/headless_install.py)
            from azimuth import headless_install

            return headless_install.status(ident, entry, lines)
        if entry['kind'] in ('queue', 'restored_queue'):
            return self._queue_status(ident, entry, lines)
        if entry['kind'] == 'server_batch':
            return self._batch_status(ident, entry, lines)
        if entry['kind'] == 'chain':
            return self._chain_status(ident, entry, lines)
        if entry['kind'] == 'task':
            return self._task_status(ident, entry)
        if entry['kind'] == 'restored':
            return self._restored_status(ident, entry, lines)
        if entry['kind'] == 'restored_task':
            return self._restored_task_status(ident, entry)
        if entry['kind'] == 'server':
            return self._server_status(ident, entry, lines)
        from modules.sextant import runner

        job = entry['job']
        code = job.poll()
        text = job.text(limit=4_000_000) or ''
        cycles, energy = runner.progress(entry['program'], text, entry['spec'].folder)
        state = 'running' if code is None else ('done' if runner.finished_normally(entry['program'], text, code)
                                                else 'stopped' if job.stopped else 'failed')
        out = {'job': ident, 'state': state, 'exit_code': code, 'seconds': elapsed, 'cycles': cycles,
               'last_energy_hartree': energy, 'folder': str(entry['spec'].folder),
               'tail': runner.tail(text, min(lines, 60))}
        if entry.get('qtaim'):
            out['qtaim'] = dict(entry['qtaim'])
        if code is not None:
            try:
                out['result'] = result(entry['spec'].output, entry['program'], entry['settings'], code)
            except (OSError, ValueError) as exc:
                if code == 0:  # a failed run: its message says why; «no recognisable sections» only confused it
                    out['result'] = {'error': str(exc)}
        return out

    def stop(self, ident):
        entry = self.jobs.get(ident)
        if entry is None:
            raise ValueError(f'no job {ident!r}')
        if entry['kind'] in ('queue', 'restored_queue'):
            return self._queue_stop(ident, entry)
        if entry['kind'] == 'server_batch':
            self._journal_write({'event': 'batch_stopped', 'job': ident})
            return self._batch_stop(ident, entry)
        if entry['kind'] == 'chain':
            self._journal_write({'event': 'chain_stopped', 'job': ident})
            return self._chain_stop(ident, entry)
        if entry['kind'] in ('task', 'restored_task'):  # a function in a thread: it ends by itself
            return {'job': ident, 'stopping': False, 'note': 'an analysis cannot be stopped; it ends by itself'}
        if entry['kind'] == 'restored':  # a calculation of an earlier server: its process group, by its id
            from azimuth.headless_queue import _alive

            if _alive(entry.get('pid')) and os.name != 'nt':
                import signal

                try:
                    os.killpg(int(entry['pid']), signal.SIGTERM)
                except OSError:
                    pass
            return {'job': ident, 'stopping': True}
        if entry['kind'] in ('tests', 'qtaim', 'tools'):
            process = entry['process']
            entry['stopped'] = True
            if process is not None and process.poll() is None:
                if os.name == 'nt':
                    from modules.sextant import runner

                    runner.kill_tree(process.pid) or process.terminate()
                else:
                    import signal

                    try:
                        os.killpg(process.pid, signal.SIGTERM)  # tools/test.py and its pytest
                    except OSError:
                        process.terminate()
        else:
            entry['job'].stop()
        return {'job': ident, 'stopping': True}

    def statuses(self, idents, lines=5):
        """The short state of several jobs at once (headless_brief.brief); a job not known — its row says so."""
        from azimuth import headless_brief

        out = []
        for ident in idents or []:
            try:
                out.append(headless_brief.brief(self.status(str(ident), lines)))
            except ValueError as exc:
                out.append({'job': str(ident), 'error': str(exc).split(';')[0]})
        return out

    def listing(self, text='', since='', kind=''):
        from azimuth import headless_brief

        return headless_brief.chosen(self._listing(), text, since, kind)

    def _listing(self):
        return [{'job': k, 'kind': v['kind'], 'seconds': round(time.time() - v['started']),
                 'started': time.strftime('%Y-%m-%d %H:%M', time.localtime(v['started'])),
                 **({'title': Path(str(v['spec'].folder)).name} if v.get('spec') is not None else {}),
                 **({'not_reconnected': self.reconnect_errors[k]} if (self.reconnect_errors or {}).get(k) else {}),
                 **({'where': v.get('where'), 'out_folder': str(v['out'])} if v['kind'] == 'qtaim' else {}),
                 **({'server': v['server'], 'folder': str(v['spec'].folder)} if v['kind'] == 'server' else {}),
                 **({'folder': v['folder'], 'program': v['program']} if v['kind'] == 'restored' else {}),
                 **({'program': v['program'], 'folder': str(v['spec'].folder)} if v['kind'] == 'calculation' else {}),
                 **({'positions': len(v['items'])} if v['kind'] in ('queue', 'restored_queue', 'server_batch') else {}),
                 **({'stages': len(v['stages']), 'where': v['where']} if v['kind'] == 'chain' else {}),
                 **({'task': v['name']} if v['kind'] in ('task', 'restored_task') else {}),
                 **({'queue': v['queue']} if v.get('queue') else {})}
                for k, v in self.jobs.items()]


def dumps(value):
    return json.dumps(value, ensure_ascii=False, indent=1, default=str)
