"""Queues, waiting and the journal of the jobs of azimuth/headless.py (0.354.0): what a language model asked for in
tools/azimuth_mcp.py without polling by sleep and without losing a job when the server is restarted.

§1 PURPOSE
    The owner, 2026-12-07: «хочу больше возможностей в MCP сервере» — «очередь и ожидание». Batches of calculations
    on the user's Mac run one after another on 7 cores (his rule); the client of the model reconnects now and then,
    and a new server process knew none of the jobs started before (a calculation of H2CO was lost, 2026-12-07).
§2 RULES
    1. A queue (start_queue) is a list of calculations of this computer run strictly one after another — the next
       starts when the one before ended (normally or not); cores of an item not given — QUEUE_CORES. Its id is a job
       ('queue'): the status lists every position (waiting | running | done | failed | stopped | cancelled) with the
       job of the calculation; stop stops the running one and cancels the rest.
    2. wait(id, seconds) blocks until the job (a calculation, a queue, the tests, QTAIM, a server) is no longer
       running, at most WAIT_LIMIT seconds, polling every POLL seconds (0.356.2: 150 — the bridge to the Mac closes a
       call of about 2.5–3 minutes with «Connection closed»; 600 cut the waits of 2026-12-07);
       it answers the status, with 'waited' and 'timed_out'.
    3. The journal (JOURNAL beside the folder of the calculations, one JSON line per event) keeps the calculations and
       the queues started here: their id, program, folder, output, settings, the process id. A new server reads it:
       a calculation of an earlier process is a job again ('restored') — running while its process lives, then done or
       failed by its output; a queue of an earlier process shows its positions, and resume_queue goes on with those
       never started after the one still running ends. Only Jobs given a journal write one (the tests do not touch
       the user's folder).
    4. (0.356.2) The tasks (start_task: the analyses of the wavefunction) go into the journal too — the start with the
       request of the client and the server process, the end with the result or the reason. A task of an earlier
       process is a job again ('restored_task'): done or failed as its end says; running while that server process
       lives (another session of the client has its own); else 'lost' — the process ended before the task (the
       owner, 2026-12-07: the ESP of 15-crown-5 vanished twice as «jobs: none» — the bridge to the Mac restarted the
       server), with the request to start it again. Never a silent «no job».
§3 INTERFACE
    JOURNAL_NAME; journal_path() -> Path; QueueJobs (a mixin of headless.Jobs): start_queue(items, cores=QUEUE_CORES,
    root=None, configured=None, after=None) (after(index, child job) when a position ended), start_task(name,
    function, kwargs, request=None) — a function in a thread as a job (0.356.0; journalled 0.356.2), resume_queue(ident), wait(ident, seconds=None), _journal_write(entry),
    _journal_restore().
§7 TESTS tests/core/test_headless.py::test_a_queue_runs_one_after_another_and_is_waited_for,
    ::test_the_jobs_of_an_earlier_server_are_restored, ::test_a_task_of_an_earlier_server_is_done_or_lost.
"""

import json
import os
import threading
import time
from pathlib import Path

QUEUE_CORES = 7
WAIT_LIMIT = 150
WAIT_DEFAULT = 120
POLL = 2.0
JOURNAL_NAME = 'mcp-jobs.jsonl'
KEEP = 300  # the last entries read back
LOST = ('процесс сервера Азимута закончился раньше задания (перезапуск MCP-сервера или обрыв моста до компьютера); '
        'результата нет — запустите заново с тем же запросом (retry)')
RUNNING = ('running', 'queued', 'waiting', 'sending', 'new', 'offline', 'reconnecting')  # a job not yet ended (a server: all but done)


def journal_path():
    from modules.sextant import runner

    return runner.default_jobs_root().parent / JOURNAL_NAME


def _task_end(record):
    return {'state': record.get('state'), 'result': record.get('result'), 'error': record.get('error'),
            'finished': record.get('finished')}


def _alive(pid):
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
    except (OSError, ValueError):
        return False
    return True


class QueueJobs:
    journal = None

    # -- the journal -------------------------------------------------------------------------------------------------
    def _journal_write(self, record):
        if self.journal is None:
            return
        try:
            Path(self.journal).parent.mkdir(parents=True, exist_ok=True)
            with open(self.journal, 'a', encoding='utf-8') as handle:
                handle.write(json.dumps(dict(record, time=time.time()), ensure_ascii=False, default=str) + '\n')
        except OSError:
            pass  # the journal helps; a calculation never fails for it

    def _journal_calculation(self, ident, entry):
        job = entry['job']
        self._journal_write({'event': 'calculation', 'job': ident, 'program': entry['program'],
                             'folder': str(entry['spec'].folder), 'output': str(entry['spec'].output),
                             'settings': entry.get('settings'), 'started': entry['started'],
                             'pid': getattr(job.process, 'pid', None), 'queue': entry.get('queue')})

    def _journal_restore(self):
        """The calculations and the queues of the journal not known to this process (rule 3)."""
        if self.journal is None or not Path(self.journal).is_file():
            return 0
        try:
            lines = Path(self.journal).read_text(encoding='utf-8', errors='replace').splitlines()[-KEEP:]
        except OSError:
            return 0
        restored = 0
        for line in lines:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            ident = record.get('job')
            if not ident or ident in self.jobs and self.jobs[ident].get('kind') not in ('restored', 'restored_queue'):
                continue
            if record.get('event') == 'calculation':
                self.jobs[ident] = {'kind': 'restored', 'program': record.get('program'),
                                    'folder': record.get('folder'), 'output': record.get('output'),
                                    'settings': record.get('settings'), 'started': record.get('started') or time.time(),
                                    'pid': record.get('pid'), 'queue': record.get('queue')}
                restored += 1
            elif record.get('event') == 'queue':
                self.jobs[ident] = {'kind': 'restored_queue', 'items': record.get('items') or [],
                                    'cores': record.get('cores') or QUEUE_CORES, 'root': record.get('root'),
                                    'started': record.get('started') or time.time(), 'children': {}}
                restored += 1
            elif record.get('event') == 'task':
                self.jobs[ident] = {'kind': 'restored_task', 'name': record.get('name'), 'request': record.get('request'),
                                    'server_pid': record.get('server_pid'),
                                    'started': record.get('started') or time.time()}
                restored += 1
            elif record.get('event') == 'task_end' and ident in self.jobs:
                self.jobs[ident].update(_task_end(record))
            elif record.get('event') == 'position' and ident in self.jobs:
                self.jobs[ident].setdefault('children', {})[int(record['index'])] = record.get('child')
        records = []
        for line in lines:  # the jobs of a server and of QTAIM (headless_registry, 0.382.0)
            try:
                records.append(json.loads(line))
            except ValueError:
                continue
        if hasattr(self, 'restore_batches'):
            restored += self.restore_batches(records)
        if hasattr(self, 'restore_chains'):
            restored += self.restore_chains(records)
        if hasattr(self, 'restore_registry'):
            restored += self.restore_registry(records)
            for ident in getattr(self, '_servers', {}):  # their ids are taken: a new job never repeats one
                self.jobs.setdefault(ident, {'kind': 'restored', 'program': self._servers[ident].get('program'),
                                             'folder': self._servers[ident].get('folder'),
                                             'output': self._servers[ident].get('output'),
                                             'settings': self._servers[ident].get('settings'),
                                             'started': self._servers[ident].get('started') or time.time(),
                                             'pid': None, 'queue': None, 'server': self._servers[ident].get('server'),
                                             'awaiting_reconnect': True})
        numbers = [int(k.split('-')[0][1:]) for k in self.jobs if k[:1].isalpha() and k.split('-')[0][1:].isdigit()]
        self.counter = max([self.counter, *numbers])  # a new id never repeats one restored
        return restored

    def _restored_status(self, ident, entry, lines):
        from azimuth import headless
        from modules.sextant import runner

        output = Path(entry['output'] or '')
        text = runner._read_end(output, 4_000_000) if output.is_file() else ''
        running = _alive(entry.get('pid'))
        cycles, energy = runner.progress(entry['program'], text, output.parent)
        state = 'running' if running else ('done' if runner.finished_normally(entry['program'], text, 0) else 'failed')
        out = {'job': ident, 'state': state, 'restored': True, 'exit_code': None if running else '?',
               'seconds': round(time.time() - entry['started']), 'cycles': cycles, 'last_energy_hartree': energy,
               'folder': entry['folder'], 'tail': runner.tail(text, min(lines, 60))}
        if entry.get('awaiting_reconnect'):  # a calculation of a server not yet watched again (headless_registry)
            why = (getattr(self, 'reconnect_errors', None) or {}).get(ident)
            out['state'] = 'not_reconnected' if why else 'reconnecting'
            out['note'] = ('sent to a server before this process started; ' + (
                f'it could not be watched again: {why} — azimuth_server_resume with its folder tries once more' if why
                else 'the connection to the server is being opened'))
            return out
        if not running and output.is_file():
            try:
                out['result'] = headless.result(output, entry['program'], entry.get('settings'),
                                                0 if state == 'done' else None)
            except (OSError, ValueError) as exc:
                out['result'] = {'error': str(exc)}
        return out

    # -- a queue -----------------------------------------------------------------------------------------------------
    def start_queue(self, items, cores=QUEUE_CORES, root=None, configured=None, after=None):
        """Calculations one after another (rule 1); items — [{program, molecule, settings?}]."""
        from azimuth import headless

        if not isinstance(items, list) or not items:
            raise ValueError('a queue is a list of calculations: [{"program", "molecule", "settings"}, …]')
        checked = []
        for number, item in enumerate(items, 1):
            if not isinstance(item, dict) or 'program' not in item or 'molecule' not in item:
                raise ValueError(f'item {number}: {{"program", "molecule", "settings"}} is needed')
            settings = dict(item.get('settings') or {})
            settings.setdefault('cores', int(cores))
            headless.preview(item['program'], item['molecule'], settings)  # every input written before the first runs
            checked.append({'program': item['program'], 'molecule': item['molecule'], 'settings': settings,
                            'title': item.get('title') or item['molecule'].get('title', ''),
                            **({'role': item['role']} if item.get('role') else {})})  # a counterpoise queue
        ident = self._id('queue')
        entry = {'kind': 'queue', 'items': checked, 'cores': cores, 'root': str(root) if root else None,
                 'started': time.time(), 'children': {}, 'stopped': False, 'configured': configured,
                 'after': after}
        self.jobs[ident] = entry
        self._journal_write({'event': 'queue', 'job': ident, 'items': checked, 'cores': cores,
                             'root': entry['root'], 'started': entry['started']})
        self._queue_thread(ident, entry, 0)
        return {'job': ident, 'positions': len(checked)}

    def resume_queue(self, ident):
        """The positions of a queue of an earlier server never started, after the one still running (rule 3)."""
        entry = self.jobs.get(ident)
        if entry is None or entry['kind'] != 'restored_queue':
            raise ValueError(f'{ident!r} is not a queue of an earlier server (azimuth_jobs lists the jobs)')
        children = entry.get('children') or {}
        start = max(children) + 1 if children else 0
        entry.update(kind='queue', stopped=False, configured=None)
        last = children.get(start - 1) if children else None
        self._queue_thread(ident, entry, start, last)
        return {'job': ident, 'from_position': start + 1, 'positions': len(entry['items'])}

    def _queue_thread(self, ident, entry, start, waiting_for=None):
        def run():
            if waiting_for:  # a calculation of the earlier server still running: the next one after it
                while self._running(waiting_for) and not entry.get('stopped'):
                    time.sleep(POLL)
            for index in range(start, len(entry['items'])):
                if entry.get('stopped'):
                    break
                item = entry['items'][index]
                try:
                    started = self.start_calculation(item['program'], item['molecule'], item['settings'],
                                                     root=entry.get('root'), configured=entry.get('configured'),
                                                     queue=ident)
                except (OSError, ValueError) as exc:
                    entry.setdefault('errors', {})[index] = str(exc)
                    continue
                child = started['job']
                entry['children'][index] = child
                self._journal_write({'event': 'position', 'job': ident, 'index': index, 'child': child})
                while self._running(child):
                    time.sleep(POLL)
                if entry.get('after') is not None:  # e.g. the result recorded in its project (headless_projects)
                    try:
                        entry['after'](index, child)
                    except Exception as exc:  # noqa: BLE001 — the queue goes on; the reason is in its status
                        entry.setdefault('after_errors', {})[index] = f'{type(exc).__name__}: {exc}'
            entry['finished'] = time.time()

        thread = threading.Thread(target=run, name=f'azimuth-queue-{ident}', daemon=True)
        entry['thread'] = thread
        thread.start()

    def _running(self, child):
        try:
            return self.status(child, 1)['state'] in RUNNING
        except ValueError:
            return False

    def _queue_status(self, ident, entry, lines):
        positions = []
        for index, item in enumerate(entry['items']):
            child = (entry.get('children') or {}).get(index)
            row = {'position': index + 1, 'program': item['program'], 'title': item.get('title', ''),
                   'task': (item.get('settings') or {}).get('task', '')}
            if item.get('role'):
                row['role'] = item['role']
            if child is not None:
                try:
                    found = self.status(child, 3)
                except ValueError:
                    found = {'state': 'unknown'}
                row.update(job=child, state=found.get('state'), folder=found.get('folder'))
                brief = found.get('result') or {}
                if isinstance(brief, dict) and brief.get('energy_hartree') is not None:
                    row['energy_hartree'] = brief['energy_hartree']
            elif (entry.get('errors') or {}).get(index):
                row.update(state='failed', error=entry['errors'][index])
            else:
                row['state'] = 'cancelled' if entry.get('stopped') else 'waiting'
            positions.append(row)
        alive = entry.get('thread') is not None and entry['thread'].is_alive()
        if entry['kind'] == 'restored_queue':
            state = 'interrupted' if any(p['state'] == 'waiting' for p in positions) else 'done'
        elif alive:
            state = 'running'
        else:
            state = 'stopped' if entry.get('stopped') else 'done' if all(
                p['state'] == 'done' for p in positions) else 'finished_with_failures'
        out = {'job': ident, 'state': state, 'seconds': round(time.time() - entry['started']), 'positions': positions}
        from azimuth import headless_ghosts

        found = headless_ghosts.summary(positions)  # the counterpoise queue (0.379.0): ΔE, BSSE, ΔE(CP)
        if found is not None:
            out['interaction'] = found
        if entry.get('after_errors'):
            out['after_errors'] = {str(k + 1): v for k, v in entry['after_errors'].items()}
        if entry['kind'] == 'restored_queue' and state == 'interrupted':
            out['note'] = 'the server was restarted: azimuth_run_queue with resume = this id goes on with the rest'
        return out

    def _queue_stop(self, ident, entry):
        entry['stopped'] = True
        for child in (entry.get('children') or {}).values():
            if self._running(child):
                self.stop(child)
        return {'job': ident, 'stopping': True}

    # -- a task of this process (a picture, a map, an analysis of Multiwfn) --------------------------------------------
    def start_task(self, name, function, kwargs=None, request=None):
        """function(**kwargs) in a thread of its own — a job 'task': running, then done with its result or failed
        with the reason (0.356.0: the analyses of the wavefunction of tools/azimuth_mcp.py); the start and the end in
        the journal, request — what the client asked, to start it again (rule 4)."""
        ident = self._id('wavefunction')
        entry = {'kind': 'task', 'name': name, 'started': time.time(), 'state': 'running'}
        self.jobs[ident] = entry
        self._journal_write({'event': 'task', 'job': ident, 'name': name, 'request': request,
                             'started': entry['started'], 'server_pid': os.getpid()})

        def run():
            end = {}
            try:
                end['result'] = function(**(kwargs or {}))
                end['state'] = 'done'
            except Exception as exc:  # noqa: BLE001 — the reason goes to the status
                end['error'] = f'{type(exc).__name__}: {exc}'
                end['state'] = 'failed'
            end['finished'] = time.time()
            # the journal first, the state of the job last (0.367.1): a waiter saw «failed» and a new server read the
            # journal before its end was there — «lost» (Linux of GitHub Actions, test_a_task_of_an_earlier_server…)
            self._journal_write({'event': 'task_end', 'job': ident, 'state': end['state'],
                                 'result': end.get('result'), 'error': end.get('error'), 'finished': end['finished']})
            state = end.pop('state')
            entry.update(end)
            entry['state'] = state

        threading.Thread(target=run, name=f'azimuth-task-{ident}', daemon=True).start()
        return {'job': ident, 'task': name}

    def _task_status(self, ident, entry):
        out = {'job': ident, 'task': entry['name'], 'state': entry['state'],
               'seconds': round((entry.get('finished') or time.time()) - entry['started'])}
        if entry['state'] == 'done':
            out['result'] = entry['result']
        elif entry['state'] == 'failed':
            out['error'] = entry['error']
        return out

    def _restored_task_status(self, ident, entry):
        """A task of an earlier process (rule 4): its end from the journal, read again while it has none."""
        if entry.get('state') is None and self.journal is not None:
            try:
                lines = Path(self.journal).read_text(encoding='utf-8', errors='replace').splitlines()[-KEEP:]
            except OSError:
                lines = []
            for line in reversed(lines):
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                if record.get('event') == 'task_end' and record.get('job') == ident:
                    entry.update(_task_end(record))
                    break
        out = {'job': ident, 'task': entry['name'], 'restored': True,
               'seconds': round((entry.get('finished') or time.time()) - entry['started'])}
        if entry.get('state') == 'done':
            return dict(out, state='done', result=entry.get('result'))
        if entry.get('state') == 'failed':
            return dict(out, state='failed', error=entry.get('error'))
        pid = entry.get('server_pid')
        if pid and int(pid) != os.getpid() and _alive(pid):
            return dict(out, state='running', note=f'идёт в другом процессе сервера (pid {pid}); его конец — в журнале')
        return dict(out, state='lost', error=LOST, retry=entry.get('request'))

    # -- waiting -----------------------------------------------------------------------------------------------------
    def wait(self, ident, seconds=None, clock=time.monotonic, sleep=time.sleep):
        """Block until the job no longer runs, at most WAIT_LIMIT seconds (rule 2)."""
        limit = WAIT_DEFAULT if seconds is None else max(1, min(int(seconds), WAIT_LIMIT))
        begin = clock()
        while True:
            found = self.status(ident)
            if found.get('state') not in RUNNING:
                return dict(found, waited=round(clock() - begin), timed_out=False)
            if clock() - begin >= limit:
                return dict(found, waited=round(clock() - begin), timed_out=True)
            sleep(POLL)
