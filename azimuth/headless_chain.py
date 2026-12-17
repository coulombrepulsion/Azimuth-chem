"""A chain of calculations by one call: each takes the geometry the one before it found (a mixin of headless.Jobs).

§1 PURPOSE
    The owner, 2026-12-17: «Цепочка одним вызовом: „оптимизация на дешёвом уровне → single point полноэлектронный →
    анализ связей“». It was three calls with a wait and a copy of the geometry between them.
§2 RULES
    1. start_chain(molecule, stages, where, …): stages — [{'settings', 'program'? (orca), 'cores'?, 'memory_mb'?,
       'hours'?}], two or more; where — 'server' (Jobs.start_server) or 'here' (Jobs.start_calculation). The input of
       every stage is written with the first geometry before anything starts (headless.preview): a wrong stage
       refuses the whole chain. The charge and the multiplicity are those of the settings of each stage.
    2. A thread starts the stages in turn — each a job of its own (watched, journalled, stopped as any other) — and
       gives the next one the last geometry of the one before (result.geometry_xyz, the title kept). qtaim is the
       step after the last stage (Jobs._qtaim_after).
    3. A stage that did not end normally, or an optimisation that did not converge, ends the chain: state 'failed'
       with the stage and the reason; the stages after it are not started. A stage the server ended at its time
       limit says so (timed_out) — azimuth_server_restart takes that calculation up, the chain is then sent anew
       from its geometry.
    4. The chain is a job ('chain'): its status lists the stages (waiting | the state of its job | failed) with the
       energy of each and the state of the analysis ('finished_with_failures' — the stages are done, the analysis
       is not); stop ends the running stage and starts no more.
    5. It is written to the journal ('chain', 'chain_stage') and taken up after a restart (reconnect_chains): the
       stages started are known by their jobs, the rest go on.
§3 INTERFACE
    ChainJobs: start_chain(molecule, stages, where='server', store=None, server=None, cores=None, memory_mb=None,
    hours=None, qtaim=None, root=None, opener=None, interval=10.0, pause=PAUSE, configured=None) -> {'job', 'stages'};
    _chain_status(ident, entry, lines); _chain_stop(ident, entry); restore_chains(records);
    reconnect_chains(store, opener=None) -> [ids].
§7 TESTS tests/core/test_headless_chain.py.
"""

import threading
import time

PAUSE = 5.0  # s between the looks at the running stage
ENDED_WELL = ('done', 'finished')
NO_ANALYSIS = ('failed', 'skipped', 'stopped', 'finished_with_failures')  # the states of the step «qtaim» that gave no tables


class ChainJobs:
    def start_chain(self, molecule, stages, where='server', store=None, server=None, cores=None, memory_mb=None,
                    hours=None, qtaim=None, root=None, opener=None, interval=10.0, pause=PAUSE, configured=None):
        from azimuth import headless

        if where not in ('server', 'here'):
            raise ValueError("where: 'server' or 'here'")
        if not isinstance(stages, list) or len(stages) < 2:
            raise ValueError('stages: a list of two or more {"settings", "program"?, "cores"?, "memory_mb"?, "hours"?}')
        if not isinstance(molecule, dict):
            raise ValueError('a molecule is {"smiles": …}, {"xyz": …} or {"path": …}')
        made, charge, multiplicity = headless.molecule(molecule)
        first = {'xyz': made.xyz(), 'title': molecule.get('title') or made.title}
        own = {k: v for k, v in (('charge', charge), ('multiplicity', multiplicity)) if v is not None}  # of a SMILES
        checked = []
        for number, stage in enumerate(stages, 1):
            if not isinstance(stage, dict) or not isinstance(stage.get('settings'), dict):
                raise ValueError(f'stage {number}: {{"settings": {{…}}}} is needed')
            program = stage.get('program') or 'orca'
            settings = {**own, **stage['settings']}
            try:
                headless.preview(program, first, settings)  # every input written before the first starts
            except ValueError as exc:
                raise ValueError(f'stage {number}: {exc}') from None
            checked.append({'program': program, 'settings': settings,
                            **{k: stage.get(k) for k in ('cores', 'memory_mb', 'hours') if stage.get(k) is not None}})
        if qtaim and checked[-1]['program'] != 'orca':
            raise ValueError('qtaim: only after a stage of ORCA (its orbitals by orca_2mkl)')
        ident = self._id('links')
        entry = {'kind': 'chain', 'molecule': first, 'stages': checked, 'where': where, 'server': server, 'cores': cores,
                 'memory_mb': memory_mb, 'hours': hours, 'qtaim': qtaim, 'root': str(root) if root else None,
                 'started': time.time(), 'children': {}, 'failed': None, 'stopped': False}
        self.jobs[ident] = entry
        self._journal_write({'event': 'chain', 'job': ident, **{k: entry[k] for k in (
            'molecule', 'stages', 'where', 'server', 'cores', 'memory_mb', 'hours', 'qtaim', 'root', 'started')}})
        self._chain_thread(ident, entry, store, opener, interval, pause, configured)
        return {'job': ident, 'stages': len(checked), 'where': where,
                'note': 'the stages run one after another, each from the geometry of the one before; azimuth_status '
                        'of this job lists them with the job of each'}

    def _chain_start(self, entry, index, molecule, store, opener, interval, configured):
        stage = entry['stages'][index]
        qtaim = entry['qtaim'] if index == len(entry['stages']) - 1 else None
        if entry['where'] == 'here':
            return self.start_calculation(stage['program'], molecule, stage['settings'], root=entry['root'],
                                          configured=configured, qtaim=qtaim)
        return self.start_server(stage['program'], molecule, stage['settings'], store, entry['server'],
                                 stage.get('cores') or entry['cores'], stage.get('memory_mb') or entry['memory_mb'],
                                 stage.get('hours') or entry['hours'], entry['root'], opener, interval, qtaim=qtaim)

    def _chain_fail(self, ident, entry, index, reason):
        entry['failed'] = {'stage': index + 1, 'reason': reason}
        self._journal_write({'event': 'chain_stage', 'job': ident, 'index': index, 'error': reason})

    def _chain_thread(self, ident, entry, store, opener, interval, pause, configured=None):
        from azimuth.headless_queue import RUNNING

        def run():
            molecule = entry['molecule']
            for index in range(len(entry['stages'])):
                if entry['stopped'] or entry['failed']:
                    return
                child = entry['children'].get(index)
                if child is None:
                    try:
                        child = self._chain_start(entry, index, molecule, store, opener, interval, configured)['job']
                    except (OSError, ValueError) as exc:
                        self._chain_fail(ident, entry, index, str(exc))
                        return
                    entry['children'][index] = child
                    self._journal_write({'event': 'chain_stage', 'job': ident, 'index': index, 'child': child})
                while True:
                    try:
                        found = self.status(child, 1)
                    except ValueError as exc:
                        self._chain_fail(ident, entry, index, str(exc))
                        return
                    if found.get('state') not in RUNNING:
                        break
                    time.sleep(pause)
                if entry['stopped']:
                    return
                result = found.get('result') if isinstance(found.get('result'), dict) else {}
                if found.get('state') not in ENDED_WELL or result.get('normal_exit') is False:
                    why = ('the server ended it at its time limit — azimuth_server_restart takes it up' if found.get('timed_out')
                           else found.get('message') or result.get('error') or f'state {found.get("state")}')
                    self._chain_fail(ident, entry, index, f'the calculation {child} did not end normally: {why}')
                    return
                if result.get('optimization_converged') is False:
                    self._chain_fail(ident, entry, index, f'the optimisation {child} did not converge')
                    return
                if index + 1 < len(entry['stages']):
                    if not result.get('geometry_xyz'):
                        self._chain_fail(ident, entry, index, f'no geometry in the output of {child}')
                        return
                    molecule = {'xyz': result['geometry_xyz'], 'title': entry['molecule'].get('title', '')}

        thread = threading.Thread(target=run, name=f'azimuth-chain-{ident}', daemon=True)
        entry['thread'] = thread
        thread.start()

    def _chain_status(self, ident, entry, lines):
        from azimuth.headless_queue import RUNNING

        rows, last = [], {}
        for index, stage in enumerate(entry['stages']):
            settings = stage.get('settings') or {}
            row = {'stage': index + 1, 'program': stage.get('program'),
                   **{k: settings[k] for k in ('task', 'method', 'basis') if settings.get(k)}}
            child = entry['children'].get(index)
            if child is not None:
                try:
                    found = self.status(child, 1)
                except ValueError:
                    found = {'state': 'unknown'}
                row.update(job=child, state=found.get('state'), folder=found.get('folder'))
                result = found.get('result') if isinstance(found.get('result'), dict) else {}
                for key in ('energy_hartree', 'optimization_converged', 'steps'):
                    if result.get(key) is not None:
                        row[key] = result[key]
                if found.get('timed_out'):
                    row['timed_out'] = True
                last = found
            else:
                row['state'] = 'cancelled' if entry['stopped'] or entry['failed'] else 'waiting'
            rows.append(row)
        failed = entry.get('failed')
        if failed and 1 <= failed['stage'] <= len(rows):
            rows[failed['stage'] - 1].update(state='failed', error=failed['reason'])
        alive = entry.get('thread') is not None and entry['thread'].is_alive()
        going = any(r.get('job') and r['state'] in RUNNING for r in rows)
        analysis = last.get('qtaim') if entry.get('qtaim') and len(entry['children']) == len(rows) else None
        waits = isinstance(analysis, dict) and analysis.get('state') == 'waiting'
        if isinstance(analysis, dict) and analysis.get('job'):
            try:
                analysis = dict(analysis, state=self.status(analysis['job'], 1).get('state'))
            except ValueError:
                pass
            waits = analysis.get('state') in RUNNING + ('started',)
        state = ('failed' if failed else 'stopped' if entry['stopped'] and not going
                 else 'running' if alive or going or waits
                 else 'interrupted' if entry.get('restored') and len(entry['children']) < len(rows)
                 else 'failed' if not all(r['state'] in ENDED_WELL for r in rows)
                 # the stages are done and the analysis after them is not: not «done» (LaF3, 2026-12-17: Multiwfn was
                 # not found and the chain said «done»)
                 else 'finished_with_failures' if isinstance(analysis, dict) and analysis.get('state') in NO_ANALYSIS
                 else 'done')
        out = {'job': ident, 'state': state, 'seconds': round(time.time() - entry['started']), 'where': entry['where'],
               'stages': rows}
        if entry.get('server'):
            out['server'] = entry['server']
        if analysis:
            out['qtaim'] = analysis
        if failed:
            out['errors'] = [f'stage {failed["stage"]}: {failed["reason"]}']
        elif state == 'finished_with_failures':
            why = analysis.get('reason') or f'its job {analysis.get("job")}: azimuth_status says why'
            out['errors'] = [f'the analysis after the last stage — {analysis.get("state")}: {why}']
        if state in ('done', 'finished_with_failures') and rows[-1].get('energy_hartree') is not None:
            out['last_energy_hartree'] = rows[-1]['energy_hartree']
        return out

    def _chain_stop(self, ident, entry):
        from azimuth.headless_queue import RUNNING

        entry['stopped'] = True
        stopped = []
        for child in entry['children'].values():
            try:
                if self.status(child, 1).get('state') in RUNNING:
                    self.stop(child)
                    stopped.append(child)
            except ValueError:
                continue
        return {'job': ident, 'stopping': True, 'stopped': stopped}

    # -- across a restart ------------------------------------------------------------------------------------------------
    def restore_chains(self, records):
        restored = 0
        for record in records:
            ident = record.get('job')
            if record.get('event') == 'chain' and ident and ident not in self.jobs:
                self.jobs[ident] = {'kind': 'chain', 'children': {}, 'failed': None, 'stopped': False, 'restored': True,
                                    **{k: record.get(k) for k in ('molecule', 'stages', 'where', 'server', 'cores',
                                                                  'memory_mb', 'hours', 'qtaim', 'root')},
                                    'started': record.get('started') or time.time()}
                self.jobs[ident]['stages'] = self.jobs[ident]['stages'] or []
                restored += 1
            elif record.get('event') == 'chain_stage' and ident in self.jobs \
                    and self.jobs[ident].get('kind') == 'chain' and self.jobs[ident].get('restored'):
                index = int(record.get('index', -1))
                if record.get('child'):
                    self.jobs[ident]['children'][index] = record['child']
                elif record.get('error'):
                    self.jobs[ident]['failed'] = {'stage': index + 1, 'reason': record['error']}
            elif record.get('event') == 'chain_stopped' and ident in self.jobs:
                self.jobs[ident]['stopped'] = True
        return restored

    def reconnect_chains(self, store, opener=None, interval=10.0, pause=PAUSE):
        """The chains of an earlier process go on: the stage that ran is watched, the stages after it are started."""
        taken = []
        for ident, entry in list(self.jobs.items()):
            if entry.get('kind') != 'chain' or not entry.get('restored') or entry.get('thread') is not None \
                    or entry.get('stopped') or entry.get('failed') or not entry.get('stages'):
                continue
            self._chain_thread(ident, entry, store, opener, interval, pause)
            taken.append(ident)
        return taken
