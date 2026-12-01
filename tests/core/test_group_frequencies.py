"""Characteristic IR frequencies and NMR shifts (azimuth/group_frequencies.py).

Oracles: the ranges lie inside the regions of the methods (IR 400–4000 cm⁻¹, ¹H 0–14 ppm, ¹³C 0–230 ppm) and run from
low to high; the textbook places: 1715 cm⁻¹ — the C=O of a ketone (and of an acid dimer), not of an ester; 2230 cm⁻¹ —
C≡N; 3300 cm⁻¹ — ≡C–H; 7.26 ppm of ¹H — aromatic protons; 200 ppm of ¹³C — the C=O of aldehydes and ketones;
the residual signal of CDCl₃ 7.26 / 77.16 ppm (Fulmer et al. 2010).
"""

from azimuth import group_frequencies as gf


def test_the_ranges():
    for group, vibration, low, high, intensity in gf.IR:
        assert 400 <= low < high <= 4000 and group and vibration and intensity
    for nucleus, environment, low, high in gf.NMR:
        assert low < high and environment and high <= {'¹H': 14, '¹³C': 230}[nucleus]


def test_matching():
    names = lambda rows: {row[0] for row in rows}  # noqa: E731
    assert {'C=O кетона', 'C=O карбоновой кислоты (димер)'} <= names(gf.matching(gf.IR, 1715))
    assert 'C=O сложного эфира' not in names(gf.matching(gf.IR, 1715))
    assert 'C≡N' in names(gf.matching(gf.IR, 2230)) and '≡C–H' in names(gf.matching(gf.IR, 3300))
    assert 'H аренов' in {row[1] for row in gf.matching(gf.NMR, 7.26)}
    assert {'C=O альдегидов', 'C=O кетонов'} <= {row[1] for row in gf.matching(gf.NMR, 200)}
    assert gf.SOLVENTS[0] == ('CDCl₃', '7.26', '77.16')
