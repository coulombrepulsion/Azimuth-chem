"""MP4 of the steps of Compass (modules/compass/view/mp4.py) and «Снимок → Видео MP4» (pictures.save_steps_mp4).

A fake ffmpeg (a Python script) records its arguments, counts the frames frame_00001.png … it is given and writes the
output; one without libx264 fails on it, and the encoder mpeg4 is taken. The oracle is the command line of ffmpeg
(«-framerate», «-c:v libx264», «-pix_fmt yuv420p», the padding to even sides) and the frames: one per step.
"""

import os
import sys
from pathlib import Path

import pytest

from tests.gui_support import *  # noqa: F401,F403

POSIX = pytest.mark.skipif(os.name == 'nt', reason='the fake ffmpeg is a POSIX script')
DATA = Path(__file__).resolve().parents[1] / 'data' / 'gromacs'

FAKE = '''#!{python}
import pathlib, sys
args = sys.argv[1:]
frames = sorted(pathlib.Path(args[args.index('-i') + 1]).parent.glob('frame_*.png'))
pathlib.Path({log!r}).open('a').write(' '.join(args[:-1]) + ' | ' + str(len(frames)) + '\\n')
if {no_x264} and 'libx264' in args:
    print('Unknown encoder libx264')
    sys.exit(1)
pathlib.Path(args[-1]).write_bytes(b'mp4' * len(frames))
'''


def fake_ffmpeg(folder, log, no_x264=False):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'ffmpeg'
    path.write_text(FAKE.format(python=sys.executable, log=str(log), no_x264=no_x264), encoding='utf-8')
    path.chmod(0o755)
    return path


@POSIX
def test_frames_into_an_mp4(app, tmp_path):
    from PySide6.QtGui import QColor, QImage

    from modules.compass.view import mp4

    images = []
    for k in range(3):
        image = QImage(101, 51, QImage.Format.Format_ARGB32)  # odd sides: padded by ffmpeg
        image.fill(QColor(0, 0, 0, 0) if k == 0 else QColor(255, 0, 0))
        images.append(image)
    log = tmp_path / 'log'
    out = mp4.write_mp4(tmp_path / 'a.mp4', images, 12, fake_ffmpeg(tmp_path / 'bin', log))
    assert out.read_bytes() == b'mp4' * 3
    line = log.read_text().splitlines()[0]
    assert line.startswith('-y -loglevel error -framerate 12 -i ') and line.endswith(' | 3')
    assert '-c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -vf pad=ceil(iw/2)*2:ceil(ih/2)*2' in line
    log2 = tmp_path / 'log2'
    mp4.write_mp4(tmp_path / 'b.mp4', images, 12, fake_ffmpeg(tmp_path / 'bin2', log2, no_x264=True))
    assert [line.split(' -pix_fmt')[0].split('-c:v ')[1] for line in log2.read_text().splitlines()] == [
        'libx264 -preset veryfast -crf 20', 'mpeg4 -q:v 3']
    with pytest.raises(ValueError, match='Нет кадров'):
        mp4.write_mp4(tmp_path / 'c.mp4', [], 12, tmp_path / 'bin' / 'ffmpeg')
    with pytest.raises(ValueError, match='не записал'):
        mp4.write_mp4(tmp_path / 'd.mp4', images, 12, Path(sys.executable))  # «python -y …» fails: said


@POSIX
def test_the_steps_of_a_trajectory_as_a_video(window, tmp_path, monkeypatch):
    window.opening_tool.open_path(str(DATA / 'md.xtc'))  # 6 frames of 216 waters (the atoms of md.gro beside)
    assert window.browsing and len(window.drawer.steps) == 6
    tool = window.picture_tool
    monkeypatch.setattr(tool, 'picture_path', lambda suffix: tmp_path / ('video' + suffix))
    log = tmp_path / 'log'
    path = tool.save_steps_mp4(fake_ffmpeg(tmp_path / 'bin', log))
    assert path == tmp_path / 'video.mp4' and path.read_bytes() == b'mp4' * 6
    assert log.read_text().splitlines()[0].endswith(' | 6')
    texts = [a.text() for a in tool.snapshot_menu().actions()]
    assert 'Видео MP4: шаги или траектория' in texts
