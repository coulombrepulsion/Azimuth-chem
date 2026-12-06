"""MP4 video of the steps of Compass (a trajectory of molecular dynamics, the cycles of an optimisation) by ffmpeg.

§1 PURPOSE
    The request of the owner (2026-12-05): «видео запись молдинамики» — the frames of the steps drawer as a video that
    any player and presentation takes (H.264 in MP4, pixels yuv420p), not only the GIF of 256 colours.
§2 ALGORITHM
    write_mp4(path, images, fps, ffmpeg): the QImages saved as frame_00001.png … in a temporary folder (on an opaque
    background — a video has no transparency: the transparent pixels over white), then «ffmpeg -y -framerate fps -i
    frame_%05d.png -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -vf pad=even» (H.264 needs even sides); an
    ffmpeg without libx264 — the MPEG-4 part 2 encoder (mpeg4, -q:v 3) of every build. ffmpeg_program() (0.349.0: of the computer, not of GROMACS) — the ffmpeg
    of .tools/gromacs (installed with GROMACS), else of PATH.
§4 SPECIFICATION
    write_mp4(path, images, fps=FPS, ffmpeg=None) -> Path; ffmpeg_program() -> Path | None; FPS.
§7 TESTS tests/compass/test_mp4.py (a fake ffmpeg: the arguments and the frames it is given).
§8' ROBUSTNESS
    No ffmpeg, no frames, ffmpeg failing with both encoders: ValueError with the end of its output.
"""

import subprocess
import os
import tempfile
from pathlib import Path

from azimuth.i18n import tr

FPS = 10
ENCODERS = (['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20'], ['-c:v', 'mpeg4', '-q:v', '3'])


def ffmpeg_program():
    """ffmpeg of PATH, else of the usual folders of Homebrew and MacPorts (a program started from the Finder has a
    short PATH), else the one a GROMACS of earlier versions of Azimuth brought (.tools/gromacs); None."""
    import shutil
    from pathlib import Path

    from modules.sextant import install_tools

    found = shutil.which('ffmpeg')
    if found:
        return Path(found)
    places = [Path(p) for p in ('/opt/homebrew/bin/ffmpeg', '/usr/local/bin/ffmpeg', '/opt/local/bin/ffmpeg')]
    places += [base / '.tools' / 'gromacs' / 'bin' / 'ffmpeg' for base in install_tools.tool_roots()]
    return next((p for p in places if p.is_file() and os.access(p, os.X_OK)), None)


def _opaque(image):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter

    out = QImage(image.size(), QImage.Format.Format_RGB32)
    out.fill(Qt.GlobalColor.white)
    painter = QPainter(out)
    painter.drawImage(0, 0, image)
    painter.end()
    return out


def write_mp4(path, images, fps=FPS, ffmpeg=None):
    ffmpeg = ffmpeg or ffmpeg_program()
    if ffmpeg is None:
        raise ValueError(tr('Нет ffmpeg — видео MP4 делает он. Поставьте его: на Mac «brew install ffmpeg» в '
                            'Терминале, в Linux — из пакетов системы, в Windows — с ffmpeg.org (и добавьте в PATH).'))
    images = list(images)
    if not images:
        raise ValueError(tr('Нет кадров для видео.'))
    path = Path(path)
    with tempfile.TemporaryDirectory(prefix='azimuth-mp4-') as folder:
        for k, image in enumerate(images, 1):
            if not _opaque(image).save(str(Path(folder) / f'frame_{k:05d}.png'), 'PNG'):
                raise ValueError(tr('Кадр {} не записан.').format(k))
        said = ''
        for encoder in ENCODERS:
            argv = [str(ffmpeg), '-y', '-loglevel', 'error', '-framerate', str(int(fps)), '-i',
                    str(Path(folder) / 'frame_%05d.png'), *encoder, '-pix_fmt', 'yuv420p',
                    '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2', str(path)]
            try:
                done = subprocess.run(argv, capture_output=True, text=True, timeout=600, encoding='utf-8',
                                      errors='replace')
            except (OSError, subprocess.SubprocessError) as exc:
                raise ValueError(tr('ffmpeg не запустился: ') + str(exc)) from None
            if done.returncode == 0 and path.is_file() and path.stat().st_size > 0:
                return path
            said = ' '.join((done.stdout + done.stderr).split())[-300:]
    raise ValueError(tr('ffmpeg не записал видео: ') + said)
