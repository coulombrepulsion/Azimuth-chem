"""The isolines of the home page of the program as SVG, for the home page of the site (0.388.0).

§1 PURPOSE
    The owner, 2026-12-18: «а на сайт можно перенести дизайн прозрачного стекла с тенями и размытием за панелями?» The
    glass of the program (hub/backdrop.py §2.5) shows what lies on the background under the panels, blurred — on the
    home page that is the isolines of the model density of nitrobenzene in the lower left corner, with a gold star at
    every atom. The site had a flat page under its cards: nothing to see through a glass. These are the same lines.
§2 ALGORITHM
    The lines of hub.backdrop (density on its grid, marching squares, the pieces joined — segments, chains) written
    as SVG paths smoothed as backdrop.smooth does (through the middles of the pieces, the corners as control points),
    every KEEP-th point kept (the grid is 4 px: the lines stay smooth, the file is a third). The strengths are those
    of the program on its home page (the alpha of a line × Ornament.STRENGTH of the light theme).
    lines() — the picture of the lines, black with their alphas: the page uses it as a mask and gives the colour of
    its theme. stars() — the stars of the atoms, gold, as an <svg> element put into the page.
    Both are FIELD of the program: WIDTH × HEIGHT px, the left edge LEFT px left of the page, the bottom edge BELOW
    px below it.
§3 INTERFACE
    lines() -> str; stars() -> str; box() -> (left, below, width, height); write() -> the file site/isolines.svg.
    python tools/site_isolines.py — writes site/isolines.svg and site/isolines-stars.svg (kept in the repository: the
    build of the site reads the files and needs no Qt; tests/tools/test_site_isolines.py says when it is not what the program draws).
"""

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'site' / 'isolines.svg'
STARS = ROOT / 'site' / 'isolines-stars.svg'  # the <svg> element of the stars, put into the page as it is
KEEP = 3  # every third point of a line of the 4 px grid
STRENGTH = 1.6  # hub/chrome.py Ornament.STRENGTH[False]: the isolines and the stars of the home page


def _field():
    from hub import backdrop

    return backdrop.FIELD


def box():
    """(LEFT, BELOW, WIDTH, HEIGHT) px: how far the picture goes left of the page and below it, and its size."""
    x0, x1, y0, y1 = _field()
    return -x0, y1, x1 - x0, y1 - y0


def _f(value):
    return f'{value:.1f}'.rstrip('0').rstrip('.')


def _path(line):
    """backdrop.smooth as the «d» of an SVG path."""
    if len(line) < 3:
        return 'M' + 'L'.join(f'{_f(x)} {_f(y)}' for x, y in line)
    closed = line[0] == line[-1]
    points = line[:-1] if closed else line
    middles = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(points, points[1:] + points[:1])]
    if closed:
        return f'M{_f(middles[-1][0])} {_f(middles[-1][1])}' + ''.join(
            f'Q{_f(c[0])} {_f(c[1])} {_f(m[0])} {_f(m[1])}' for c, m in zip(points, middles)) + 'Z'
    return (f'M{_f(points[0][0])} {_f(points[0][1])}' + ''.join(
        f'Q{_f(c[0])} {_f(c[1])} {_f(m[0])} {_f(m[1])}' for c, m in zip(points[1:-1], middles[1:-1]))
        + f'L{_f(points[-1][0])} {_f(points[-1][1])}')


def _thin(line, keep=KEEP):
    if len(line) <= 2 * keep:
        return line
    closed = line[0] == line[-1]
    kept = line[:-1:keep] if closed else line[:-1:keep] + [line[-1]]
    return kept + [kept[0]] if closed else kept


def lines():
    import numpy as np

    from hub import backdrop

    x0, x1, y0, y1 = backdrop.FIELD
    xs = np.arange(x0, x1 + backdrop.STEP, backdrop.STEP)
    ys = np.arange(y0, y1 + backdrop.STEP, backdrop.STEP)
    field = backdrop.density(xs, ys)
    parts = []
    for k, level in enumerate(backdrop.LEVELS):
        strong = k % 4 == 1  # as backdrop.isolines
        fade = 0.55 + 0.45 * min(1.0, k / 4)
        alpha = min(1.0, (0.21 if strong else 0.13) * fade * STRENGTH)
        d = ''.join(_path(_thin(line)) for line in backdrop.chains(backdrop.segments(field, xs, ys, level)))
        parts.append(f'<path d="{d}" stroke-opacity="{alpha:.3f}" stroke-width="{1.1 if strong else 0.7}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_f(x0)} {_f(y0)} {_f(x1 - x0)} {_f(y1 - y0)}" '
            f'width="{_f(x1 - x0)}" height="{_f(y1 - y0)}" fill="none" stroke="#000">' + ''.join(parts) + '</svg>\n')


def stars():
    from hub import backdrop

    x0, x1, y0, y1 = backdrop.FIELD
    alpha = min(1.0, backdrop.STAR_ALPHA * STRENGTH)
    found = []
    for ax, ay, weight in backdrop.nitrobenzene():
        r = backdrop.STAR_SIZE.get(weight, backdrop.STAR_HEAVY)
        if not (x0 <= ax - r and ax + r <= x1 and y0 <= ay - r and ay + r <= y1):
            continue  # an atom outside the picture (the ring is left of and below the corner)
        corners = []
        for k in range(8):  # backdrop.star: four points, the inner corners at 0.3 of the span
            a = math.radians(45 * k - 90)
            d = r if k % 2 == 0 else r * 0.3
            corners.append(f'{_f(ax + d * math.cos(a))},{_f(ay + d * math.sin(a))}')
        found.append(f'<polygon points="{" ".join(corners)}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_f(x0)} {_f(y0)} {_f(x1 - x0)} {_f(y1 - y0)}" '
            f'width="{_f(x1 - x0)}" height="{_f(y1 - y0)}" fill="{backdrop.STAR}" fill-opacity="{alpha:.2f}" '
            'aria-hidden="true">' + ''.join(found) + '</svg>')


def write(file=FILE, stars_file=STARS):
    Path(file).write_text(lines(), encoding='utf-8')
    Path(stars_file).write_text(stars() + '\n', encoding='utf-8')
    return Path(file)


if __name__ == '__main__':
    import sys

    sys.path.insert(0, str(ROOT))
    print(write())
