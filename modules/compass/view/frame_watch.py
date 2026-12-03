"""The frames of a movement of the model timed, whatever draws it — written to slow.log when the movement is slow.

§1 PURPOSE
    0.286.1/0.286.2 (the owner, 2026-12-03: «открыл молекулу в 492 атома — она заметно подвисает в компасе» → after
    0.286.1 «лагает так же»). The slowness of a large molecule is seen only on the screen of the user, with his graphics
    card: the tests draw without one. Every frame of a movement (a drag, the wheel, a slide of the view) is timed by its
    parts, and how many frames came in a second; when the movement ends and it was slow, one entry is written to
    slow.log (azimuth/slow_switch.py) — what draws the model (VTK in the window, VTK in a hidden window, the built-in
    graphics), the atoms, the frames a second and the milliseconds of every part of a frame.
§2 RULES
    A movement: the frames drawn while view.interactive() is true; its end — the first full frame after them. Slow: fewer
    than FPS frames a second, or more than SLOW a frame on average. The time between the frames counts too (the work of
    the mouse, of Qt and of the system between two pictures), not only the drawing.
§4 SPECIFICATION
    FrameWatch(view): frame(fast, atoms, engine) — a new frame (once per frame, at its start); part(name, seconds) — a
    part of the frame being drawn; report() -> str; write() -> path | None (only when slow).
§7 TESTS
    tests/compass/test_vtk_fast.py.
"""

import time


class FrameWatch:
    SLOW = 0.060  # s of drawing a frame on average
    FPS = 20.0  # frames a second below which a movement is slow

    def __init__(self, view=None):
        self.view = view
        self.parts = {}
        self.frames = 0
        self.atoms = 0
        self.engine = ''
        self.moving = False
        self.first = self.last = 0.0
        self.clock = time.perf_counter

    def frame(self, fast, atoms, engine):
        now = self.clock()
        if fast and not self.moving:
            self.parts, self.frames, self.moving, self.first = {}, 0, True, now
        if not fast and self.moving:
            self.moving = False
            self.write()
        if fast:
            self.frames += 1
            self.atoms, self.engine, self.last = atoms, engine, now

    def part(self, name, seconds):
        if self.moving:
            self.parts[name] = self.parts.get(name, 0.0) + seconds

    def rate(self):
        """Frames a second of the movement (from its first frame to its last)."""
        span = self.last - self.first
        return (self.frames - 1) / span if self.frames > 1 and span > 0 else 0.0

    def drawing(self):
        return sum(self.parts.values()) / self.frames if self.frames else 0.0

    def slow(self):
        return self.frames >= 3 and (self.drawing() > self.SLOW or 0 < self.rate() < self.FPS)

    def report(self):
        if not self.frames:
            return ''
        parts = ', '.join(f'{name} {value / self.frames * 1000:.0f}' for name, value in self.parts.items())
        return (f'Компас · {self.engine}: {self.atoms} атомов, кадров {self.frames}, {self.rate():.1f} кадра/с, '
                f'рисование кадра {self.drawing() * 1000:.0f} мс ({parts})')

    def write(self):
        if not self.slow():
            return None
        try:
            from azimuth.slow_switch import SwitchWatch

            watch = SwitchWatch(self.report())
            watch.done = (self.last - self.first) or self.drawing()
            return watch.write()
        except Exception:  # noqa: BLE001 — a watch never breaks the window
            return None


def watch_of(view):
    """The watch of a view, made on its first frame."""
    watch = getattr(view, '_frame_watch', None)
    if watch is None:
        watch = FrameWatch(view)
        try:
            view._frame_watch = watch
        except AttributeError:
            pass
    return watch
