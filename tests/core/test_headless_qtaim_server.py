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
    assert any(c.startswith(f'cd "$HOME"/azimuth/{name} && sbatch') for c in server.commands)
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
