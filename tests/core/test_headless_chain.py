"""A chain of calculations by one call (azimuth/headless_chain.py, 0.387.0). The owner, 2026-12-17: «Цепочка одним
вызовом: „оптимизация на дешёвом уровне → single point полноэлектронный → анализ связей“»."""
import json
import os
import time
from pathlib import Path

import pytest

from azimuth import headless, headless_brief
from modules.sextant import remote
from modules.sextant.remote import ServerProfile
from modules.sextant.ssh import Connection
from tests import fake_server

DATA = Path(__file__).resolve().parents[1] / 'data' / 'orca601'
WATER = {'xyz': '3\nwater\nO 0 0 0.117\nH 0.757 0 -0.469\nH -0.757 0 -0.469', 'title': 'water'}
OPT = {'settings': {'task': 'Оптимизация', 'method': 'PBE0', 'basis': 'def2-SVP'}}
POINT = {'settings': {'task': 'Энергия', 'method': 'PBE0', 'basis': 'def2-TZVP', 'relativistic': 'ZORA'}, 'hours': 12}
MOVED = '3\nwater\nO   0.00000000  0.00000000  0.20000000\nH   0.76000000  0.00000000 -0.40000000\nH  -0.76000000  0.00000000 -0.40000000\n'


class Store(dict):
    def value(self, key, default=None):
        return self.get(key, default)


def store():
    profile = ServerProfile('serv3', '192.0.2.103', 22, 'user', '~/azimuth/calculations')
    return Store({remote.PROFILES_KEY: json.dumps([profile.to_dict()]), remote.CURRENT_KEY: profile.title()})


def opener(tmp_path):
    (tmp_path / 'ctl').mkdir(exist_ok=True)
    return lambda profile: Connection(profile, batch=True, control_dir=tmp_path / 'ctl', key=tmp_path / 'no-key')


def until(check, timeout=40):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = check()
        if found:
            return found
        time.sleep(0.05)
    raise AssertionError('not in time')


class Stub(headless.Jobs):
    """Jobs whose calculations are rows of a table: started() says what each stage was given."""

    def __init__(self, results, journal=None):
        super().__init__(journal=journal)
        self.results, self.given, self.stopped_jobs = list(results), [], []

    def _start(self, where, program, molecule, settings, **more):
        ident = f'x{len(self.given) + 1}'
        self.given.append({'where': where, 'program': program, 'molecule': molecule, 'settings': settings, **more})
        self.jobs[ident] = {'kind': 'stub', 'started': time.time(), 'answer': self.results[len(self.given) - 1],
                            'qtaim': more.get('qtaim')}
        return {'job': ident, **({'qtaim': {'state': 'waiting'}} if more.get('qtaim') else {})}

    def start_server(self, kind, spec, settings=None, store=None, server=None, cores=None, memory_mb=None, hours=None,
                     root=None, opener=None, interval=10.0, qtaim=None):
        return self._start('server', kind, spec, settings, server=server, cores=cores, memory_mb=memory_mb, hours=hours,
                           qtaim=qtaim)

    def start_calculation(self, kind, spec, settings=None, root=None, program=None, configured=None, qtaim=None,
                          queue=None):
        return self._start('here', kind, spec, settings, qtaim=qtaim)

    def status(self, ident, lines=40):
        entry = self.jobs.get(ident)
        if entry is not None and entry['kind'] == 'stub':
            answer = entry['answer']() if callable(entry['answer']) else entry['answer']
            waiting = {'qtaim': {'state': 'waiting'}} if entry.get('qtaim') else {}
            return {'job': ident, 'folder': f'/calc/{ident}', **waiting, **answer}
        return super().status(ident, lines)

    def stop(self, ident):
        if self.jobs.get(ident, {}).get('kind') == 'stub':
            self.stopped_jobs.append(ident)
            self.jobs[ident]['answer'] = {'state': 'stopped'}
            return {'job': ident, 'stopping': True}
        return super().stop(ident)


def done(energy, converged=None, geometry=MOVED):
    return {'state': 'finished', 'exit_code': 0,
            'result': {'normal_exit': True, 'energy_hartree': energy, 'optimization_converged': converged,
                       'steps': 5 if converged is not None else 0, 'geometry_xyz': geometry}}


def test_each_stage_takes_the_geometry_of_the_one_before():
    jobs = Stub([done(-76.2, True), dict(done(-76.4), qtaim={'state': 'done'})])
    sent = jobs.start_chain(WATER, [OPT, POINT], 'server', server='serv3', cores=8, hours=4, qtaim={'cores': 6}, pause=0.02)
    assert sent['stages'] == 2 and sent['where'] == 'server'
    status = until(lambda: (s := jobs.status(sent['job']))['state'] == 'done' and s)
    first, second = jobs.given
    assert first['molecule']['xyz'].split()[:2] == ['3', 'water'] and first['settings']['task'] == 'Оптимизация'
    assert first['qtaim'] is None and (first['cores'], first['hours'], first['server']) == (8, 4, 'serv3')
    # the second stage: the geometry the optimisation ended with, its own hours, the analysis after it
    assert second['molecule'] == {'xyz': MOVED, 'title': 'water'} and second['settings']['relativistic'] == 'ZORA'
    assert second['qtaim'] == {'cores': 6} and (second['cores'], second['hours']) == (8, 12)
    assert [(r['stage'], r['job'], r['state'], r['energy_hartree']) for r in status['stages']] == [
        (1, 'x1', 'finished', -76.2), (2, 'x2', 'finished', -76.4)]
    assert status['stages'][0]['optimization_converged'] is True and status['stages'][1]['basis'] == 'def2-TZVP'
    assert status['last_energy_hartree'] == -76.4
    short = headless_brief.brief(status)
    assert short['state'] == 'done' and len(short['stages']) == 2
    row = next(r for r in jobs.listing() if r['job'] == sent['job'])
    assert row['kind'] == 'chain' and row['stages'] == 2


def test_an_analysis_that_failed_is_not_done():
    """LaF3, 2026-12-17: both stages ended, Multiwfn was not found — and the chain said «done»."""
    jobs = Stub([done(-76.2, True), done(-76.4)])
    sent = jobs.start_chain(WATER, [OPT, POINT], qtaim=True, pause=0.02)
    until(lambda: len(jobs.given) == 2)
    assert jobs.status(sent['job'])['state'] == 'running'  # the analysis waits for its start
    jobs.jobs['x2']['answer'] = dict(done(-76.4), qtaim={'state': 'failed', 'reason': 'Multiwfn не найден'})
    status = until(lambda: (s := jobs.status(sent['job']))['state'] != 'running' and s)
    assert status['state'] == 'finished_with_failures' and 'Multiwfn не найден' in status['errors'][0]
    assert status['last_energy_hartree'] == -76.4 and [r['state'] for r in status['stages']] == ['finished'] * 2


def test_a_chain_on_this_computer(tmp_path):
    (tmp_path / 'oh.inp').write_text('! HF\n* xyz -1 1\nO 0 0 0\nH 0 0 0.97\n*\n')
    jobs = Stub([done(-75.2, True), done(-75.4)])
    sent = jobs.start_chain({'path': str(tmp_path / 'oh.inp')}, [OPT, {'settings': {'task': 'Энергия'}}], 'here', pause=0.02)
    until(lambda: jobs.status(sent['job'])['state'] == 'done')
    assert [g['where'] for g in jobs.given] == ['here', 'here']
    # the charge an input file names goes with the geometry of every stage (an XYZ text carries none)
    assert [g['settings']['charge'] for g in jobs.given] == [-1, -1]


def test_a_stage_that_fails_ends_the_chain():
    jobs = Stub([{'state': 'failed', 'exit_code': 1, 'message': 'ORCA завершилась с ошибкой', 'result': {'normal_exit': False}}])
    sent = jobs.start_chain(WATER, [OPT, POINT], pause=0.02)
    status = until(lambda: (s := jobs.status(sent['job']))['state'] == 'failed' and s)
    assert len(jobs.given) == 1 and status['stages'][1]['state'] == 'cancelled'
    assert status['stages'][0]['state'] == 'failed' and 'ORCA завершилась' in status['errors'][0]
    # an optimisation that ran out of steps: its geometry is not a minimum — the point is not started
    jobs = Stub([done(-76.1, False)])
    sent = jobs.start_chain(WATER, [OPT, POINT], pause=0.02)
    status = until(lambda: (s := jobs.status(sent['job']))['state'] == 'failed' and s)
    assert len(jobs.given) == 1 and 'did not converge' in status['errors'][0]
    # ended by the server at its time limit: said, with what takes it up
    jobs = Stub([{'state': 'failed', 'exit_code': 1, 'timed_out': True, 'message': 'лимит'}])
    sent = jobs.start_chain(WATER, [OPT, POINT], pause=0.02)
    status = until(lambda: (s := jobs.status(sent['job']))['state'] == 'failed' and s)
    assert 'azimuth_server_restart' in status['errors'][0] and status['stages'][0]['timed_out'] is True


def test_what_a_chain_is_not():
    jobs = Stub([])
    with pytest.raises(ValueError, match='two or more'):
        jobs.start_chain(WATER, [OPT])
    with pytest.raises(ValueError, match='stage 2'):
        jobs.start_chain(WATER, [OPT, {'settings': {'basis': 'no-such-basis'}}])
    with pytest.raises(ValueError, match='stage 2'):
        jobs.start_chain(WATER, [OPT, {'hours': 3}])
    with pytest.raises(ValueError, match='where'):
        jobs.start_chain(WATER, [OPT, POINT], 'cloud')
    with pytest.raises(ValueError, match='qtaim'):
        jobs.start_chain(WATER, [OPT, {'program': 'xtb', 'settings': {'task': 'Энергия', 'method': 'GFN2-xTB'}}], qtaim=True)
    assert jobs.given == [] and not [j for j in jobs.jobs.values() if j['kind'] == 'chain']


def test_stop_ends_the_running_stage_and_starts_no_more():
    jobs = Stub([{'state': 'running'}])
    sent = jobs.start_chain(WATER, [OPT, POINT], pause=0.02)
    until(lambda: jobs.given)
    assert jobs.status(sent['job'])['state'] == 'running'
    assert jobs.stop(sent['job'])['stopped'] == ['x1'] and jobs.stopped_jobs == ['x1']
    status = until(lambda: (s := jobs.status(sent['job']))['state'] == 'stopped' and s)
    assert len(jobs.given) == 1 and status['stages'][1]['state'] == 'cancelled'


def test_a_chain_goes_on_after_a_restart(tmp_path):
    journal = tmp_path / 'jobs.jsonl'
    state = {'now': {'state': 'running'}}
    jobs = Stub([lambda: state['now']], journal=journal)
    sent = jobs.start_chain(WATER, [OPT, POINT], qtaim=True, pause=0.02)
    until(lambda: jobs.given and len(journal.read_text().splitlines()) >= 2)
    jobs.jobs[sent['job']]['stopped'] = True  # the process ends: its thread with it (the journal is not told)
    state['now'] = {'state': 'stopped'}
    # a new process: the chain and its first stage are known; the stage ended meanwhile — the second is started
    again = Stub([dict(done(-76.4), qtaim={'state': 'done'})], journal=journal)
    entry = again.jobs[sent['job']]
    assert entry['kind'] == 'chain' and entry['restored'] and entry['children'] == {0: 'x1'} and entry['qtaim'] is True
    again.jobs['x1'] = {'kind': 'stub', 'started': time.time(), 'answer': done(-76.2, True)}
    assert again.status(sent['job'])['state'] == 'interrupted'
    assert again.reconnect_chains(None, pause=0.02) == [sent['job']]
    status = until(lambda: (s := again.status(sent['job']))['state'] == 'done' and s)
    assert [g['molecule']['xyz'] for g in again.given] == [MOVED] and again.given[0]['qtaim'] is True
    assert status['stages'][1]['energy_hartree'] == -76.4
    assert again.reconnect_chains(None) == []  # taken once


@pytest.fixture
def server(tmp_path, monkeypatch):
    if os.name == 'nt':
        pytest.skip('the fake server is a set of POSIX scripts')
    return fake_server.install(tmp_path, monkeypatch)


def test_a_chain_on_a_server_from_sending_to_the_point(server, tmp_path, monkeypatch):
    monkeypatch.setenv('FAKE_ORCA_OUTPUT', str(DATA / 'h2o_opt.out'))
    monkeypatch.setenv('FAKE_ORCA_STEPS', '1')
    final = headless.result(DATA / 'h2o_opt.out', 'orca')['geometry_xyz'].splitlines()[2:]
    jobs = headless.Jobs()
    sent = jobs.start_chain(WATER, [OPT, {'settings': {'task': 'Энергия', 'method': 'PBE0', 'basis': 'def2-TZVP'}}],
                            'server', store(), cores=2, root=tmp_path / 'calc', opener=opener(tmp_path), interval=0.1,
                            pause=0.1)
    status = until(lambda: (s := jobs.status(sent['job']))['state'] in ('done', 'failed') and s, 60)
    assert status['state'] == 'done', status
    one, two = status['stages']
    assert one['job'] != two['job'] and one['state'] == two['state'] == 'finished'
    # the input of the point on the server: the geometry the optimisation ended with, not the one sent
    there = server / 'home' / 'azimuth' / 'calculations' / os.path.basename(two['folder'])
    text = next(there.glob('*.inp')).read_text()
    assert 'def2-TZVP' in text and ' Opt' not in text
    atoms = [line.split() for line in text.split('* xyz 0 1\n')[1].split('\n*')[0].splitlines()]
    assert [(a[0], [round(float(v), 5) for v in a[1:]]) for a in atoms] == [
        (line.split()[0], [round(float(v), 5) for v in line.split()[1:]]) for line in final]
    assert [round(float(v), 3) for v in atoms[0][1:]] != [0.0, 0.0, 0.117]
