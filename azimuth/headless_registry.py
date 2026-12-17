"""The jobs of a server and of QTAIM kept across a restart of the MCP server (a mixin of headless.Jobs).

§1 PURPOSE
    The owner, 2026-12-17: «Задания не переживают перезапуск. Четыре раза Азимут забывал всё, что отправил: и
    расчёты, и анализ, и связку „после расчёта запустить анализ“. Нужен реестр заданий на диске и автоматическое
    переподключение при старте, включая отложенный анализ». The journal of headless_queue kept the calculations of
    this computer, the queues and the tasks; a calculation sent to a server, a QTAIM job and the step «qtaim» after a
    calculation were known to the process only.
§2 RULES
    1. Written to the journal of the jobs (headless_queue): 'server' — a calculation sent to a server (its id, folder
       here, program, settings, server); 'qtaim' — a QTAIM job (its id, where, the outputs, the folder of the tables,
       its log, the command) and 'qtaim_pid' when its process starts; 'qtaim_after' — the step «qtaim» of a
       calculation and what became of it (waiting | started | skipped | failed).
    2. A new process reads them (restore_registry, with the journal). A QTAIM job is a job again under its id: its
       process is a detached one and goes on by itself — Detached answers poll() by the process id and, when it has
       ended, by the lines of its log («Готово: таблицы», «Не получилось: N из M», «Ошибка:»); one that was waiting
       in the queue of this computer is put into the queue again.
    3. reconnect(store) — what needs the server, in a thread at the start: every calculation of rule 1 still open in
       the journal of the server (headless_server.active) is watched again under its old id (headless_server.resume:
       the same number in the queue, nothing sent again), and its step «qtaim» that was waiting waits again; one no
       longer open is a finished calculation read from its folder ('restored'). A QTAIM job of a server whose process
       died before its end is taken up from the record of its folder (headless_qtaim_server RECORD). What could not
       be done is kept in reconnect_errors and shown by the list of the jobs — never silently.
§3 INTERFACE
    RegistryJobs: _note_server(ident, entry), _note_qtaim(ident, entry), _note_qtaim_pid(entry), _note_after(ident,
    options, state), restore_registry(records), reconnect(store=None, opener=None) -> dict; Detached(pid, log).
§7 TESTS tests/core/test_headless_registry.py.
"""

import re
import time
from pathlib import Path

LOST = -1  # the exit code of a detached process that ended without saying how


class Detached:
    """A process of an earlier server known by its id and its log: poll() as subprocess.Popen."""

    def __init__(self, pid, log):
        self.pid, self.log = pid, Path(log)

    def poll(self):
        from azimuth.headless_queue import _alive

        if _alive(self.pid):
            return None
        try:
            text = self.log.read_text(encoding='utf-8', errors='replace')
        except OSError:
            return LOST
        failed = re.findall(r'^Не получилось: (\d+) из (\d+)', text, re.M)
        if failed:
            return 3 if failed[-1][0] == failed[-1][1] else 4
        if re.search(r'^Готово: таблицы', text, re.M):
            return 0
        return 2 if re.search(r'^Ошибка:', text, re.M) else LOST

    def terminate(self):
        import os
        import signal

        try:
            os.kill(int(self.pid), signal.SIGTERM)
        except (OSError, ValueError, TypeError):
            pass


class RegistryJobs:
    reconnect_errors = None

    # -- what is written -----------------------------------------------------------------------------------------------
    def _note_server(self, ident, entry):
        self._journal_write({'event': 'server', 'job': ident, 'program': entry.get('program'),
                             'folder': str(entry['spec'].folder), 'output': str(entry['spec'].output),
                             'settings': entry.get('settings'), 'server': entry.get('server'),
                             'root': str(entry['root']) if entry.get('root') else None, 'started': entry['started']})

    def _note_qtaim(self, ident, entry):
        self._journal_write({'event': 'qtaim', 'job': ident, 'where': entry.get('where'), 'out': str(entry['out']),
                             'paths': list(entry['paths']), 'log': str(entry['log']), 'args': list(entry['args']),
                             'after': entry.get('after'), 'started': entry['started']})

    def _note_qtaim_pid(self, entry):
        ident = next((k for k, v in self.jobs.items() if v is entry), None)
        if ident is not None and entry.get('process') is not None:
            self._journal_write({'event': 'qtaim_pid', 'job': ident, 'pid': getattr(entry['process'], 'pid', None)})

    def _note_after(self, ident, options, state):
        self._journal_write({'event': 'qtaim_after', 'job': ident, 'options': dict(options or {}), 'state': dict(state)})

    # -- what a new process takes back ------------------------------------------------------------------------------------
    def restore_registry(self, records):
        """The rows of the journal → the jobs (rule 2); what needs the server waits for reconnect (rule 3)."""
        self._servers, self._after = {}, {}
        found, pids = {}, {}
        for record in records:
            ident, event = record.get('job'), record.get('event')
            if not ident:
                continue
            if event == 'server':
                self._servers[ident] = record
            elif event == 'qtaim':
                found[ident] = record
            elif event == 'qtaim_pid':
                pids[ident] = record.get('pid')
            elif event == 'qtaim_after':
                self._after[ident] = record
        restored = 0
        for ident, record in found.items():
            if ident in self.jobs:
                continue
            entry = {'kind': 'qtaim', 'process': None, 'log': Path(record.get('log') or ''), 'handle': None,
                     'out': Path(record.get('out') or ''), 'paths': list(record.get('paths') or []),
                     'started': record.get('started') or time.time(), 'args': list(record.get('args') or []),
                     'where': record.get('where') or 'here', 'after': record.get('after'), 'restored': True}
            if pids.get(ident):
                entry['process'] = Detached(pids[ident], entry['log'])
            self.jobs[ident] = entry
            restored += 1
            if entry['process'] is None and entry['where'] == 'here' and entry['args']:
                entry['args'][0] = self.python  # waiting in the queue when the process ended: into the queue again
                self._qtaim_queue().put(ident)
        return restored

    def reconnect(self, store=None, opener=None):
        """Rule 3. Returns {'watched': [ids], 'finished': [ids], 'qtaim_resumed': [ids], 'errors': {id: why}}."""
        from azimuth import headless_qtaim_server, headless_server

        errors = self.reconnect_errors = {}
        out = {'watched': [], 'finished': [], 'qtaim_resumed': [], 'errors': errors}
        for ident, record in list(getattr(self, '_servers', {}).items()):
            if ident in self.jobs and not self.jobs[ident].get('awaiting_reconnect'):
                continue
            folder, root = record.get('folder'), record.get('root')
            try:
                still = folder in headless_server.active(root)
            except (OSError, ValueError):
                still = False
            if not still:  # ended while it was watched, or too old: read from its folder
                self.jobs[ident].pop('awaiting_reconnect', None)  # the calculation read from its folder ('restored')
                out['finished'].append(ident)
                continue
            try:
                self.resume_server(folder, store, root, opener, ident=ident, settings=record.get('settings'))
            except Exception as exc:  # noqa: BLE001 — the reason is kept and shown, the other jobs go on
                errors[ident] = f'{type(exc).__name__}: {exc}'
                continue
            out['watched'].append(ident)
            after = getattr(self, '_after', {}).get(ident)
            if after and (after.get('state') or {}).get('state') == 'waiting':
                try:
                    self._qtaim_after(ident, after.get('options') or {})
                except (OSError, ValueError) as exc:
                    errors[ident + ':qtaim'] = str(exc)
        for ident, entry in list(self.jobs.items()):  # a QTAIM job of a server that lost its process before the end
            if entry.get('kind') != 'qtaim' or not entry.get('restored') or entry.get('where') != 'server':
                continue
            process = entry.get('process')
            if process is not None and process.poll() != LOST:
                continue
            sent = sorted(p for p in Path(entry['out']).glob('qtaim-*') if (p / headless_qtaim_server.RECORD).is_file())
            if not sent:
                errors[ident] = 'the QTAIM job ended before it was sent to the server: start it again'
                continue
            try:
                self.start_qtaim(entry['paths'], str(entry['out']), server='', resume=str(sent[-1]), ident=ident,
                                 after=entry.get('after'))
            except (OSError, ValueError) as exc:
                errors[ident] = str(exc)
                continue
            out['qtaim_resumed'].append(ident)
        if hasattr(self, 'reconnect_batches'):  # the batches go on after their calculations are jobs again
            out['batches'] = self.reconnect_batches(store, opener)
        if hasattr(self, 'reconnect_chains'):  # 0.387.0: and the chains
            out['chains'] = self.reconnect_chains(store, opener)
        self._journal_write({'event': 'reconnect', 'job': 'registry', **{k: v for k, v in out.items()}})
        return out
