"""azimuth/slow_switch.py: a slow change of a section is written to slow.log (and profiled when asked)."""

import threading
import time

from azimuth import slow_switch


def busy(seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        sum(range(200))


def test_a_slow_change_is_written_and_profiled_when_asked(tmp_path, monkeypatch):
    monkeypatch.setenv('AZIMUTH_LOG_DIR', str(tmp_path))
    before = threading.active_count()
    watch = slow_switch.SwitchWatch('compass → spectrum', profile=True)
    assert threading.active_count() == before  # no thread of its own: Segmentation fault of 2026-11-30
    watch.mark('change')
    busy(slow_switch.LIMIT + 0.05)
    assert watch.finish() > slow_switch.LIMIT
    text = (tmp_path / slow_switch.LOG).read_text(encoding='utf-8')
    assert 'compass → spectrum:' in text and '· change at' in text and '(busy)' in text  # where the time went
    plain = slow_switch.SwitchWatch('home → compass')
    busy(slow_switch.LIMIT + 0.05)
    plain.finish()
    assert 'home → compass:' in (tmp_path / slow_switch.LOG).read_text(encoding='utf-8')


def test_a_quick_change_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv('AZIMUTH_LOG_DIR', str(tmp_path))
    watch = slow_switch.SwitchWatch('home → compass')
    assert watch.finish() < slow_switch.LIMIT and not (tmp_path / slow_switch.LOG).exists()
    assert watch.finish() == watch.done  # once


def test_offscreen_nothing_is_watched(monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM', 'offscreen')
    watch = slow_switch.watch_switch('home → compass')
    watch.mark('change')
    assert watch.finish() == 0.0 and not isinstance(watch, slow_switch.SwitchWatch)


def test_every_change_of_a_section_is_watched():
    from hub import window_sections

    assert 'watch_switch(' in open(window_sections.__file__, encoding='utf-8').read()


def test_a_file_in_the_folder_of_the_logs_asks_for_the_profile(tmp_path, monkeypatch):
    monkeypatch.setenv('AZIMUTH_LOG_DIR', str(tmp_path))
    monkeypatch.delenv(slow_switch.PROFILE, raising=False)
    assert not slow_switch.profiling()
    (tmp_path / slow_switch.FLAG).write_text('', encoding='utf-8')
    assert slow_switch.profiling()


def test_the_sections_change_at_once():
    # 0.249.60, the owner: «при переходе будто промежуточные кадры с прошлого раздела»
    from hub import window_sections

    assert window_sections.FADE_MS == 0
