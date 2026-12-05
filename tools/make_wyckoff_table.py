"""Make modules/compass/chemistry/data/wyckoff.json — the Wyckoff positions of the 230 space groups in their standard
settings (origin choice 2, hexagonal axes, unique axis b) from pyxtal 1.1.5 (MIT, © Scott Fredericks, Qiang Zhu; the
text of the licence in data/LICENSE-pyxtal.txt), its file pyxtal/database/wyckoff_list.csv.

    pip download --no-deps pyxtal==1.1.5   # a wheel; nothing installed
    python tools/make_wyckoff_table.py path/to/wyckoff_list.csv [path/to/LICENSE.txt]

For each group the positions from the most special one (letter a) up: [letter, multiplicity, [the coordinates of all
its points in the conventional cell, as 'x, 0, 1/4' texts]]. pyxtal lists them from the general position down; the
letters a, b, c … are given from the end (Pmmm and its 27 positions: the last is α, as in the International Tables).
"""

import ast
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'modules' / 'compass' / 'chemistry' / 'data'
LETTERS = 'abcdefghijklmnopqrstuvwxyzα'


def main(source, licence=None):
    groups = {}
    for row in csv.reader(open(source, encoding='utf-8')):
        if not row or not row[0].strip().isdigit() or len(row) < 2 or not row[1].strip():
            continue
        number = int(row[0])  # the row of group 0 is empty
        positions = ast.literal_eval(row[1])
        special_first = list(reversed(positions))
        groups[str(number)] = [[LETTERS[k], len(points), points] for k, points in enumerate(special_first)]
    if len(groups) != 230:
        raise SystemExit(f'expected 230 groups, found {len(groups)}')
    OUT.joinpath('wyckoff.json').write_text(json.dumps(
        {'source': 'pyxtal 1.1.5 (MIT), pyxtal/database/wyckoff_list.csv; standard settings', 'groups': groups},
        ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    if licence:
        OUT.joinpath('LICENSE-pyxtal.txt').write_text(Path(licence).read_text(encoding='utf-8'), encoding='utf-8')
    print('groups', len(groups))


if __name__ == '__main__':
    main(*sys.argv[1:])
