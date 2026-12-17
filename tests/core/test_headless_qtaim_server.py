"""QTAIM by Multiwfn of the server (azimuth/headless_qtaim_server.py) and the step «qtaim» after a calculation
(headless.Jobs: the queue of QTAIM of this computer, _qtaim_after).

Oracles: what Multiwfn 2026.4.10 (noGUI, /opt of 192.168.2.103) printed for CsF of ORCA 6.0.1 with the answers of
multiwfn.TOPOLOGY and multiwfn_populations.AIM_BONDS (tests/data/multiwfn/csf_ecp/server_*_2026.4.10.txt): EDF
«Cs( 1) Core electrons: 46», 3 critical points, DI(Cs, F) 0.55122875 — as on macOS; q(Cs) = 9 + 46 − N(Cs basin).
"""

import shutil
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from azimuth import headless, headless_qtaim_server, headless_server
from azimuth.runtime import records
from modules.sextant import cluster

DATA = Path(__file__).resolve().parents[1] / 'data' / 'multiwfn' / 'csf_ecp'
NAME = 'CsF_B3LYP_def2-SVP'
SERVER_FILES = {'topology.txt': 'server_topology_2026.4.10.txt', 'CPprop.txt': 'server_CPprop_2026.4.10.txt',
                'basins.txt': 'server_basins_lidi_2026.4.10.txt'}


def calculation(tmp_path, name='calc', remote='~/azimuth/2026-11-29_CsF_orca'):
    folder = tmp_path / name
    folder.mkdir()
    shutil.copy(DATA / f'{NAME}.out', folder)
    shutil.copy(DATA / f'{NAME}.molden.input', folder)
    records.write(folder, 'job.json', {'server': 'srv', 'folder': remote, 'job': '12', 'program': 'orca'})
    return folder / f'{NAME}.out'


class Server:
    def __init__(self):
        self.sent, self.commands, self.looks = [], [], 0

    def upload(self, local, parent):
        self.sent.append((Path(local).name, parent, (Path(local) / 'job.sh').read_text(encoding='utf-8')))

    def text(self, command):
        self.commands.append(command)
        if 'sbatch' in command:
            return 'Submitted batch job 77\n'
        if 'squeue' in command:
            self.looks += 1
            return 'RUNNING|0:05|serv3\n' if self.looks == 1 else ''
        if 'ls -1' in command:
            return 'topology.txt\nCPprop.txt\nbasins.txt\n'
        return ''

    def download(self, names, remote, local):
        for name in names:
            if name in SERVER_FILES:
                shutil.copy(DATA / SERVER_FILES[name], Path(local) / name)


@pytest.fixture
def profile(monkeypatch):
    chosen = SimpleNamespace(title=lambda: 'srv', folder='~/azimuth', setup='', partition='', time_limit='')
    monkeypatch.setattr(headless_server, 'profile', lambda store, name=None: chosen)
    return chosen


def test_where_the_calculation_is():
    with pytest.raises(ValueError, match='не расчёт сервера'):
        headless_qtaim_server.remote_of(DATA / f'{NAME}.out')
    assert headless_qtaim_server.has_metal((DATA / f'{NAME}.molden.input').read_text(encoding='utf-8'))
    assert not headless_qtaim_server.has_metal('[Atoms] AU\nO 1 8 0 0 0\nH 2 1 0 0 1.8\n')


def test_the_job_of_the_server():
    text = headless_qtaim_server.script([('~/azimuth/a', 'water', False), ('~/azimuth/b', 'CsF', True)], 8, True,
                                        ['#SBATCH -t 04:00:00'])
    assert '#SBATCH -c 8' in text and '#SBATCH -t 04:00:00' in text and 'Multiwfn not found' in text
    assert "ls -d /opt/Multiwfn*/Multiwfn_noGUI" in text and 'cp "$MWD/settings.ini"' in text
    assert text.count('> topology.txt') == 2 and text.count('> basins.txt') == 1  # the basins only with a metal
    assert "printf '%s\\n' 2 2 3 4 5 8 7 0 -10 q q" in text and '-nt 8' in text
    assert 'D="$HOME"/azimuth/b' in text
    assert '> basins.txt' not in headless_qtaim_server.script([('~/x', 'CsF', True)], 4, False)  # metals=False


def test_csf_by_the_multiwfn_of_the_server(tmp_path, profile):
    output = calculation(tmp_path)
    server, lines = Server(), []
    value = headless_qtaim_server.run([output], tmp_path / 'tables', 8, store=object(), log=lines.append,
                                      connect=lambda chosen: server, wait=lambda s: None)
    name, parent, script = server.sent[0]
    assert parent == '~/azimuth' and name.startswith('qtaim-') and '> basins.txt' in script
    assert any(c.startswith(f'cd "$HOME"/azimuth/{name} && if command -v sbatch') and 'then sbatch job.sh;' in c
               for c in server.commands)
    assert server.looks == 2 and 'Задача SLURM 77 в очереди' in lines
    assert sorted(p.name for p in (output.parent / 'qtaim_server').iterdir()) == ['CPprop.txt', 'basins.txt',
                                                                                  'topology.txt']
    molecule = value['molecules'][0]
    assert molecule['edf'] is True and molecule['aim_charges'] == [0.8461, -0.8455]
    bonds = value['tables']['bonds']['rows']
    assert bonds[0][3] == 'ионная Cs1–F2 (анион; частично ковалентная; DI 0.55)' and bonds[0][-1] == '0.551'
    assert (tmp_path / 'tables' / 'qtaim_bonds.csv').is_file()


def test_no_multiwfn_there(tmp_path, profile):
    output = calculation(tmp_path)

    class Bare(Server):
        def download(self, names, remote, local):
            if names == ['slurm-77.out']:
                (Path(local) / 'slurm-77.out').write_text('Azimuth: Multiwfn not found on this server\n')

    with pytest.raises(ValueError, match='на сервере нет Multiwfn'):
        headless_qtaim_server.run([output], tmp_path / 't', store=object(), log=lambda line: None,
                                  connect=lambda chosen: Bare(), wait=lambda s: None)


class Slow(Server):
    """The server that does not answer the first looks at the queue in time, then answers."""

    def __init__(self, silent=2):
        super().__init__()
        self.silent = silent

    def text(self, command):
        from modules.sextant.ssh import SshError

        if 'squeue' in command and self.silent:
            self.silent -= 1
            raise SshError('Сервер не ответил вовремя.', 'timeout')
        return super().text(command)


def test_a_slow_answer_is_asked_again(tmp_path, profile):
    """The owner, 2026-12-16: 65 s after sbatch the job was RUNNING and the watching ended with «Сервер не ответил
    вовремя». Now the look is repeated; a refusal that is not a silence (a wrong key) still ends it at once."""
    from modules.sextant.ssh import SshError

    output = calculation(tmp_path)
    server, lines, waits = Slow(2), [], []
    value = headless_qtaim_server.run([output], tmp_path / 'tables', 8, store=object(), log=lines.append,
                                      connect=lambda chosen: server, wait=waits.append)
    assert value['molecules'][0]['aim_charges'] == [0.8461, -0.8455]
    assert sum('сервер не отвечает' in line for line in lines) == 1 and '  сервер снова отвечает' in lines
    assert waits[:2] == [headless_qtaim_server.WAIT] * 2

    class Refused(Server):
        def text(self, command):
            if 'squeue' in command:
                raise SshError('Сервер не принял ключ.', 'auth')
            return super().text(command)

    with pytest.raises(SshError, match='ключ'):
        headless_qtaim_server.run([calculation(tmp_path, 'second')], tmp_path / 't2', store=object(),
                                  log=lambda line: None, connect=lambda chosen: Refused(), wait=lambda s: None)
    with pytest.raises(SshError):  # silent for longer than the patience
        headless_qtaim_server._patient(lambda: (_ for _ in ()).throw(SshError('x', 'timeout')), lambda line: None,
                                       lambda s: None, patience=90.0)


def test_a_job_sent_before_is_watched_again(tmp_path, profile):
    """resume: nothing uploaded, no sbatch; the number and the outputs from the record of the job — or, for a job of
    a version without the record, the outputs given again and the number from slurm-<number>.out there."""
    output = calculation(tmp_path)
    first = Server()
    headless_qtaim_server.run([output], tmp_path / 'tables', 8, store=object(), log=lambda line: None,
                              connect=lambda chosen: first, wait=lambda s: None)
    sent = next((tmp_path / 'tables').glob('qtaim-*'))
    known = headless_qtaim_server.record_of(sent)
    assert known['job_id'] == '77' and known['paths'] == [str(output)] and known['remote'] == f'~/azimuth/{sent.name}'
    assert known['server'] == 'srv' and known['cores'] == 8 and known['metals'] is True
    again, lines = Server(), []
    value = headless_qtaim_server.run([], None, store=object(), log=lines.append, connect=lambda chosen: again,
                                      wait=lambda s: None, resume=sent)
    assert not again.sent and not any('sbatch' in c for c in again.commands) and again.looks == 2
    assert any('squeue -h -j 77' in c for c in again.commands) and 'Задача 77' in lines
    assert value['molecules'][0]['aim_charges'] == [0.8461, -0.8455]
    # a job of an older version: no record
    (sent / headless_qtaim_server.RECORD).unlink()

    class Old(Server):
        def text(self, command):
            if command.endswith('ls -1') and sent.name in command:
                self.commands.append(command)
                return 'job.sh\nslurm-6364.out\n'
            return super().text(command)

    old = Old()
    with pytest.raises(ValueError, match='paths'):
        headless_qtaim_server.run([], None, store=object(), log=lambda line: None, connect=lambda chosen: old,
                                  wait=lambda s: None, resume=sent)
    headless_qtaim_server.run([output], None, store=object(), log=lambda line: None, connect=lambda chosen: old,
                              wait=lambda s: None, resume=sent)
    assert any('squeue -h -j 6364' in c for c in old.commands) and not old.sent
    assert headless_qtaim_server.record_of(sent)['job_id'] == '6364'  # written now: the next resume needs nothing
    with pytest.raises(ValueError, match='нет папки'):
        headless_qtaim_server.run([output], None, store=object(), resume=tmp_path / 'nothing')


def test_a_server_without_slurm_runs_the_job_at_once(tmp_path, profile):
    """.101 has no SLURM: «sbatch» was called all the same and nothing started. The command chooses; the number is
    the process, watched by ps (cluster.queue_command), the script stands on $PWD where SLURM gives no folder."""
    output = calculation(tmp_path)

    class Plain(Server):
        def text(self, command):
            if 'job.sh' in command:
                self.commands.append(command)
                return 'no SLURM. Submitted batch job 4242\n'
            return super().text(command)

    server, lines = Plain(), []
    headless_qtaim_server.run([output], tmp_path / 'tables', 8, store=object(), log=lines.append,
                              connect=lambda chosen: server, wait=lambda s: None)
    start = next(c for c in server.commands if 'job.sh' in c)
    assert ('else nohup bash job.sh > az-nohup.out 2>&1 < /dev/null & echo $! > az.pid; '
            'echo "no SLURM. Submitted batch job $!"; fi') in start
    assert 'На сервере нет SLURM: задание запущено сразу, процесс 4242' in lines
    assert any('ps -p 4242' in c for c in server.commands)
    script = server.sent[0][2]
    assert 'HERE="${SLURM_SUBMIT_DIR:-$PWD}"' in script and 'cd "$SLURM_SUBMIT_DIR"' not in script
    assert script.count('cd "$HERE"') == 2


def test_a_job_without_slurm_is_taken_up_without_a_number(tmp_path, profile):
    """The owner, 2026-12-17: «Задание на .101 … после перезапуска Азимута подхватить не удалось: на сервере без
    SLURM возобновление требует номер задачи, которого там нет». The process is found there by the folder of the job;
    when it is no more, the job has ended and its files are brought."""
    output = calculation(tmp_path)

    class Plain(Server):
        pid = '4242'

        def text(self, command):
            if 'job.sh' in command and 'nohup' in command:
                return 'no SLURM. Submitted batch job 4242\n'
            if command.endswith('&& ls -1') and '2>/dev/null' not in command:  # the folder of the job there
                self.commands.append(command)
                return 'job.sh\naz-nohup.out\n'
            if '@pid' in command:
                self.commands.append(command)
                return f'@pid {self.pid}\n'
            if 'ps -p' in command:
                self.commands.append(command)
                self.looks += 1
                return 'RUNNING|0:05|nohup\n' if self.looks == 1 else ''
            return super().text(command)

    headless_qtaim_server.run([output], tmp_path / 'tables', 8, store=object(), log=lambda line: None,
                              connect=lambda chosen: Plain(), wait=lambda s: None)
    sent = next((tmp_path / 'tables').glob('qtaim-*'))
    (sent / headless_qtaim_server.RECORD).unlink()  # sent by a process that left no number
    running, lines = Plain(), []
    value = headless_qtaim_server.run([output], None, store=object(), log=lines.append, connect=lambda chosen: running,
                                      wait=lambda s: None, resume=sent)
    find = next(c for c in running.commands if '@pid' in c)
    assert 'cat az.pid' in find and 'pgrep -f "bash job.sh"' in find and 'readlink /proc/$p/cwd' in find
    assert 'На сервере нет SLURM: процесс задания 4242' in lines and any('ps -p 4242' in c for c in running.commands)
    assert not running.sent and value['molecules'][0]['aim_charges'] == [0.8461, -0.8455]
    assert headless_qtaim_server.record_of(sent)['job_id'] == '4242'
    # the process is no more: nothing to watch, the files are brought
    (sent / headless_qtaim_server.RECORD).unlink()
    ended, lines = Plain(), []
    ended.pid = ''
    value = headless_qtaim_server.run([output], None, store=object(), log=lines.append, connect=lambda chosen: ended,
                                      wait=lambda s: None, resume=sent)
    assert any('процесса задания уже нет' in line for line in lines) and not any('ps -p' in c for c in ended.commands)
    assert value['molecules'][0]['aim_charges'] == [0.8461, -0.8455]


def test_no_wavefunction_file_there_is_said_and_the_job_is_not_done(tmp_path, profile):
    """The owner, 2026-12-17: the job ended «done», code 0, with empty tables, and the line said «не нашёл критических
    точек» — the server had no wavefunction file. Now the reason is named and the exit code is that of a failure."""
    from azimuth import headless_qtaim

    output = calculation(tmp_path)

    class Empty(Server):
        def text(self, command):
            return 'missing.txt\n' if 'ls -1' in command else super().text(command)

        def download(self, names, remote, local):
            if 'missing.txt' in names:
                (Path(local) / 'missing.txt').write_text(f'no {NAME}.molden.input\n')

    stale = output.parent / 'qtaim_server'  # the files of an earlier job here are not this job's answer
    stale.mkdir()
    for name, source in SERVER_FILES.items():
        shutil.copy(DATA / source, stale / name)
    lines = []
    value = headless_qtaim_server.run([output], tmp_path / 'tables', 8, store=object(), log=lines.append,
                                      connect=lambda chosen: Empty(), wait=lambda s: None)
    error = value['molecules'][0]['error']
    assert 'нет файла волновой функции' in error and f'{NAME}.molden.input' in error and 'критических' not in error
    assert sorted(p.name for p in stale.iterdir()) == ['missing.txt']
    said = []
    assert headless_qtaim.outcome(value, said.append) == headless_qtaim.ALL_FAILED == 3
    assert said[0].startswith('Не получилось: 1 из 1 — ') and 'волновой функции' in said[0]
    assert headless_qtaim.outcome({'molecules': [{'path': 'a.out', 'error': ''}, {'path': 'b.out', 'error': 'x'}]},
                                  said.append) == headless_qtaim.SOME_FAILED == 4
    assert headless_qtaim.outcome({'molecules': [{'path': 'a.out', 'error': ''}]}, said.append) == 0 and len(said) == 2


def test_a_calculation_of_another_server_brings_its_wavefunction(tmp_path, profile):
    """The analysis sent to a server other than the one of the calculation: its folder is not there. The wavefunction
    file here goes with the job (files/01) and Multiwfn works on it there; without the file — refused before sending."""
    output = calculation(tmp_path)
    records.write(output.parent, 'job.json', {'server': 'other', 'folder': '~/azimuth/x', 'job': '12', 'program': 'orca'})

    class There(Server):
        def upload(self, local, parent):
            super().upload(local, parent)
            self.files = sorted(str(p.relative_to(local)).replace('\\', '/') for p in Path(local).rglob('*') if p.is_file())

    server, lines = There(), []
    value = headless_qtaim_server.run([output], tmp_path / 'tables', 8, server='srv', store=object(), log=lines.append,
                                      connect=lambda chosen: server, wait=lambda s: None)
    name, _, script = server.sent[0]
    assert server.files == [f'files/01/{NAME}.molden.input', 'job.sh']
    assert f'D="$HOME"/azimuth/{name}/files/01' in script and 'azimuth/x' not in script
    assert any(c.startswith(f'cd "$HOME"/azimuth/{name}/files/01/azimuth_qtaim') for c in server.commands)
    assert any('с другого сервера: 1' in line for line in lines)
    assert value['molecules'][0]['aim_charges'] == [0.8461, -0.8455]
    known = headless_qtaim_server.record_of(next((tmp_path / 'tables').glob('qtaim-*')))
    assert known['folders'] == [f'~/azimuth/{name}/files/01']
    again = Server()  # watched again: the files are looked for where the job worked
    headless_qtaim_server.run([], None, store=object(), log=lambda line: None, connect=lambda chosen: again,
                              wait=lambda s: None, resume=next((tmp_path / 'tables').glob('qtaim-*')))
    assert any(f'{name}/files/01/azimuth_qtaim' in c for c in again.commands)
    (output.parent / f'{NAME}.molden.input').unlink()
    nothing = Server()
    with pytest.raises(ValueError, match='сделан на сервере other'):
        headless_qtaim_server.run([output], tmp_path / 't3', 8, server='srv', store=object(), log=lambda line: None,
                                  connect=lambda chosen: nothing, wait=lambda s: None)
    assert not nothing.sent and not list((tmp_path / 't3').glob('qtaim-*'))


def test_the_progress_is_counted_while_the_server_works(tmp_path, profile):
    """The owner, 2026-12-17: the counter stood at «0 из 13» for eight hours. The script of the job prints «done
    <name>» after each calculation: the watcher counts those lines at every look at the queue."""
    output = calculation(tmp_path)

    class Counting(Server):
        def text(self, command):
            if 'grep -c' in command:
                self.commands.append(command)
                return '1\n'
            if 'squeue' in command:
                self.looks += 1
                return 'RUNNING|0:05|serv3\n' if self.looks <= 2 else ''
            return super().text(command)

    server, lines = Counting(), []
    headless_qtaim_server.run([output], tmp_path / 'tables', 8, store=object(), log=lines.append,
                              connect=lambda chosen: server, wait=lambda s: None)
    assert lines.count('  на сервере готово 1 из 1') == 1  # said once, not at every look
    counted = next(c for c in server.commands if 'grep -c' in c)
    assert 'slurm-77.out az-nohup.out' in counted and '"^done "' in counted
    jobs = headless.Jobs()
    log = tmp_path / 'q.log'
    log.write_text('Сервер srv: 13 расчётов\nЗадача SLURM 77 в очереди\n  RUNNING\n  на сервере готово 4 из 13\n'
                   '  на сервере готово 5 из 13\n', encoding='utf-8')
    jobs.jobs['q1'] = {'kind': 'qtaim', 'process': type('P', (), {'poll': lambda self: None})(), 'log': log,
                       'out': tmp_path, 'paths': ['a'] * 13, 'started': time.time(), 'where': 'server'}
    said = jobs.status('q1')
    assert said['state'] == 'running' and said['progress'] == '5/13' and 'server' in said['progress_note']


class Process:
    def __init__(self, order, ident):
        self.order, self.ident, self.code = order, ident, None

    def poll(self):
        return self.code

    def wait(self):
        time.sleep(0.05)
        self.code = 0
        self.order.append(('end', self.ident))
        return 0


def test_the_queue_of_this_computer_one_at_a_time(tmp_path, monkeypatch):
    output = calculation(tmp_path)
    jobs, order = headless.Jobs(), []

    def launch(entry):
        ident = next(k for k, v in jobs.jobs.items() if v is entry)
        order.append(('start', ident))
        entry['process'] = Process(order, ident)
        return entry['process']

    monkeypatch.setattr(jobs, '_launch', launch)
    first = jobs.start_qtaim([output], tmp_path / 'a')
    second = jobs.start_qtaim([output], tmp_path / 'b')
    assert first['where'] == 'here' and second['ahead_in_queue'] >= 1
    for _ in range(100):
        if len(order) == 4:
            break
        time.sleep(0.02)
    assert order == [('start', first['job']), ('end', first['job']), ('start', second['job']), ('end', second['job'])]
    assert jobs.status(second['job'])['state'] == 'done'
    with pytest.raises(ValueError, match='не расчёт сервера'):
        jobs.start_qtaim([str(DATA / f'{NAME}.out')], tmp_path / 'c', server='')


def test_the_step_after_a_calculation(tmp_path, monkeypatch):
    output = calculation(tmp_path)
    jobs, started = headless.Jobs(), []
    finished = threading.Event()

    class Done:
        def poll(self):
            return 0

        def text(self, limit=0):
            return output.read_text(encoding='utf-8')

    def start(paths, out, cores=7, metals=True, server=None, hours=None, after=None):
        started.append((Path(paths[0]).name, Path(out).name, cores, metals, server, after))
        finished.set()
        return {'job': 'q9'}

    monkeypatch.setattr(jobs, 'start_qtaim', start)
    jobs.jobs['s1'] = {'kind': 'server', 'program': 'orca', 'job': Done(), 'spec': SimpleNamespace(output=output),
                       'server': 'srv', 'started': 0}
    assert jobs._qtaim_after('s1', True) == {'state': 'waiting', 'where': 'server'}
    assert finished.wait(5)
    for _ in range(50):
        if jobs.jobs['s1']['qtaim'].get('job'):
            break
        time.sleep(0.02)
    assert started == [(f'{NAME}.out', 'qtaim', 8, True, 'srv', 's1')]
    assert jobs.jobs['s1']['qtaim']['job'] == 'q9'
    jobs.jobs['c2'] = {'kind': 'calculation', 'program': 'mopac', 'job': Done(), 'spec': SimpleNamespace(output=output),
                       'started': 0}
    with pytest.raises(ValueError, match='only for ORCA'):
        jobs._qtaim_after('c2', {'where': 'here'})
    jobs.jobs['c3'] = dict(jobs.jobs['c2'], program='orca')
    with pytest.raises(ValueError, match="'here' or"):
        jobs._qtaim_after('c3', {'where': 'server'})  # a calculation of this computer has no server
