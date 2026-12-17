"""The time limit of a calculation on a server: what is left, an extension, the calculation taken up again.

§1 PURPOSE
    The owner, 2026-12-17: «Лимит времени: предупреждение при приближении к лимиту SLURM, попытка продления,
    перезапуск с сохранённых орбиталей после снятия». A calculation sent with 4 h (headless_server.HOURS) was ended by
    SLURM at the limit and its state said only «ORCA завершилась с ошибкой».
§2 RULES
    1. While the job runs, its status has time_left_s (squeue %L) and near_limit: true when no more than
       cluster.NEAR_LIMIT_S or a tenth of the limit is left (cluster.near_limit); the message of the job says so too.
    2. extend(job, hours, opener): «scontrol update JobId=N TimeLimit+=H:00:00» with what the server answered. SLURM
       lets only its administrator raise a limit — an ordinary user is refused, and the answer says so and what is left
       to do: let the job end and take it up again.
    3. A job SLURM ended at its limit (squeue TIMEOUT, or «DUE TO TIME LIMIT» in slurm-N.out) has timed_out: true.
    4. restart_plan(folder, output, settings, title): the same calculation from where it stopped — the geometry of
       the last step (<name>.xyz ORCA writes at every step of an optimisation; else that of the input), the orbitals
       <name>.gbw as settings.guess (pre-basis.gbw when the job ended in the first stage of two); pre_basis is dropped
       — the orbitals are there. Only ORCA; a reaction path (NEB) is not taken up this way.
§3 INTERFACE
    LimitJobs — a mixin of headless.Jobs: extend_server(ident, hours, opener=None) -> dict;
    restart_server(ident, store=None, cores=None, memory_mb=None, hours=None, root=None, opener=None, interval=10.0)
    -> the answer of start_server with restarted_from, guess, geometry.
    restart_plan(folder, output, settings, title='') -> ({'xyz', 'title'}, settings, {'guess', 'geometry'});
    input_geometry(text) -> (lines «El x y z», the numbers of the ghost atoms).
§7 TESTS tests/core/test_headless_limit.py.
"""

import re
from pathlib import Path

_BLOCK = re.compile(r'^\*\s*xyz\s+-?\d+\s+\d+\s*\n(.*?)^\*', re.I | re.M | re.S)


def input_geometry(text):
    """The atoms of the last «* xyz … *» block of an ORCA input: the lines «El x y z» and the numbers (from 1) of the
    ghost atoms («O: x y z»). ValueError when the input has no such block."""
    blocks = _BLOCK.findall(text or '')
    if not blocks:
        raise ValueError('the input has no «* xyz» block of atoms')
    lines, ghosts = [], []
    for line in blocks[-1].splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        if parts[0].endswith(':'):
            ghosts.append(len(lines) + 1)
        lines.append(' '.join([parts[0].rstrip(':')] + parts[1:4]))
    if not lines:
        raise ValueError('the input has no atoms')
    return lines, ghosts


def _last_geometry(path, count):
    """The lines of the atoms of an XYZ file of count atoms, None when it is not such a file."""
    try:
        rows = path.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return None
    if len(rows) < count + 2 or rows[0].strip() != str(count):
        return None
    lines = [' '.join(row.split()[:4]) for row in rows[2:2 + count]]
    return lines if all(len(line.split()) == 4 for line in lines) else None


def restart_plan(folder, output, settings=None, title=''):
    from azimuth.core_orca import PRE_BASE

    folder, output = Path(folder), Path(output)
    settings = dict(settings or {})
    if any(settings.get(k) for k in ('neb_end', 'neb_guess')):
        raise ValueError('a reaction path is not taken up from its orbitals: send it again with more hours')
    stem = output.stem
    inp = folder / (stem + '.inp')
    if not inp.is_file():
        raise ValueError(f'no input {inp.name} in {folder}')
    lines, ghosts = input_geometry(inp.read_text(encoding='utf-8', errors='replace'))
    orbitals = next((p for p in (folder / (stem + '.gbw'), folder / (PRE_BASE + '.gbw')) if p.is_file() and p.stat().st_size),
                    None)
    if orbitals is None:
        raise ValueError(f'no orbitals in {folder} ({stem}.gbw): the calculation saved none before it ended — send it '
                         'again with more hours')
    geometry = 'input'
    last = _last_geometry(folder / (stem + '.xyz'), len(lines))
    if last is not None and [a.split()[0] for a in last] == [a.split()[0] for a in lines]:
        if last != lines:
            geometry = 'last step'
        lines = last
    settings.pop('pre_basis', None)
    settings['guess'] = str(orbitals)
    if ghosts and not settings.get('ghosts'):
        settings['ghosts'] = ghosts
    name = title or stem.split('_')[0]
    spec = {'xyz': f'{len(lines)}\n{name}\n' + '\n'.join(lines) + '\n', 'title': name}
    return spec, settings, {'guess': str(orbitals), 'geometry': geometry}


class LimitJobs:
    def _server_entry(self, ident):
        entry = self.jobs.get(ident)
        if entry is None:
            raise ValueError(f'no job {ident!r}; jobs: {", ".join(self.jobs) or "none"}')
        if entry['kind'] != 'server':
            raise ValueError(f'{ident} is not a calculation on a server')
        return entry

    def extend_server(self, ident, hours, opener=None):
        from azimuth import headless_server
        from modules.sextant import cluster

        entry = self._server_entry(ident)
        job = entry['job']
        if job.poll() is not None or not job.job_id:
            raise ValueError(f'{ident} is not in the queue of the server (state {job.state}): nothing to extend — '
                             'azimuth_server_restart takes an ended calculation up again')
        hours = int(hours)
        if not 1 <= hours <= headless_server.MAX_HOURS:
            raise ValueError(f'hours: from 1 to {headless_server.MAX_HOURS}')
        connection = (opener or headless_server.connect)(job.profile)  # its own login: the watcher keeps its own
        said = connection.run(cluster.extend_command(job.job_id, hours), timeout=30)
        text = '\n'.join(part.decode('utf-8', errors='replace') if isinstance(part, bytes) else str(part or '')
                         for part in (said.out, said.err)).strip()
        code = re.search(r'@code (-?\d+)', text)
        answer = re.sub(r'@code -?\d+', '', text).strip()
        out = {'job': ident, 'slurm_job': str(job.job_id), 'hours': hours, 'server_said': answer}
        if '@none' in text:
            raise ValueError('this server has no SLURM: its calculations have no time limit')
        out['extended'] = bool(code) and code.group(1) == '0' and 'denied' not in answer.lower()
        if not out['extended']:
            out['note'] = ('SLURM lets only its administrator raise the time limit of a job. Ask the administrator of '
                           f'the server (scontrol update JobId={job.job_id} TimeLimit+={hours}:00:00), or let the job '
                           'end: its orbitals and last geometry come back, and azimuth_server_restart takes it up from '
                           'them with more hours.')
        return out

    def restart_server(self, ident, store=None, cores=None, memory_mb=None, hours=None, root=None, opener=None,
                       interval=10.0):
        from azimuth import headless_server

        entry = self._server_entry(ident)
        job = entry['job']
        if job.poll() is None:
            raise ValueError(f'{ident} still runs (state {job.state}): stop it first (azimuth_stop) or let it end')
        if entry['program'] != 'orca':
            raise ValueError('only a calculation of ORCA is taken up from its orbitals')
        root = root if root is not None else entry.get('root')
        folder = str(entry['spec'].folder)
        title = next((row.get('title') for row in reversed(headless_server.journal(root))
                      if row.get('event') == 'sent' and row.get('folder') == folder and row.get('title')), '')
        spec, settings, used = restart_plan(folder, entry['spec'].output, entry.get('settings'), title)
        out = self.start_server('orca', spec, settings, store, entry.get('server'), cores, memory_mb, hours, root, opener,
                                interval)
        out.update(restarted_from=ident, **used)
        return out
