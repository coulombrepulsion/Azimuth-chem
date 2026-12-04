"""Vector pictures (0.308.0): the model of Compass in SVG and PDF as vectors (modules/compass/view/vector_model.py),
the plots in SVG, PDF and PNG (azimuth/picture_export.py) — the owner, 2026-12-04: «снимки делаются не очень хорошего
качества, еще и растровые. Можно ли сделать векторные снимки?», «сохранить картинку и график тоже надо векторные
делать».
"""

import re
from pathlib import Path

from tests.gui_support import *  # noqa: F401,F403

ROOT = Path(__file__).resolve().parents[2]


def ferrocene():
    from azimuth.core import Atom, Molecule

    text = (ROOT / 'tests' / 'data' / 'orbital_symmetry_groups' / 'Fc_eclipsed_D5h_HF_def2-SVP.inp').read_text()
    atoms = tuple(Atom(m.group(1), *(float(m.group(k)) for k in (2, 3, 4)))
                  for m in re.finditer(r'^\s*([A-Z][a-z]?)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s*$', text, re.M))
    return Molecule('ferrocene', atoms, None)


def test_the_model_in_svg_and_pdf_is_vectors(window, tmp_path):
    window.load_molecule(ferrocene())
    try:
        svg = window.view_tool.save_document('.svg', tmp_path / 'fc.svg')
        text = svg.read_text(encoding='utf-8')
        assert '<image' not in text  # no picture of the renderer in it
        size = window.viewer.size()  # the page is the field as it is painted (a hidden window is laid out by render)
        assert f'viewBox="0 0 {size.width()} {size.height()}"' in text
        assert text.count('radialGradient') >= 21 and 'linearGradient' in text  # 21 atoms, the bonds shaded across
        raster = window.view_tool.save_document('.svg', tmp_path / 'fc_raster.svg', vector=False)
        assert '<image' in raster.read_text(encoding='utf-8')  # «Модель картинкой»: as before
        pdf = window.view_tool.save_document('.pdf', tmp_path / 'fc.pdf')
        data = pdf.read_bytes()
        assert data.startswith(b'%PDF') and b'/Subtype /Image' not in data and b'/Shading' in data
        assert not window.viewer.vector_export  # the field on screen drawn by the renderer again
    finally:
        window.dirty = False
        for d in window.all_documents():
            d.dirty = False


def test_the_scene_back_to_front():
    # a bond starts where it leaves its atom; a near atom is drawn after the bond behind it
    from PySide6.QtGui import QImage, QPainter

    from modules.compass.view import vector_model

    spheres = [(40.0, 40.0, 0.0, 12.0, (200, 0, 0)), (100.0, 40.0, 30.0, 12.0, (0, 0, 200))]
    rods = [((40.0, 40.0, 0.0), (100.0, 40.0, 30.0), 3.0, (200, 0, 0), (0, 0, 200), (0.4, 0.6))]
    calls = []

    class Spy(QPainter):
        def drawEllipse(self, *args):
            calls.append('atom')
            return super().drawEllipse(*args)

        def drawPath(self, *args):
            calls.append('bond')
            return super().drawPath(*args)

    image = QImage(140, 80, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = Spy(image)
    vector_model.draw(painter, spheres, rods)
    painter.end()
    assert calls == ['atom', 'bond', 'bond', 'atom']  # the far atom, its half, the near half, the near atom
    assert vector_model._leave((40.0, 40.0, 0.0), (100.0, 40.0, 30.0), spheres) * 67.08 > 11.9  # leaves at r


def test_a_plot_as_svg_pdf_and_png(app, tmp_path):
    from PySide6.QtWidgets import QLabel

    from azimuth import picture_export

    widget = QLabel('Azimuth')
    widget.resize(200, 80)
    for suffix in ('.svg', '.pdf', '.png'):
        path = picture_export.save(widget, tmp_path / f'plot{suffix}', 'plot')
        assert Path(path).stat().st_size > 0
    assert picture_export.FILTER.startswith('SVG') and 'PDF (*.pdf)' in picture_export.FILTER
    assert b'/Subtype /Image' not in (tmp_path / 'plot.pdf').read_bytes()  # the text as vectors
