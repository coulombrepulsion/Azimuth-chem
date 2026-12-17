"""Many calculations sent to a server by one call, at most N at once (azimuth/headless_batch.py).

Oracles: the order and the moments of the sendings recorded by a stand-in for Jobs.start_server (the calculations
«run» until the test ends them): never more than at_once not ended; the positions and their jobs of the status; the
journal read by a new Jobs — the positions sent are known, the rest are sent by it.
"""

import json
import time
from pathlib import Path

import pytest

from azimuth import headless

WATER = {'smiles': 'O'}
ITEMS = [{'molecule': WATER, 'title': f'm{k}'} for k in range(1, 6)]


class Server:
    """Stands for Jobs.start_server and the status of its jobs."""

    def __init__(self, jobs, refuse=()):
        self.jobs, self.states, self.sent, self.most, self.refuse = jobs, {}, [], 0, list(refuse)
        self.plain = jobs.status
        jobs.start_server = self.start
        jobs.status = self.status

    def start(self, kind, molecule, settings, store, server, cores, memory_mb, hours, root, opener, interval, qtaim=None):
        if self.refuse:
            raise ValueError(self.refuse.pop(0))
        ident = f's{len(self.sent) + 1}'
        self.sent.append((ident, molecule.get('title'), dict(settings or {}), cores, qtaim))
        self.states[ident] = 'running'
        self.most = max(self.most, sum(1 for s in self.states.values() if s == 'running'))
        return {'job': ident}

    def status(self, ident, lines=40):
        if ident in self.states:
            return {'job': ident, 'state': self.states[ident], 'folder': f'/x/{ident}'}
        return self.plain(ident, lines)


def until(condition, seconds=10):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


def test_at_most_n_at_once_and_in_order(tmp_path):
    jobs = headless.Jobs(journal=tmp_path / 'journal.jsonl')
    server = Server(jobs)
    batch = jobs.start_server_batch('orca', ITEMS, {'method': 'PBE0', 'task': 'Энергия'}, store=object(), server='srv',
                                    cores=8, at_once=2, qtaim=True, pause=0.02)
    assert batch['positions'] == 5 and batch['at_once'] == 2 and batch['job'].startswith('b')
    assert until(lambda: len(server.sent) == 2)
    time.sleep(0.2)
    assert len(server.sent) == 2  # the third waits for one of the two
    said = jobs.status(batch['job'])
    assert said['state'] == 'running' and said['counts'] == {'running': 2, 'waiting': 3}
    assert [p.get('job') for p in said['positions']] == ['s1', 's2', None, None, None]
    server.states['s1'] = 'finished'
    assert until(lambda: len(server.sent) == 3)
    for ident in ('s2', 's3', 's4', 's5'):
        assert until(lambda: ident in server.states)
        server.states[ident] = 'finished'
    assert until(lambda: jobs.status(batch['job'])['state'] == 'done')
    assert [title for _, title, *_ in server.sent] == ['m1', 'm2', 'm3', 'm4', 'm5'] and server.most == 2
    assert all(settings['method'] == 'PBE0' and cores == 8 and qtaim is True for _, _, settings, cores, qtaim in server.sent)


def test_a_wrong_item_refuses_the_whole_batch_and_a_failed_sending_is_one_position(tmp_path):
    jobs = headless.Jobs()
    server = Server(jobs, refuse=['Сервер не принял ключ.'])
    with pytest.raises(ValueError, match='item 2'):
        jobs.start_server_batch('orca', [ITEMS[0], {'molecule': WATER, 'settings': {'basis': 'no-such'}}], store=object())
    with pytest.raises(ValueError, match='at_once'):
        jobs.start_server_batch('orca', ITEMS, store=object(), at_once=0)
    assert not server.sent
    batch = jobs.start_server_batch('orca', ITEMS[:2], store=object(), at_once=3, pause=0.02)
    assert until(lambda: len(server.sent) == 1 and jobs.status(batch['job'])['positions'][0]['state'] == 'failed')
    said = jobs.status(batch['job'])
    assert 'ключ' in said['positions'][0]['error'] and said['positions'][1]['job'] == 's1'
    server.states['s1'] = 'finished'
    assert until(lambda: jobs.status(batch['job'])['state'] == 'finished_with_failures')


def test_no_room_is_waited_out_and_stop_cancels_the_rest(tmp_path):
    jobs = headless.Jobs()
    server = Server(jobs)
    batch = jobs.start_server_batch('orca', ITEMS[:3], store=object(), at_once=3, pause=0.02)
    assert until(lambda: len(server.sent) == 3)
    more = headless.Jobs()
    other = Server(more)
    second = more.start_server_batch('orca', ITEMS[:3], store=object(), at_once=1, pause=0.02)
    assert until(lambda: len(other.sent) == 1)
    other.refuse.append('no cores to take on the server now (0 of 48 are free)')  # the next sending: no room yet
    other.states['s1'] = 'running'
    stopped = more.stop(second['job'])
    assert stopped['stopping'] and 'go on' in stopped['note']
    other.states['s1'] = 'finished'
    assert until(lambda: more.status(second['job'])['state'] == 'stopped')
    assert [p['state'] for p in more.status(second['job'])['positions']] == ['finished', 'cancelled', 'cancelled']
    assert len(other.sent) == 1
    for ident in ('s1', 's2', 's3'):
        server.states[ident] = 'finished'
    assert until(lambda: jobs.status(batch['job'])['state'] == 'done')


def test_a_batch_goes_on_after_a_restart(tmp_path):
    journal = tmp_path / 'journal.jsonl'
    earlier = headless.Jobs(journal=journal)
    first = Server(earlier)
    batch = earlier.start_server_batch('orca', ITEMS[:3], {'task': 'Энергия'}, store=object(), server='srv', at_once=1,
                                       pause=0.02)
    assert until(lambda: len(first.sent) == 1)
    # the position is written after the sending answered: wait for its line before the process «ends»
    assert until(lambda: len(Path(journal).read_text(encoding='utf-8').splitlines()) == 2)
    earlier.jobs[batch['job']]['stopped'] = True  # the process ends here (nothing written about a stop)
    events = [json.loads(line)['event'] for line in Path(journal).read_text(encoding='utf-8').splitlines()]
    assert events == ['server_batch', 'batch_position']

    later = headless.Jobs(journal=journal)
    again = Server(later)
    again.states['s1'] = 'finished'  # the calculation sent before, a job again by the registry
    waiting = later.status(batch['job'])
    assert waiting['state'] == 'interrupted' and [p['state'] for p in waiting['positions']] == ['finished', 'waiting', 'waiting']
    again.sent.append(('s1', 'm1', {}, None, None))
    assert later.reconnect_batches(store=object(), pause=0.02) == [batch['job']]
    assert until(lambda: len(again.sent) == 2)
    again.states['s2'] = 'finished'
    assert until(lambda: len(again.sent) == 3)
    again.states['s3'] = 'finished'
    assert until(lambda: later.status(batch['job'])['state'] == 'done')
    assert [title for _, title, *_ in again.sent] == ['m1', 'm2', 'm3']
    assert later.reconnect_batches(store=object()) == []  # nothing left to send
