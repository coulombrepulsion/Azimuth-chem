"""The jobs of a server and of QTAIM across a restart of the MCP server (azimuth/headless_registry.py).

Oracles: the journal written by one Jobs and read by another with the same file — the same ids, the same folders; a
detached process answered by its log (the lines headless_qtaim writes: «Готово: таблицы», «Не получилось: N из M»,
«Ошибка:»); a fake server job (the methods headless.Jobs uses of remote_job.RemoteJob) for what needs the server.
"""

import json
import os
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from azimuth import headless, headless_registry, headless_server


def records(journal):
    return [json.loads(line) for line in Path(journal).read_text(encoding='utf-8').splitlines()]


def test_a_detached_process_is_answered_by_its_log(tmp_path):
    log = tmp_path / 'q1.log'
    gone = headless_registry.Detached(None, log)  # no process id: not alive
    assert gone.poll() == headless_registry.LOST  # no log at all
    for text, code in (('[1/1] a.out\n  ✓ 3 точки\nГотово: таблицы в /x\n', 0),
                       ('Готово: таблицы в /x\nНе получилось: 1 из 2 — a.out: нет файла\n', 4),
                       ('Готово: таблицы в /x\nНе получилось: 2 из 2 — a.out: нет файла\n', 3),
                       ('Сервер srv: 2 расчётов\nОшибка: сервер не принял ключ\n', 2),
                       ('Сервер srv: 2 расчётов\nЗадача SLURM 77 в очереди\n  RUNNING\n', headless_registry.LOST)):
        log.write_text(text, encoding='utf-8')
        assert gone.poll() == code, text
    assert headless_registry.Detached(os.getpid(), log).poll() is None  # alive: still running


class Watched:
    """What headless.Jobs asks of a job of a server."""

    def __init__(self, folder):
        self.spec = SimpleNamespace(kind='orca', folder=Path(folder), output=Path(folder) / 'a.out')
        self.profile = SimpleNamespace(title=lambda: 'srv')
        self.state, self.done = 'running', threading.Event()

    def join(self):
        self.done.wait(5)

    def poll(self):
        return 0 if self.done.is_set() else None

    def text(self, limit=None):
        return ''


def test_a_calculation_of_a_server_is_watched_again_under_its_id(tmp_path, monkeypatch):
    journal, folder = tmp_path / 'journal.jsonl', tmp_path / 'calc'
    folder.mkdir()
    earlier = headless.Jobs(journal=journal)
    first = Watched(folder)
    sent = earlier._watch_server(first, 'orca', {'method': 'PBE0'}, None, 'srv', None)
    monkeypatch.setattr(earlier, 'start_qtaim', lambda *a, **k: {'job': 'q9'})
    assert earlier._qtaim_after(sent['job'], {'where': 'server', 'cores': 8})['state'] == 'waiting'
    kinds = [r['event'] for r in records(journal)]
    assert kinds == ['server', 'qtaim_after'] and records(journal)[0]['folder'] == str(folder)

    later = headless.Jobs(journal=journal)  # the server restarted
    waiting = later.status(sent['job'])
    assert waiting['state'] == 'reconnecting' and 'server' in waiting['note']  # known at once, never «no job»
    asked = []
    monkeypatch.setattr(headless_server, 'active', lambda root=None, **k: [str(folder)])
    monkeypatch.setattr(headless_server, 'resume', lambda f, store, root=None, opener=None, interval=10.0: Watched(f))
    monkeypatch.setattr(later, '_qtaim_after', lambda ident, options: asked.append((ident, options)))
    found = later.reconnect(store=object())
    assert found['watched'] == [sent['job']] and not found['errors'] and not found['finished']
    again = later.jobs[sent['job']]
    assert again['kind'] == 'server' and again['settings'] == {'method': 'PBE0'} and str(again['spec'].folder) == str(folder)
    assert asked == [(sent['job'], {'where': 'server', 'cores': 8})]  # the step «qtaim» waits again
    assert [r['event'] for r in records(journal)].count('server') == 1  # not written a second time
    fresh = later._watch_server(Watched(tmp_path), 'orca', None, None, 'srv', None)
    assert fresh['job'] != sent['job']
    first.done.set()


def test_what_cannot_be_watched_again_is_said(tmp_path, monkeypatch):
    journal, folder = tmp_path / 'journal.jsonl', tmp_path / 'calc'
    folder.mkdir()
    sent = headless.Jobs(journal=journal)._watch_server(Watched(folder), 'orca', None, None, 'srv', None)
    later = headless.Jobs(journal=journal)
    monkeypatch.setattr(headless_server, 'active', lambda root=None, **k: [str(folder)])

    def refuse(*a, **k):
        raise ValueError('Сервер не ответил вовремя.')

    monkeypatch.setattr(headless_server, 'resume', refuse)
    found = later.reconnect(store=object())
    assert found['watched'] == [] and 'не ответил' in found['errors'][sent['job']]
    said = later.status(sent['job'])
    assert said['state'] == 'not_reconnected' and 'azimuth_server_resume' in said['note']
    assert next(row for row in later.listing() if row['job'] == sent['job'])['not_reconnected']
    # ended while it was watched (no longer open in the journal of the server): read from its folder
    monkeypatch.setattr(headless_server, 'active', lambda root=None, **k: [])
    over = headless.Jobs(journal=journal)
    assert over.reconnect(store=object())['finished'] == [sent['job']]
    assert over.status(sent['job'])['state'] in ('done', 'failed') and 'note' not in over.status(sent['job'])


def test_a_qtaim_job_is_a_job_again(tmp_path, monkeypatch):
    journal, output = tmp_path / 'journal.jsonl', tmp_path / 'a.out'
    output.write_text('x', encoding='utf-8')
    launched = []

    def launch(self, entry):
        launched.append(entry)
        entry['process'] = SimpleNamespace(pid=os.getpid(), poll=lambda: None, wait=lambda: 0)
        self._note_qtaim_pid(entry)
        return entry['process']

    monkeypatch.setattr(headless.Jobs, '_launch', launch)
    monkeypatch.setattr(headless.Jobs, '_qtaim_queue', lambda self: SimpleNamespace(put=lambda ident: launched.append(ident)))
    from azimuth import headless_qtaim_server

    monkeypatch.setattr(headless_qtaim_server, 'remote_of', lambda p: ('srv', '~/x', 'a'))
    earlier = headless.Jobs(journal=journal)
    remote = earlier.start_qtaim([str(output)], str(tmp_path / 'tables'), server='srv')
    here = earlier.start_qtaim([str(output)], str(tmp_path / 'tables2'))  # waits in the queue of this computer
    assert [r['event'] for r in records(journal)] == ['qtaim', 'qtaim_pid', 'qtaim']

    launched.clear()
    later = headless.Jobs(journal=journal)
    again = later.jobs[remote['job']]
    assert again['kind'] == 'qtaim' and again['where'] == 'server' and again['paths'] == [str(output)]
    assert isinstance(again['process'], headless_registry.Detached) and again['process'].pid == os.getpid()
    assert later.status(remote['job'])['state'] == 'running'  # its process lives: it goes on by itself
    assert launched == [here['job']]  # the one that was waiting is in the queue again
    # the process of the job of the server died before its end: taken up from the record of its folder
    again['process'] = headless_registry.Detached(None, tmp_path / 'none.log')
    sent = tmp_path / 'tables' / 'qtaim-20261217-100000'
    sent.mkdir(parents=True)
    (sent / headless_qtaim_server.RECORD).write_text(json.dumps({'paths': [str(output)], 'server': 'srv', 'job_id': '77'}))
    launched.clear()
    found = later.reconnect(store=object())
    assert found['qtaim_resumed'] == [remote['job']] and not found['errors']
    assert launched[0]['args'][launched[0]['args'].index('--resume') + 1] == str(sent)
    assert later.jobs[remote['job']] is launched[0]  # the same id
    with pytest.raises(ValueError):
        later.status('q999')
