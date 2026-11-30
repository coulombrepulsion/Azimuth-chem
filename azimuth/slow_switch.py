"""A slow change of a section written down: how long it took and, asked for, where the time went.

§0 STATE
    0.249.59 (2026-11-30, the owner: «Окна медленно переключаются между разделами, когда молекула рассчитанная одна. Как
    бы это оптимизировать»). In the tests (offscreen) a change takes 60–170 ms; the slowness is seen only on the screen
    of the user — this finds it there. Its first form looked at the stack of the main thread from a thread of its own
    (sys._current_frames): that is not safe in Python 3.13 — the program fell (Segmentation fault, crash.log of
    2026-11-30 05:48). Now nothing but the main thread looks at the main thread.
§1 PURPOSE
    Every change of a section of the hub is timed; one that takes longer than LIMIT (until the event loop is idle
    again, the painting of the new section included) is written to slow.log in the folder of the logs
    (crash_report.log_dir), with its points (change, changed). With AZIMUTH_PROFILE=1 in the environment (or a file
    profile.on in the folder of the logs) the change is
    also profiled (cProfile in the main thread) and the functions that took the time are written with it.
§2 ALGORITHM
    The change ends at the second idle turn of the event loop after it (the first lets the posted paint events run).
    Nothing is written for a quick change; slow.log is cut to LOG_LIMIT bytes. One watch at a time.
§4 SPECIFICATION
    SwitchWatch(what, profile=False) — starts at once; mark(name) — a point in time; finish() -> seconds (writes when
    slow). watch_switch(what) -> a watch that finishes by itself on the second idle turn (Qt); nothing offscreen.
§7 TESTS
    tests/hub/test_slow_switch.py.
"""

import datetime
import io
import os
import time

LIMIT = 0.30  # s: a change of a section slower than this is written down
LOG = 'slow.log'
LOG_LIMIT = 400_000  # bytes of slow.log kept
TOP = 30  # functions written for one slow change (profiled)
PROFILE = 'AZIMUTH_PROFILE'  # =1: the changes are profiled too
FLAG = 'profile.on'  # this file in the folder of the logs: the same


class SwitchWatch:
    def __init__(self, what, profile=False):
        self.what = what
        self.marks = []
        self.done = None
        self.profile = None
        if profile:
            import cProfile

            self.profile = cProfile.Profile()
            self.profile.enable()
        self.start = time.perf_counter()

    def mark(self, name):
        self.marks.append((name, time.perf_counter() - self.start))

    def finish(self):
        if self.done is not None:
            return self.done
        self.done = time.perf_counter() - self.start
        if self.profile is not None:
            self.profile.disable()
        if self.done > LIMIT:
            self.write()
        return self.done

    def report(self):
        lines = [f'{self.what}: {self.done * 1000:.0f} ms']
        lines += [f'  · {name} at {at * 1000:.0f} ms' for name, at in self.marks]
        if self.profile is not None:
            import pstats

            text = io.StringIO()
            pstats.Stats(self.profile, stream=text).sort_stats('cumulative').print_stats(TOP)
            lines.append(text.getvalue().rstrip())
        return '\n'.join(lines)

    def write(self):
        try:
            from azimuth import __version__
            from azimuth.crash_report import log_dir

            path = log_dir() / LOG
            stamp = datetime.datetime.now().isoformat(sep=' ', timespec='seconds')
            with open(path, 'a', encoding='utf-8') as out:
                out.write(f'=== {stamp} · {__version__}\n{self.report()}\n\n')
            if path.stat().st_size > 2 * LOG_LIMIT:
                data = path.read_bytes()[-LOG_LIMIT:]
                cut = data.find(b'\n=== ')
                path.write_bytes(data[cut + 1:] if cut >= 0 else data)
            return path
        except Exception:  # noqa: BLE001 — a watch never breaks the window
            return None


def profiling():
    """AZIMUTH_PROFILE=1, or a file profile.on in the folder of the logs (no setting of the environment needed for a
    program started from the Dock)."""
    if os.environ.get(PROFILE) == '1':
        return True
    try:
        from azimuth.crash_report import log_dir

        return (log_dir() / FLAG).is_file()
    except Exception:  # noqa: BLE001
        return False


class _Quiet:
    """No watch: offscreen (the tests) — the painting there is not that of a screen."""

    def mark(self, name):
        pass

    def finish(self):
        return 0.0


_current = None  # one watch at a time: a new change ends the one before


def watch_switch(what):
    """A watch of a change of a section that ends on the second idle turn of the event loop after it."""
    global _current
    from PySide6.QtCore import QTimer

    if os.environ.get('QT_QPA_PLATFORM') == 'offscreen':
        return _Quiet()
    if _current is not None:
        _current.finish()
    watch = _current = SwitchWatch(what, profile=profiling())
    QTimer.singleShot(0, lambda: QTimer.singleShot(0, watch.finish))
    return watch
