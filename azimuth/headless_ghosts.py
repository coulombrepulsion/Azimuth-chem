"""Ghost atoms and the counterpoise queue without the window (azimuth/headless.py, the MCP server).

§1 THEORY
    A ghost atom carries its basis functions but no nucleus and no electrons (ORCA «Sym : x y z»). The interaction
    energy of a pair with the counterpoise correction of Boys and Bernardi (Mol. Phys. 19, 553, 1970):
    ΔE(CP) = E_AB(AB) − E_A(AB) − E_B(AB); the uncorrected ΔE = E_AB − E_A − E_B; BSSE = ΔE(CP) − ΔE ≥ 0
    (modules/sextant/interaction.py).
§2 ALGORITHM
    from_xyz(spec): the lines «Sym: x y z» / «Sym : x y z» of an XYZ text are ghosts — the colon is taken away, their
    numbers kept. numbers(…): the setting ghosts — atom numbers from 1 — joined with those, checked. text(…): the
    input of ORCA with them (binding.input_text); the electrons counted are those of the real atoms. items(…): the
    five single points of the task «Энергия взаимодействия с BSSE (две молекулы)» for a queue: the pair, A and B in
    the basis of the pair, A and B alone; the two molecules — the parts of the structure by its bonds, or the atoms
    of A given (fragment_a). summary(rows): ΔE, BSSE, ΔE(CP) of the energies of the positions by their roles.
§3 APPLICATIONS
    headless.preview, Jobs.start_calculation, Jobs.start_server; headless_queue (the status of the queue).
§4 SPECIFICATION
    KEYS ('ghosts', 'fragment_a'); QUEUE_TASKS — the tasks of the window that are queues and are not run from here;
    from_xyz(spec) -> (spec, [0-based]); numbers(given, in_text, count) -> [0-based]; check(made, calc, ghosts);
    text(kind, made, calc, ghosts) -> str; items(made, calc, settings, fragment_a) -> [item of a queue with 'role'];
    summary(rows) -> None | dict.
§6 NOTES
    ORCA only. The pair of the counterpoise task: neutral, closed shells — as in the window.
§7 TESTS
    tests/core/test_headless_ghosts.py.
"""

import re

KEYS = ('ghosts', 'fragment_a')
HARTREE_KCAL = 627.5094740631
HARTREE_KJ = 2625.4996394799
_GHOST = re.compile(r'^(\s*[A-Za-z]{1,2})\s*:\s*(?=[-+.\d])')


def queue_tasks():
    from azimuth.core import CDA_TASK, FIELD_TASK, FUKUI_TASK

    return FUKUI_TASK, CDA_TASK, FIELD_TASK


def from_xyz(spec):
    """(the spec with plain lines, the 0-based atoms written as ghosts) — «O: 0 0 0» or «O : 0 0 0» in its XYZ."""
    if not isinstance(spec, dict) or not isinstance(spec.get('xyz'), str):
        return spec, []
    lines = spec['xyz'].strip().splitlines()
    ghosts = []
    for k, line in enumerate(lines[2:]):
        if _GHOST.match(line):
            lines[k + 2] = _GHOST.sub(r'\1 ', line)
            ghosts.append(k)
    return ({**spec, 'xyz': '\n'.join(lines)}, ghosts) if ghosts else (spec, [])


def numbers(given, in_text, count, name='ghosts'):
    """The 0-based atoms of the setting (numbers from 1: a list, or «1-3, 7») and of the text, sorted."""
    found = set(in_text or ())
    if given is not None:
        parts = re.split(r'[,\s]+', given.strip()) if isinstance(given, str) else given
        try:
            for part in parts:
                if isinstance(part, str) and '-' in part:
                    lo, hi = part.split('-', 1)
                    found.update(range(int(lo) - 1, int(hi)))
                elif part != '':
                    found.add(int(part) - 1)
        except (TypeError, ValueError):
            raise ValueError(f'{name}: atom numbers from 1, e.g. [4, 5, 6] or "4-6"') from None
    if any(not 0 <= k < count for k in found):
        raise ValueError(f'{name}: atom numbers from 1 to {count}')
    if len(found) >= count:
        raise ValueError(f'{name}: not every atom — some atoms have to stay real')
    return sorted(found)


def check(made, calc, ghosts):
    """The settings and the state of the real atoms: the charge and the multiplicity are theirs."""
    from dataclasses import replace

    from azimuth.core import Molecule, Z

    real = Molecule(made.title, tuple(a for k, a in enumerate(made.atoms) if k not in set(ghosts)), None)
    real.validate_state(calc.charge, calc.multiplicity)
    nuclear = sum(Z[made.atoms[k].symbol] for k in ghosts)
    replace(calc, charge=calc.charge + nuclear % 2).validate(made)  # the rest of the checks, with all the atoms


def text(kind, made, calc, ghosts):
    from modules.sextant import binding

    if kind != 'orca':
        raise ValueError('ghost atoms: ORCA only')
    return binding.input_text(kind, made, calc, ghosts)


def items(made, calc, settings, fragment_a=None):
    """The five positions of the counterpoise queue (each {'program', 'molecule', 'settings', 'title', 'role'})."""
    from azimuth.core import Molecule
    from modules.sextant import interaction

    count = len(made.atoms)
    if fragment_a is None:
        (a, mol_a), (b, mol_b) = interaction._parts(made, calc)
    else:
        a = numbers(fragment_a, (), count, 'fragment_a')
        if not a:
            raise ValueError('fragment_a: the atoms of molecule A, numbers from 1')
        if calc.charge != 0 or calc.multiplicity != 1:
            raise ValueError('the interaction energy is computed here for a neutral pair with closed shells')
        b = [k for k in range(count) if k not in set(a)]
        mol_a, mol_b = (Molecule(made.title, tuple(made.atoms[k] for k in part), None) for part in (a, b))
        for part in (mol_a, mol_b):
            part.validate_state(0, 1)
    title = made.title or made.formula
    base = {k: v for k, v in (settings or {}).items() if k not in KEYS and not k.startswith('neb_')}
    base.update(task='Энергия', charge=0, multiplicity=1)

    def one(role, name, molecule, ghosts=()):
        chosen = {**base, **({'ghosts': [k + 1 for k in ghosts]} if ghosts else {})}
        return {'program': 'orca', 'molecule': {'xyz': molecule.xyz(), 'title': name}, 'settings': chosen, 'title': name,
                'role': role}

    return [one('ab', f'{title} AB', made),
            one('a_ab', f'{title} A ({mol_a.formula}) in the basis of AB', made, b),
            one('b_ab', f'{title} B ({mol_b.formula}) in the basis of AB', made, a),
            one('a', f'{title} A ({mol_a.formula})', mol_a),
            one('b', f'{title} B ({mol_b.formula})', mol_b)]


def summary(rows):
    """ΔE, BSSE and ΔE(CP) of the positions of a counterpoise queue ({'role', 'energy_hartree'}); None for another
    queue; a number is None until its energies are there."""
    found = {row.get('role'): row.get('energy_hartree') for row in rows if row.get('role')}
    if not found:
        return None
    out = {'energies_hartree': {k: found.get(k) for k in ('ab', 'a_ab', 'b_ab', 'a', 'b')}}
    plain = cp = None
    if all(found.get(k) is not None for k in ('ab', 'a', 'b')):
        plain = found['ab'] - found['a'] - found['b']
    if all(found.get(k) is not None for k in ('ab', 'a_ab', 'b_ab')):
        cp = found['ab'] - found['a_ab'] - found['b_ab']
    for name, value in (('dE', plain), ('dE_cp', cp), ('bsse', None if plain is None or cp is None else cp - plain)):
        out[name + '_kcal'] = None if value is None else round(value * HARTREE_KCAL, 3)
        out[name + '_kj'] = None if value is None else round(value * HARTREE_KJ, 2)
    return out
