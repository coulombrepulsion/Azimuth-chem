"""Files whose content is only in the cloud (azimuth/cloud_files.py). Oracle: the flags of the systems — SF_DATALESS of
macOS (sys/stat.h, 0x40000000), FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS (0x400000), RECALL_ON_OPEN (0x40000), OFFLINE (0x1000)
of Windows."""

import threading
from types import SimpleNamespace

import pytest

from azimuth import cloud_files


@pytest.mark.parametrize('fields, away', [
    ({'st_flags': 0x40000000}, True), ({'st_flags': 0x40}, False), ({'st_file_attributes': 0x400000}, True),
    ({'st_file_attributes': 0x1000}, True), ({'st_file_attributes': 0x20}, False), ({}, False)])
def test_the_flags_of_the_systems(monkeypatch, fields, away):
    monkeypatch.setattr(cloud_files.os, 'stat', lambda path: SimpleNamespace(**fields))
    assert cloud_files.offloaded('x') is away


def test_a_file_on_the_disk_and_one_that_is_not_there(tmp_path):
    here = tmp_path / 'a.out'
    here.write_text('x', encoding='utf-8')
    assert not cloud_files.offloaded(here) and not cloud_files.offloaded(tmp_path / 'none')
    assert not cloud_files.any_offloaded([tmp_path, tmp_path / 'none'])


def test_the_share_is_told_esc_stops_and_a_lost_file_is_passed_over(tmp_path, monkeypatch):
    monkeypatch.setattr(cloud_files, 'PART', 4)
    first, second = tmp_path / 'a', tmp_path / 'b'
    first.write_bytes(b'123456')
    second.write_bytes(b'12')
    told = []
    cloud_files.fetch([first, second], lambda done, total: told.append((done, total)) or True)
    assert told == [(4, 8), (6, 8), (8, 8)]
    with pytest.raises(InterruptedError):
        cloud_files.fetch([first, second], lambda done, total: False)
    real = open
    monkeypatch.setattr('builtins.open', lambda path, *a, **k: (_ for _ in ()).throw(OSError('offline'))
                        if path == first else real(path, *a, **k))
    told.clear()
    cloud_files.fetch([first, second], lambda done, total: told.append(done) or True)
    assert told == [2]


def test_only_what_is_away_is_fetched_and_in_a_thread(tmp_path, monkeypatch):
    from azimuth import tasks

    away, here = tmp_path / 'away', tmp_path / 'here'
    asked = []

    def run_waiting(parent, title, work, total=0, alone=True):
        asked.append(title)
        thread = threading.Thread(target=work, args=(lambda *_: True,))
        thread.start()
        thread.join()

    monkeypatch.setattr(tasks, 'run_waiting', run_waiting)
    monkeypatch.setattr(cloud_files, 'offloaded', lambda path: path == away)
    fetched = []
    monkeypatch.setattr(cloud_files, 'fetch', lambda paths, step=None: fetched.append((paths, threading.current_thread())))
    assert cloud_files.bring(None, [here]) and not asked
    assert cloud_files.bring(None, [away, here]) and len(asked) == 1
    assert fetched[0][0] == [away] and fetched[0][1] is not threading.main_thread()

    def cancelled(*args, **kwargs):
        raise InterruptedError

    monkeypatch.setattr(tasks, 'run_waiting', cancelled)
    assert cloud_files.bring(None, [away]) is False
