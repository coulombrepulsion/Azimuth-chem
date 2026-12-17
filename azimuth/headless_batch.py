"""Many calculations sent to a server by one call, at most N of them there at once (a mixin of headless.Jobs).

§1 PURPOSE
    The owner, 2026-12-17: «Я отправлял 20–30 расчётов отдельными вызовами. Нужен один вызов „список молекул ×
    настройки → сервер“ с параметром „не больше N одновременно“. На сервере без SLURM это заодно даст очередь».
§2 RULES
    1. start_server_batch(kind, items, settings, store, server, cores, memory_mb, hours, at_once, qtaim): items —
       [{'molecule', 'settings'?, 'title'?}]; the settings of an item are laid over the common ones. Every input is
       written before anything is sent (headless.preview): a wrong item refuses the whole batch.
    2. A thread sends the items in their order by Jobs.start_server — each a job of a server of its own (watched,
       journalled, stopped as any other) — and holds the next one while at_once of them have not ended. A refusal for
       the lack of free cores (a server without SLURM) is waited out while others of the batch still run; any other
       refusal is the error of that position, and the batch goes on.
    3. The batch is a job ('server_batch'): its status lists the positions (waiting | the state of its calculation |
       failed with the reason | cancelled) and counts them; stop cancels what was not sent and, with running=True of
       the entry, leaves the calculations already there (they are stopped one by one by their ids).
    4. It is written to the journal of the jobs ('server_batch', 'batch_position') and taken up after a restart by
       reconnect_batches(store): the positions sent are known by their jobs, the rest are sent.
§3 INTERFACE
    BatchJobs: start_server_batch(…) -> {'job', 'positions', 'at_once'}; _batch_status(ident, entry, lines);
    _batch_stop(ident, entry); restore_batches(records); reconnect_batches(store, opener=None) -> [ids].
§7 TESTS tests/core/test_headless_batch.py.
"""

import threading
import time

AT_ONCE = 4
PAUSE = 5.0  # s between the looks at the calculations of a batch
NO_ROOM = ('no cores to take', 'at most', 'are not known to have ended')  # refusals that pass when others end


class BatchJobs:
    def start_server_batch(self, kind, items, settings=None, store=None, server=None, cores=None, memory_mb=None,
                           hours=None, at_once=AT_ONCE, qtaim=None, root=None, opener=None, interval=10.0, pause=PAUSE):
        from azimuth import headless

        if not isinstance(items, list) or not items:
            raise ValueError('items: a list of {"molecule", "settings"?, "title"?}')
        try:
            at_once = int(at_once)
        except (TypeError, ValueError):
            raise ValueError('at_once: a number of calculations') from None
        if at_once < 1:
            raise ValueError('at_once: at least 1')
        checked = []
        for number, item in enumerate(items, 1):
            if not isinstance(item, dict) or not item.get('molecule'):
                raise ValueError(f'item {number}: {{"molecule", "settings"?, "title"?}} is needed')
            own = {**(settings or {}), **(item.get('settings') or {})}
            molecule = dict(item['molecule'])
            if item.get('title'):
                molecule['title'] = item['title']
            try:
                headless.preview(kind, molecule, own)  # every input written before the first is sent
            except ValueError as exc:
                raise ValueError(f'item {number} ({item.get("title") or molecule.get("title") or "untitled"}): {exc}') from None
            checked.append({'molecule': molecule, 'settings': own, 'title': molecule.get('title', '')})
        ident = self._id('batch')
        entry = {'kind': 'server_batch', 'program': kind, 'items': checked, 'at_once': at_once, 'server': server,
                 'cores': cores, 'memory_mb': memory_mb, 'hours': hours, 'qtaim': qtaim,
                 'root': str(root) if root else None, 'started': time.time(), 'children': {}, 'errors': {},
                 'stopped': False}
        self.jobs[ident] = entry
        self._journal_write({'event': 'server_batch', 'job': ident, **{k: entry[k] for k in (
            'program', 'items', 'at_once', 'server', 'cores', 'memory_mb', 'hours', 'qtaim', 'root', 'started')}})
        self._batch_thread(ident, entry, store, opener, interval, pause)
        return {'job': ident, 'positions': len(checked), 'at_once': at_once,
                'note': 'the calculations are sent one by one, at most at_once of them on the server at a time; '
                        'azimuth_status of this job lists the positions with the job of each'}

    def _batch_running(self, entry):
        from azimuth.headless_queue import RUNNING

        count = 0
        for child in entry['children'].values():
            try:
                if self.status(child, 1).get('state') in RUNNING:
                    count += 1
            except ValueError:
                continue
        return count

    def _batch_thread(self, ident, entry, store, opener, interval, pause):
        def run():
            for index, item in enumerate(entry['items']):
                if index in entry['children'] or index in entry['errors']:
                    continue
                while not entry['stopped']:
                    if self._batch_running(entry) >= entry['at_once']:
                        time.sleep(pause)
                        continue
                    try:
                        sent = self.start_server(entry['program'], item['molecule'], item['settings'], store,
                                                 entry['server'], entry['cores'], entry['memory_mb'], entry['hours'],
                                                 entry['root'], opener, interval, qtaim=entry['qtaim'])
                    except (OSError, ValueError) as exc:
                        if any(mark in str(exc) for mark in NO_ROOM) and self._batch_running(entry):
                            time.sleep(pause)  # no room now: one of ours ends — then again
                            continue
                        entry['errors'][index] = str(exc)
                        self._journal_write({'event': 'batch_position', 'job': ident, 'index': index, 'error': str(exc)})
                        break
                    entry['children'][index] = sent['job']
                    self._journal_write({'event': 'batch_position', 'job': ident, 'index': index, 'child': sent['job']})
                    break
                if entry['stopped']:
                    break
            entry['sent_all'] = time.time()

        thread = threading.Thread(target=run, name=f'azimuth-batch-{ident}', daemon=True)
        entry['thread'] = thread
        thread.start()

    def _batch_status(self, ident, entry, lines):
        from azimuth.headless_queue import RUNNING

        positions, counts = [], {}
        for index, item in enumerate(entry['items']):
            row = {'position': index + 1, 'title': item.get('title', '')}
            child = entry['children'].get(index)
            if child is not None:
                try:
                    found = self.status(child, 1)
                except ValueError:
                    found = {'state': 'unknown'}
                row.update(job=child, state=found.get('state'), folder=found.get('folder'))
                energy = (found.get('result') or {}).get('energy_hartree') if isinstance(found.get('result'), dict) else None
                if energy is not None:
                    row['energy_hartree'] = energy
            elif index in entry['errors']:
                row.update(state='failed', error=entry['errors'][index])
            else:
                row['state'] = 'cancelled' if entry['stopped'] else 'waiting'
            counts[row['state']] = counts.get(row['state'], 0) + 1
            positions.append(row)
        alive = entry.get('thread') is not None and entry['thread'].is_alive()
        going = alive or any(p['state'] in RUNNING for p in positions if p.get('job'))
        state = ('running' if going and not (entry['stopped'] and not any(p['state'] in RUNNING for p in positions
                                                                          if p.get('job')))
                 else 'stopped' if entry['stopped'] else 'interrupted' if entry.get('restored') and counts.get('waiting')
                 else 'done' if all(p['state'] in ('done', 'finished') for p in positions) else 'finished_with_failures')
        return {'job': ident, 'state': state, 'seconds': round(time.time() - entry['started']),
                'at_once': entry['at_once'], 'server': entry.get('server'), 'counts': counts, 'positions': positions}

    def _batch_stop(self, ident, entry):
        entry['stopped'] = True  # what is on the server stays: each calculation is stopped by its own id
        return {'job': ident, 'stopping': True,
                'note': 'the positions not sent are cancelled; the calculations already on the server go on — stop '
                        'each by its job id'}

    # -- across a restart ------------------------------------------------------------------------------------------------
    def restore_batches(self, records):
        restored = 0
        for record in records:
            ident = record.get('job')
            if record.get('event') == 'server_batch' and ident and ident not in self.jobs:
                self.jobs[ident] = {'kind': 'server_batch', 'children': {}, 'errors': {}, 'stopped': False,
                                    'restored': True, **{k: record.get(k) for k in (
                                        'program', 'items', 'at_once', 'server', 'cores', 'memory_mb', 'hours', 'qtaim',
                                        'root')}, 'started': record.get('started') or time.time()}
                self.jobs[ident]['items'] = self.jobs[ident]['items'] or []
                self.jobs[ident]['at_once'] = self.jobs[ident]['at_once'] or AT_ONCE
                restored += 1
            elif record.get('event') == 'batch_position' and ident in self.jobs \
                    and self.jobs[ident].get('kind') == 'server_batch' and self.jobs[ident].get('restored'):
                index = int(record.get('index', -1))
                if record.get('child'):
                    self.jobs[ident]['children'][index] = record['child']
                elif record.get('error'):
                    self.jobs[ident]['errors'][index] = record['error']
            elif record.get('event') == 'batch_stopped' and ident in self.jobs:
                self.jobs[ident]['stopped'] = True
        return restored

    def reconnect_batches(self, store, opener=None, interval=10.0, pause=PAUSE):
        """The batches of an earlier process go on with the positions never sent."""
        taken = []
        for ident, entry in list(self.jobs.items()):
            if entry.get('kind') != 'server_batch' or not entry.get('restored') or entry.get('thread') is not None \
                    or entry.get('stopped'):
                continue
            if all(k in entry['children'] or k in entry['errors'] for k in range(len(entry['items']))):
                continue
            self._batch_thread(ident, entry, store, opener, interval, pause)
            taken.append(ident)
        return taken
