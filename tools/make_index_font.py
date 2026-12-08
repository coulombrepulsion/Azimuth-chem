"""Build assets/fonts/AzimuthIndices-*.otf: the super- and subscripts of Inter alone, under a family of their own.

§1 PURPOSE
    Helvetica Neue — the font of the windows on macOS — draws ¹ ² ³ (Latin-1) lower and smaller than ⁴ … ⁹ (U+207x):
    «¹⁴N» jumps (the owner, 2026-12-08: «часто вижу вот такие скачущие цифры в индексе»; «оставляй helvetica,
    индексы пусть будут Inter»). Inter draws them all alike. A font of these characters only, named first in the style
    sheet (azimuth/fonts.py index_family), gives them; every other character falls back to Helvetica Neue.
§2 RULES
    1. CHARACTERS — the superscript and subscript digits, signs and parentheses; nothing else is kept.
    2. The vertical metrics are those of Helvetica Neue (METRICS, per 1000 of the em, measured with Qt on macOS):
       the first family of a font gives the line its height, so the lines stay as high as before.
    3. Inter is under the SIL Open Font License 1.1 without a reserved name: the new family keeps its copyright and
       licence in the name table.
§3 USE
    python3 tools/make_index_font.py (fontTools) — writes the five files; tests/core/test_fonts.py checks them.
"""

from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / 'assets' / 'fonts'
FAMILY = 'Azimuth Indices'
CHARACTERS = '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎'
STYLES = {'Regular': 'Inter-Regular.otf', 'Italic': 'Inter-Italic.otf', 'Medium': 'Inter-Medium.otf',
          'SemiBold': 'Inter-SemiBold.otf', 'Bold': 'Inter-Bold.otf'}
METRICS = {'ascent': 952, 'descent': 213, 'gap': 28}  # Helvetica Neue per 1000 (rule 2)


def build(style, source):
    font = TTFont(FONTS / source)
    options = subset.Options()
    options.name_IDs = ['*']
    options.name_languages = ['*']
    options.notdef_outline = True
    options.layout_features = []
    sub = subset.Subsetter(options)
    sub.populate(unicodes=[ord(c) for c in CHARACTERS])
    sub.subset(font)
    em = font['head'].unitsPerEm
    ascent, descent, gap = (round(METRICS[k] * em / 1000) for k in ('ascent', 'descent', 'gap'))
    hhea, os2 = font['hhea'], font['OS/2']
    hhea.ascent, hhea.descent, hhea.lineGap = ascent, -descent, gap
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = ascent, -descent, gap
    os2.usWinAscent, os2.usWinDescent = ascent + gap, descent
    os2.fsSelection |= 1 << 7  # USE_TYPO_METRICS
    names = font['name']
    full = FAMILY if style == 'Regular' else f'{FAMILY} {style}'
    postscript = 'AzimuthIndices-' + style
    for record in list(names.names):
        if record.nameID in (1, 4, 6, 16, 17, 21, 22, 3):
            names.removeNames(nameID=record.nameID)
    family_1 = FAMILY if style in ('Regular', 'Italic', 'Bold') else f'{FAMILY} {style}'
    sub_1 = style if style in ('Regular', 'Italic', 'Bold') else 'Regular'
    for name_id, value in ((1, family_1), (2, sub_1), (3, f'{postscript};azimuth'), (4, full), (6, postscript),
                           (16, FAMILY), (17, style)):
        names.setName(value, name_id, 3, 1, 0x409)
        names.setName(value, name_id, 1, 0, 0)
    if 'CFF ' in font:
        cff = font['CFF '].cff
        cff.fontNames = [postscript]
        top = cff.topDictIndex[0]
        top.FullName, top.FamilyName = full, FAMILY
    path = FONTS / f'{postscript}.otf'
    font.save(path)
    return path


if __name__ == '__main__':
    for style, source in STYLES.items():
        print(build(style, source))
