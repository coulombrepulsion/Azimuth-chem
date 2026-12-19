"""The isolines of the home page of the program on the site (tools/site_isolines.py, 0.388.0): the files kept in site/
are what hub/backdrop.py draws — the same lines, strengths and stars."""
import re

import pytest

from hub import backdrop
from tools import site_isolines

NUMBER = re.compile(r'-?\d+(?:\.\d+)?')


def same(made, kept, tolerance=0.11):
    """The two pictures have the same marks and their numbers differ by no more than a rounding of the last digit
    (the lines are computed in floating point: another processor may round a coordinate the other way)."""
    assert NUMBER.sub('#', made) == NUMBER.sub('#', kept)
    a, b = [float(v) for v in NUMBER.findall(made)], [float(v) for v in NUMBER.findall(kept)]
    assert len(a) == len(b) and max(abs(x - y) for x, y in zip(a, b)) <= tolerance


def test_the_files_of_the_site_are_the_lines_of_the_program():
    same(site_isolines.lines(), site_isolines.FILE.read_text(encoding='utf-8'))
    same(site_isolines.stars(), site_isolines.STARS.read_text(encoding='utf-8').strip())


def test_the_picture_is_the_field_of_the_program_with_its_strengths():
    x0, x1, y0, y1 = backdrop.FIELD
    assert site_isolines.box() == (-x0, y1, x1 - x0, y1 - y0) == (264.0, 44.0, 1228.0, 868.0)
    lines = site_isolines.lines()
    assert lines.startswith('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-264 -824 1228 868" width="1228" height="868" '
                            'fill="none" stroke="#000">')
    paths = re.findall(r'<path d="([^"]+)" stroke-opacity="([\d.]+)" stroke-width="([\d.]+)"/>', lines)
    assert len(paths) == len(backdrop.LEVELS) == 10
    for k, (d, alpha, width) in enumerate(paths):  # the strengths of backdrop.isolines × Ornament.STRENGTH (light)
        strong = k % 4 == 1
        fade = 0.55 + 0.45 * min(1.0, k / 4)
        assert float(alpha) == pytest.approx(min(1.0, (0.21 if strong else 0.13) * fade * site_isolines.STRENGTH), abs=0.0006)
        assert float(width) == (1.1 if strong else 0.7)
        assert d.startswith('M') and 'Q' in d
    # every coordinate inside the field
    numbers = [float(v) for d, _, _ in paths for v in NUMBER.findall(d)]
    assert min(numbers[0::2]) >= x0 - 4 and max(numbers[0::2]) <= x1 + 4
    assert min(numbers[1::2]) >= y0 - 4 and max(numbers[1::2]) <= y1 + 4
    assert len(lines) < 60_000  # a picture of the page, not a download


def test_the_strength_is_that_of_the_home_page_of_the_program():
    from hub.chrome import Ornament

    assert site_isolines.STRENGTH == Ornament.STRENGTH[False]


def test_the_stars_stand_at_the_atoms_inside_the_picture():
    stars = site_isolines.stars()
    x0, x1, y0, y1 = backdrop.FIELD
    inside = [(ax, ay, w) for ax, ay, w in backdrop.nitrobenzene() if x0 + 7 <= ax <= x1 - 7 and y0 + 7 <= ay <= y1 - 7]
    polygons = re.findall(r'<polygon points="([^"]+)"/>', stars)
    assert len(polygons) == len(inside) == 6
    for points, (ax, ay, weight) in zip(polygons, inside):
        corners = [tuple(float(v) for v in pair.split(',')) for pair in points.split()]
        assert len(corners) == 8
        r = backdrop.STAR_SIZE.get(weight, backdrop.STAR_HEAVY)
        assert corners[0] == pytest.approx((ax, ay - r), abs=0.06)  # the first tip straight up
    assert f'fill="{backdrop.STAR}"' in stars and 'fill-opacity="0.88"' in stars and 'aria-hidden="true"' in stars


def test_a_thinned_line_keeps_its_ends_and_stays_closed():
    line = [(float(k), 0.0) for k in range(20)]
    assert site_isolines._thin(line) == [(0.0, 0.0), (3.0, 0.0), (6.0, 0.0), (9.0, 0.0), (12.0, 0.0), (15.0, 0.0), (18.0, 0.0), (19.0, 0.0)]
    ring = line + [line[0]]
    thin = site_isolines._thin(ring)
    assert thin[0] == thin[-1] and len(thin) == 8
    assert site_isolines._thin(line[:5]) == line[:5]  # a short line whole
    assert site_isolines._path([(0, 0), (1, 1)]) == 'M0 0L1 1'
    assert site_isolines._path(ring[:4] + [ring[0]]).endswith('Z')
