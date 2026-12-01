"""Characteristic IR frequencies and NMR shifts (azimuth/group_frequencies.py).

Oracles: the ranges lie inside the regions of the methods (IR 400–4000 cm⁻¹, ¹H 0–14 ppm, ¹³C 0–230 ppm), run from
low to high and name a table of Lange's Handbook (15th ed., 1999) of the section they belong to (7.20–7.26 IR, 7.42–7.45
¹H, 7.49 and 7.55 ¹³C); the places read off those tables: 1715 cm⁻¹ — the C=O of a saturated ketone (1725–1705) and of
an acid dimer (1725–1700), not of a saturated ester (1750–1735); 2230 cm⁻¹ — C≡N (2260–2200), an internal C≡C
(2260–2150) and Si–H (2250–2100); 3310 cm⁻¹ — ≡C–H (ca 3300); 7.26 ppm of ¹H — monosubstituted benzenes (7.27 + Δ,
7.45); 200 ppm of ¹³C — aldehydes (182–208) and ketones (192–220, 7.49); acetone 205.8 and cyclohexanone 211.4 (7.55) among the ketones; the
residual signal of CDCl₃ 7.26 / 77.16 ppm and its water 1.56 (Fulmer et al. 2010, tables 1 and 2).
"""

from azimuth import group_frequencies as gf


def test_the_ranges_and_their_tables():
    for group, vibration, low, high, intensity, table in gf.IR:
        assert 400 <= low <= high <= 4000 and group and vibration and intensity
        assert table in {f'7.{n}' for n in range(20, 27)}, (group, table)
    for nucleus, environment, low, high, table in gf.NMR:
        assert low < high and environment and high <= {'¹H': 14, '¹³C': 230}[nucleus]
        assert set(table.split(', ')) <= ({'7.42', '7.44', '7.45'} if nucleus == '¹H' else {'7.49', '7.55'})


def test_matching():
    names = lambda rows: {row[0] for row in rows}  # noqa: E731
    found = names(gf.matching(gf.IR, 1715))
    assert {'C=O кетонов', 'C=O карбоновых кислот (димер)'} <= found and 'C=O сложных эфиров' not in found
    assert {'C≡N', 'C≡C внутренняя', 'Si–H'} == names(gf.matching(gf.IR, 2230))
    assert '≡C–H' in names(gf.matching(gf.IR, 3310)) and '≡C–H' not in names(gf.matching(gf.IR, 3350))
    assert 'H монозамещённых бензолов' in {row[1] for row in gf.matching(gf.NMR, 7.26)}
    assert {'C=O альдегидов', 'C=O кетонов'} <= {row[1] for row in gf.matching(gf.NMR, 200)}
    assert all('C=O кетонов' in {row[1] for row in gf.matching(gf.NMR, d)} for d in (205.8, 211.4))
    assert gf.SOLVENTS[0] == ('CDCl₃', '7.26', '77.16', '1.56')
    assert len(gf.SOLVENTS) == 12 and all(len(row) == 4 for row in gf.SOLVENTS)
