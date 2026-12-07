"""Projects and reactions for a language model (0.355.0): the projects of Compass and their molecules, molecules
added, the roles of a reaction, a project calculated by one protocol, and ΔG° and lg K of a reaction —
tools/azimuth_mcp.py (azimuth_projects, azimuth_project, azimuth_reaction).

§1 PURPOSE
    The owner, 2026-12-07 («проекты», «реакции и lg K»): what the window does with «Проект → Реакция из уравнения…»
    and «Константа равновесия…» (0.350.0–0.352.0) the model does without the window, by the same code
    (projects.py, project_reaction.py, reaction_input.py, modules/spectrum/analysis/reaction_constant.py).
§2 RULES
    1. projects(): the folders with a project.qcc under the folder of the projects (project_folders.projects_root),
       the newest first; project(path): its molecules — the name, the formula, the charge and multiplicity, the role
       and coefficient, the current result (state, energy, G, its output), or the newest attempt when none gave a
       result yet (last_attempt).
    2. A project is written through store.edit only: a project open for writing in a window of Azimuth is refused
       with its message (ProjectLocked) — nothing is written behind the window's back.
    3. add_molecules: {molecule (as headless.molecule), name, charge, multiplicity}; without a charge — from the input
       file, else advice.guess_state; the settings of the calculation (headless.calculation) are those of the entry.
    4. set_roles: {id or name: [role, coefficient]} or an equation (reaction_input.rows against the project): every
       molecule not named loses its role.
    5. run_project: the molecules asked (default: those of the reaction without a result, else all without one)
       calculated one after another by one protocol (headless_queue.start_queue), in the folder «calculations» of the
       project; each result is recorded in the project as an attempt when it ends (Project.record), as a calculation
       of the window would be.
    6. reaction(): the equation (text) with the outputs of its species {name: path}, or a project (its roles, unless
       the equation is given — then its names are found among the molecules of the project); the temperature, the
       standard state ('1M' | 'gas'), quasi-RRHO, water as the liquid, a reference reaction (lg K calculated, lg K
       measured), the measured lg K, a table along the temperature. With build and settings the species without an
       output are built (reaction_input.structure) and queued: the answer is the queue; called again with the outputs
       of its positions, it gives the constant.
§3 INTERFACE
    projects(root=None, text='', limit=50) -> [dict]; project(path) -> dict; add_molecules(path, items, settings=None)
    -> [id]; set_roles(path, roles=None, equation=None) -> dict; run_project(jobs, path, program, settings=None,
    ids=None, cores=7) -> dict; reaction(equation=None, outputs=None, project=None, temperature=298.15, standard='1M',
    qrrho=True, water=True, reference=None, measured=None, table=False, build=False, program='orca', settings=None,
    jobs=None, lookup=None) -> dict.
§7 TESTS tests/core/test_headless_projects.py.
"""

import time
from pathlib import Path
from uuid import uuid4

from azimuth import projects as store


def _path(path):
    path = Path(str(path)).expanduser()
    if path.is_dir():
        path = path / store.MANIFEST
    if not path.is_file():
        raise ValueError(f'no project at {path} (azimuth_projects lists them)')
    return path


def projects(root=None, text='', limit=50):
    from azimuth.project_folders import projects_root

    base = Path(root) if root else projects_root()
    if not base.is_dir():
        return []
    found = sorted({p for p in base.rglob(store.MANIFEST) if '.trash' not in p.parts},
                   key=lambda p: p.stat().st_mtime, reverse=True)
    out = []
    for manifest in found:
        if text and str(text).lower() not in manifest.parent.name.lower():
            continue
        try:
            project = store.Project.view(manifest)
        except (OSError, ValueError, KeyError):
            continue
        out.append({'path': str(manifest.parent), 'name': project.data.get('name') or manifest.parent.name,
                    'molecules': len(store.queueable(project)),
                    'modified': time.strftime('%Y-%m-%d %H:%M', time.localtime(manifest.stat().st_mtime))})
        if len(out) >= max(1, min(int(limit or 50), 300)):
            break
    return out


def project(path):
    from azimuth import project_reaction as pr

    view = store.Project.view(_path(path))
    molecules = []
    for entry in store.queueable(view):
        try:
            molecule, calc = view.read_structure(entry['structure'])
        except (KeyError, ValueError):
            molecule = calc = None
        role, coeff = pr.role_of(entry)
        row = {'id': entry['id'], 'name': entry['name'], 'kind': entry.get('kind', 'orca'),
               'formula': molecule.formula if molecule is not None else '', 'atoms': len(molecule.atoms) if molecule
               else 0, 'charge': calc.charge if calc else None, 'multiplicity': calc.multiplicity if calc else None,
               'task': calc.task if calc else '', 'method': f'{calc.method}/{calc.basis}' if calc else '',
               'role': role, 'coefficient': coeff if role else None, 'attempts': len(entry.get('attempts', []))}
        current = view.current(entry)
        if current:
            row['result'] = _attempt(view, current)
        elif entry.get('attempts'):  # none usable yet (running, failed, or nothing read): the newest one
            row['last_attempt'] = _attempt(view, entry['attempts'][-1])
        molecules.append(row)
    return {'path': str(view.path.parent), 'name': view.data.get('name', ''), 'mode': view.data.get('mode', 'single'),
            'molecules': molecules}


def _attempt(view, attempt):
    out = {k: attempt.get(k) for k in ('state', 'energy', 'gibbs', 'note') if attempt.get(k) not in (None, '')}
    if attempt.get('output'):
        try:
            out['output'] = str(view.absolute(attempt['output']))
        except ValueError:
            out['output'] = attempt['output']
    return out


def add_molecules(path, items, settings=None):
    from dataclasses import replace

    from azimuth import headless
    from modules.sextant.advice import guess_state

    if not isinstance(items, list) or not items:
        raise ValueError('molecules: [{"molecule": {…}, "name", "charge", "multiplicity"}, …]')
    made = []
    for number, item in enumerate(items, 1):
        if not isinstance(item, dict) or 'molecule' not in item:
            raise ValueError(f'item {number}: {{"molecule": …}} is needed')
        molecule, charge, multiplicity = headless.molecule(item['molecule'])
        guessed = guess_state(molecule)
        charge = item.get('charge', charge if charge is not None else guessed[0])
        multiplicity = item.get('multiplicity', multiplicity if multiplicity is not None else
                                (guessed[1] if charge == guessed[0] else 1 if molecule.electrons(charge) % 2 == 0
                                 else 2))
        calc = replace(headless.calculation(settings), charge=int(charge), multiplicity=int(multiplicity))
        calc.validate(molecule)
        name = str(item.get('name') or molecule.title or molecule.formula)
        made.append((replace(molecule, title=name), calc, name, item.get('program', 'orca')))
    ids = []
    with store.edit(_path(path)) as editing:
        for molecule, calc, name, kind in made:
            ids.append(editing.add(molecule, calc, kind, name)['id'])
    return ids


def _ident(view, key):
    found = [e for e in store.queueable(view) if e['id'] == key] or \
            [e for e in store.queueable(view) if e['name'] == key]
    if len(found) != 1:
        raise ValueError(f'no single molecule {key!r} in the project (by id or name)')
    return found[0]['id']


def set_roles(path, roles=None, equation=None):
    from azimuth import reaction_input

    manifest = _path(path)
    view = store.Project.view(manifest)
    note = ''
    if equation:
        from modules.spectrum.analysis.reaction_constant import parse

        rows, note = reaction_input.rows(parse(equation), view)
        missing = [r.name for r in rows if r.ident is None]
        if missing:
            raise ValueError(f'not in the project: {", ".join(missing)} — add them first (add_molecules)')
        wanted = {r.ident: (r.role, r.coefficient) for r in rows}
    else:
        if not isinstance(roles, dict) or not roles:
            raise ValueError('roles: {"id or name": ["reactant" | "product" | "ts", coefficient]}')
        wanted = {}
        for key, value in roles.items():
            role, coeff = (value, 1) if isinstance(value, str) else (value[0], value[1] if len(value) > 1 else 1)
            if role not in ('reactant', 'product', 'ts'):
                raise ValueError(f'{key}: the role is reactant, product or ts')
            wanted[_ident(view, key)] = (role, int(coeff))
    reaction_input.assign(manifest, wanted)
    return {'roles': len(wanted), 'note': note, 'project': project(manifest)}


def run_project(jobs, path, program='orca', settings=None, ids=None, cores=7, configured=None):
    from dataclasses import asdict

    from azimuth import project_reaction as pr

    manifest = _path(path)
    view = store.Project.view(manifest)
    entries = store.queueable(view)
    if ids:
        chosen = [view.entry(_ident(view, key)) for key in ids]
    else:
        unfinished = [e for e in entries if view.current(e) is None]
        in_reaction = [e for e in unfinished if pr.role_of(e)[0]]
        chosen = in_reaction or unfinished
    if not chosen:
        raise ValueError('nothing to calculate: every molecule of the project has a result (give ids to repeat)')
    items, records = [], []
    for entry in chosen:
        molecule, calc = view.read_structure(entry['structure'])
        own = {k: v for k, v in asdict(calc).items() if k in ('charge', 'multiplicity')}
        merged = {**(settings or {}), **own}
        items.append({'program': program, 'molecule': {'xyz': molecule.xyz(), 'title': entry['name']},
                      'settings': merged, 'title': entry['name']})
        records.append({'project': str(manifest), 'id': entry['id']})
    root = view.root / 'calculations'  # inside the project, as the window puts them (Project.record wants that)
    root.mkdir(parents=True, exist_ok=True)
    started = jobs.start_queue(items, cores, root=root, configured=configured,
                               after=lambda index, child: _record(jobs, records[index], child))
    return dict(started, molecules=[e['name'] for e in chosen])


def _record(jobs, where, child):
    """The result of a calculation of the queue as an attempt of its molecule (Project.record)."""
    from azimuth import headless

    entry = jobs.jobs.get(child)
    if entry is None or entry.get('kind') != 'calculation':
        return
    spec = entry['spec']
    state = jobs.status(child, 1)['state']
    calc = headless.calculation(entry.get('settings'))
    try:
        with store.edit(where['project']) as editing:
            molecule, _ = editing.read_structure(editing.entry(where['id'])['structure'])
            editing.record(where['id'], 'mcp-' + uuid4().hex[:10], molecule, calc, entry['program'],
                           'done' if state == 'done' else 'failed', spec.folder, spec.output)
    except ValueError as exc:  # the project open in a window (ProjectLocked): the queue goes on, the reason is kept
        jobs.jobs.setdefault(child, {})['record_error'] = str(exc)


def reaction(equation=None, outputs=None, project=None, temperature=298.15, standard='1M', qrrho=True, water=True,
             reference=None, measured=None, table=False, build=False, program='orca', settings=None, jobs=None,
             lookup=None, configured=None):
    from azimuth import project_reaction as pr
    from azimuth import reaction_input
    from modules.spectrum.analysis import reaction as rx
    from modules.spectrum.analysis import reaction_constant as rc

    problems = []
    if project:
        manifest = _path(project)
        view = store.Project.view(manifest)
        if equation:
            parsed = rc.parse(equation)
            outputs = dict(outputs or {})
            for nu, name in parsed.terms:
                if name in outputs:
                    continue
                found = [e for e in store.queueable(view) if e['name'] == name]
                current = view.current(found[0]) if len(found) == 1 else None
                if current and current.get('output'):
                    outputs[name] = str(view.absolute(current['output']))
            species = [rx.read_species(str(Path(outputs[n]).expanduser()), n) for _, n in parsed.terms if n in outputs]
            missing = [n for _, n in parsed.terms if n not in outputs]
        else:
            parsed, species, problems = pr.equilibrium(view)
            missing = []
    else:
        if not equation:
            raise ValueError('an equation, or a project with the roles of its molecules')
        parsed = rc.parse(equation)
        outputs = dict(outputs or {})
        missing = [name for _, name in parsed.terms if name not in outputs]
        species = [rx.read_species(str(Path(outputs[n]).expanduser()), n) for _, n in parsed.terms if n in outputs]
    if missing:
        if not build:
            raise ValueError(f'no output for: {", ".join(missing)} — give outputs {{name: path}}, or build=true with '
                             'settings to calculate them')
        if jobs is None or not settings:
            raise ValueError('build needs the settings of one protocol for all, e.g. {"method": "B3LYP", "basis": '
                             '"def2-TZVP", "dispersion": "D3BJ", "task": "Оптимизация + частоты"}')
        items = []
        for name in dict.fromkeys(missing):
            molecule, kind, charge, multiplicity = reaction_input.structure(name, name, lookup)
            items.append({'program': program, 'molecule': {'xyz': molecule.xyz(), 'title': name},
                          'settings': {**settings, 'charge': charge, 'multiplicity': multiplicity}, 'title': name,
                          'source': kind})
        started = jobs.start_queue([{k: v for k, v in i.items() if k != 'source'} for i in items],
                                   configured=configured)
        return {'queue': started['job'], 'building': [{'name': i['title'], 'source': i['source'],
                                                        'charge': i['settings']['charge'],
                                                        'multiplicity': i['settings']['multiplicity']} for i in items],
                'next': 'azimuth_wait the queue, then azimuth_reaction again with outputs {name: the output of its '
                        'position} (azimuth_status of the queue lists them)'}
    options = {'standard': standard, 'qrrho': bool(qrrho), 'liquid': None if water else {}}
    result = rc.evaluate(parsed, species, float(temperature), **options)
    reference = tuple(reference) if reference else None
    delta = {k: (None if v is None else round(v * rc.KCAL, 3)) for k, v in result.delta.items()}
    out = {'equation': parsed.text, 'temperature_K': result.temperature, 'standard': result.standard,
           'delta_kcal_mol': delta, 'delta_G_kJ_mol': round(result.delta['G'] * rc.KJ, 3),
           'minus_T_delta_S_kcal_mol': None if result.entropy is None else
           round(-result.temperature * result.entropy * rc.KCAL, 3),
           'lg_K': round(result.lg_k, 3), 'K': result.k, 'unit': result.unit, 'warnings': list(result.warnings),
           'left_out': problems, 'report': rc.report(result, parsed, measured, reference)}
    if reference:
        out['lg_K_corrected'] = round(rc.corrected(result, reference), 3)
    if measured is not None:
        out['lg_K_measured'] = measured
    if table:
        rows = rc.table(parsed, species, rc.TEMPERATURES, **options)
        out['table'] = [{'T_K': r.temperature, 'delta_G_kcal_mol': round(r.delta['G'] * rc.KCAL, 3),
                         'lg_K': round(r.lg_k, 3)} for r in rows]
    return out
