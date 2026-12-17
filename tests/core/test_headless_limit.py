"""The time limit of a calculation on a server (azimuth/headless_limit.py, 0.387.0): what is left, an extension, the end
at the limit told as such, the calculation taken up from its orbitals. The owner, 2026-12-17: «Лимит времени:
предупреждение при приближении к лимиту SLURM, попытка продления, перезапуск с сохранённых орбиталей после снятия»."""
import json
import os
import signal
import time

import pytest

from azimuth import headless, headless_brief, headless_limit
from modules.sextant import cluster, remote
from modules.sextant.remote import ServerProfile
from modules.sextant.ssh import Connection
from tests import fake_server


class Store:
    def __init__(self, values=None):
        self.values = dict(values or {})

    def value(self, key, default=None):
        return self.values.get(key, default)

    def setValue(self, key, value):
        self.values[key] = value


def store():
    profile = ServerProfile('serv3', '192.0.2.103', 22, 'user', '~/azimuth/calculations')
    return Store({remote.PROFILES_KEY: json.dumps([profile.to_dict()]), remote.CURRENT_KEY: profile.title()})


@pytest.fixture
def server(tmp_path, monkeypatch):
    if os.name == 'nt':
        pytest.skip('the fake server is a set of POSIX scripts')
    return fake_server.install(tmp_path, monkeypatch)


def opener(tmp_path):
    (tmp_path / 'ctl').mkdir(exist_ok=True)
    return lambda profile: Connection(profile, batch=True, control_dir=tmp_path / 'ctl', key=tmp_path / 'no-key')


def until(check, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = check()
        if found:
            return found
        time.sleep(0.1)
    raise AssertionError('not in time')


def test_the_times_of_squeue():
    assert cluster.clock_seconds('1-02:03:04') == 93784 and cluster.clock_seconds('02:03:04') == 7384
    assert cluster.clock_seconds('3:04') == 184 and cluster.clock_seconds('UNLIMITED') is None
    assert cluster.clock_seconds('INVALID') is None and cluster.clock_seconds('') is None
    assert cluster.time_left('RUNNING|3:55:00|n1|5:00|4:00:00\n') == (300, 14400)
    assert cluster.time_left('RUNNING|0:07|serv3') == (None, None)  # a server without SLURM (ps): three fields
    assert cluster.time_left('RUNNING|1:00|n1|UNLIMITED|UNLIMITED') == (None, None)
    # near: a quarter of an hour, or a tenth of a long limit
    assert cluster.near_limit(300, 3600) and cluster.near_limit(900, 3600) and not cluster.near_limit(901, 3600)
    assert cluster.near_limit(1440, 14400) and not cluster.near_limit(1441, 14400) and cluster.near_limit(900)
    assert cluster.near_limit(8 * 3600, 4 * 86400) and not cluster.near_limit(10 * 3600, 4 * 86400)
    assert not cluster.near_limit(None, 14400)
    assert cluster.ended_state('TIMEOUT|4:00:12|n1|0:00|4:00:00') == 'TIMEOUT' and cluster.ended_state('RUNNING|1|n') is None
    assert cluster.queue_state('TIMEOUT|4:00:12|n1|0:00|4:00:00') is None
    assert 'scontrol update JobId=6364 TimeLimit+=12:00:00' in cluster.extend_command('6364', 12)


def test_the_geometry_of_an_input():
    text = '! PBE0\n* xyz 0 1\nO 0 0 0\nH 0 0 1\n*\n\n$new_job\n! PBE0\n* xyz 0 1\nO 0.0 0.0 0.1\nH: 0 0 1.1\n*\n'
    assert headless_limit.input_geometry(text) == (['O 0.0 0.0 0.1', 'H 0 0 1.1'], [2])
    with pytest.raises(ValueError, match='xyz'):
        headless_limit.input_geometry('! PBE0\n* xyzfile 0 1 a.xyz\n')


def test_the_plan_of_a_restart(tmp_path):
    out = tmp_path / 'H2O_PBE0_def2-TZVP.out'
    (tmp_path / 'H2O_PBE0_def2-TZVP.inp').write_text('! PBE0 Opt\n* xyz 0 1\nO 0 0 0\nH 0 0 1\nH 0 1 0\n*\n')
    settings = {'method': 'PBE0', 'basis': 'def2-TZVP', 'pre_basis': 'def2-SVP', 'task': 'Оптимизация'}
    with pytest.raises(ValueError, match='no orbitals'):
        headless_limit.restart_plan(tmp_path, out, settings)
    (tmp_path / 'pre-basis.gbw').write_bytes(b'GBW')  # ended in the first stage: the orbitals of the small basis
    spec, new, used = headless_limit.restart_plan(tmp_path, out, settings, 'water')
    assert new['guess'] == str(tmp_path / 'pre-basis.gbw') and 'pre_basis' not in new and used['geometry'] == 'input'
    assert spec == {'xyz': '3\nwater\nO 0 0 0\nH 0 0 1\nH 0 1 0\n', 'title': 'water'}
    assert settings['pre_basis'] == 'def2-SVP'  # the settings of the first job are not changed
    (tmp_path / 'H2O_PBE0_def2-TZVP.gbw').write_bytes(b'GBW')
    (tmp_path / 'H2O_PBE0_def2-TZVP.xyz').write_text('3\nCoordinates from ORCA-job\n  O 0.0 0.0 0.02\n  H 0.0 0.0 0.98\n  H 0.0 0.97 0.0\n')
    spec, new, used = headless_limit.restart_plan(tmp_path, out, settings)
    assert new['guess'] == str(tmp_path / 'H2O_PBE0_def2-TZVP.gbw') and used['geometry'] == 'last step'
    assert spec['xyz'].splitlines()[2:] == ['O 0.0 0.0 0.02', 'H 0.0 0.0 0.98', 'H 0.0 0.97 0.0'] and spec['title'] == 'H2O'
    (tmp_path / 'H2O_PBE0_def2-TZVP.xyz').write_text('2\nother\nO 0 0 0\nH 0 0 1\n')  # not this molecule: the input
    assert headless_limit.restart_plan(tmp_path, out, settings)[2]['geometry'] == 'input'
    with pytest.raises(ValueError, match='reaction path'):
        headless_limit.restart_plan(tmp_path, out, dict(settings, neb_end={'xyz': '…'}))


def test_near_the_limit_extended_ended_and_taken_up_again(server, tmp_path, monkeypatch):
    monkeypatch.setenv('FAKE_ORCA_STEPS', '400')
    (server / 'time_left').write_text('5:00|4:00:00')
    jobs = headless.Jobs()
    calc = tmp_path / 'calc'
    sent = jobs.start_server('orca', {'smiles': 'O'}, {'task': 'Оптимизация'}, store(), cores=2, root=calc,
                             opener=opener(tmp_path), interval=0.1)
    ident = sent['job']
    # both: the answer of squeue is kept a moment before the state of the job is set (a loaded computer saw «queued»)
    seen = until(lambda: (s := jobs.status(ident)).get('near_limit') and s['state'] == 'running' and s)
    assert seen['state'] == 'running' and seen['time_left_s'] == 300 and 'azimuth_server_extend' in seen['next']
    assert 'До лимита времени осталось 5 мин' in seen['message']
    assert headless_brief.brief(seen)['near_limit'] is True
    # an extension: refused to a user, granted to the administrator — said as the server said
    refused = jobs.extend_server(ident, 12, opener(tmp_path))
    assert refused['extended'] is False and 'denied' in refused['server_said'] and 'administrator' in refused['note']
    (server / 'scontrol_admin').write_text('')
    granted = jobs.extend_server(ident, 12, opener(tmp_path))
    assert granted['extended'] is True and 'note' not in granted and granted['slurm_job'] == '101'
    assert (server / 'scontrol.log').read_text().splitlines() == ['update JobId=101 TimeLimit+=12:00:00'] * 2
    with pytest.raises(ValueError, match='hours'):
        jobs.extend_server(ident, 0, opener(tmp_path))
    with pytest.raises(ValueError, match='still runs'):
        jobs.restart_server(ident, store(), root=calc, opener=opener(tmp_path))
    # the limit: SLURM ends the job, says so in slurm-101.out and lists it as TIMEOUT for a while
    there = server / 'home' / 'azimuth' / 'calculations' / os.path.basename(sent['folder'])
    name = next(there.glob('*.inp')).stem
    (there / f'{name}.gbw').write_bytes(b'GBW of the last cycle')
    queue = server / 'home' / '.queue'
    (queue / '101.timeout').write_text('')
    os.killpg(int((queue / '101.pid').read_text()), signal.SIGKILL)
    with open(there / 'slurm-101.out', 'a') as log:
        log.write('slurmstepd: error: *** JOB 101 ON serv3 CANCELLED AT 2026-12-17T18:00:12 DUE TO TIME LIMIT ***\n')
    ended = until(lambda: (s := jobs.status(ident))['exit_code'] is not None and s)
    assert ended['state'] == 'failed' and ended['timed_out'] is True and 'лимит времени' in ended['message'], ended
    assert f'azimuth_server_restart {{"job": "{ident}"' in ended['next'] and 'time_left_s' not in ended
    with pytest.raises(ValueError, match='not in the queue'):
        jobs.extend_server(ident, 2, opener(tmp_path))
    # taken up again: the same settings, the orbitals it saved as the start, more hours
    (server / 'time_left').unlink()
    monkeypatch.setenv('FAKE_ORCA_STEPS', '3')
    again = jobs.restart_server(ident, store(), cores=2, hours=12, root=calc, opener=opener(tmp_path), interval=0.1)
    assert again['restarted_from'] == ident and again['job'] != ident and again['server_job'] == '102'
    assert again['guess'].endswith(f'{name}.gbw') and again['geometry'] == 'input'
    new = server / 'home' / 'azimuth' / 'calculations' / os.path.basename(again['folder'])
    text = next(new.glob('*.inp')).read_text()
    assert 'MORead' in text and '%moinp "start-orbitals.gbw"' in text and ' Opt' in text
    assert (new / 'start-orbitals.gbw').read_bytes() == b'GBW of the last cycle'
    assert '#SBATCH -t 12:00:00' in (new / 'job.sh').read_text()
    done = until(lambda: (s := jobs.status(again['job']))['exit_code'] is not None and s)
    assert done['state'] == 'finished' and 'timed_out' not in done


def test_only_a_calculation_on_a_server():
    jobs = headless.Jobs()
    with pytest.raises(ValueError, match='no job'):
        jobs.extend_server('s9', 2)
    jobs.jobs['c1'] = {'kind': 'calculation'}
    with pytest.raises(ValueError, match='not a calculation on a server'):
        jobs.restart_server('c1')
