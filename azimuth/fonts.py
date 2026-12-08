"""Inter (SIL Open Font License 1.1), carried in assets/fonts — not the typeface of the windows since 0.244.0.

§0 STATE
    The owner, 2026-11-27: on Windows Inter is drawn sharper than Segoe UI («раньше он был мягче что ли, этот какой-то
    слишком резкий»), so the windows use the font of the system again (azimuth/app_style.py names Segoe UI and
    Helvetica Neue; azimuth/app.py sets nothing). What Inter was brought for — the same widths on every system, §1 —
    is open again: a row that does not fit on Windows is to be laid out anew, not given another font. The files and
    install() stay for a return to it; nothing of the program calls install().

§1 PURPOSE
    The windows were drawn with the font of the system — Helvetica Neue on macOS, Segoe UI on Windows — and the same
    window had other widths and heights on each: a task of Sextant fitted the window of 1133 × 730 on a Mac and not on
    Windows (2026-11-25), and the tests measured another font on every system. The owner, 2026-11-25: the fonts of the
    program go with it, «чтобы он не искал их в других компьютерах». Nothing is downloaded: the files lie in the folder
    of the program.
§2 RULES
    1. install() registers every file of FILES with QFontDatabase once per process and returns FAMILY, or '' when none
       could be loaded (the style sheet then falls back to the system fonts it names after it).
    2. The weights of the style sheet — 400, 500, 600, 700 — have a file each, and an italic of 400. The files keep
       Latin with its first extension, Greek, Russian and Ukrainian Cyrillic, punctuation, super- and subscripts,
       arrows and the mathematical operators (fontTools subset of Inter 4.0); other letters — Chinese among them — come
       from the fonts of the system, as before.
    3. The menus keep the font of the system (azimuth.ui.menu_font_family), the code and the input files a monospace
       one of the system (Menlo, Consolas); the sidebar keeps Golos Text (hub.branding).
    4. The indices (0.369.0, the owner: «оставляй helvetica, индексы пусть будут Inter»): Helvetica Neue draws ¹ ² ³
       lower and smaller than ⁴ … ⁹, so «¹⁴N» jumped. INDEX_FILES — the super- and subscripts of Inter alone, family
       INDEX_FAMILY, with the vertical metrics of Helvetica Neue (tools/make_index_font.py). On macOS install_indices()
       registers them and index_sheet(sheet) names that family first in the font of QWidget: Qt takes each character
       from the first family that has it, so the indices come from Inter and every other one from Helvetica Neue, and
       the lines keep their height. Not on Windows and Linux: there the font of the system is another.
§3 INTERFACE
    FAMILY, FILES, FOLDER; install() -> str; INDEX_FAMILY, INDEX_FILES; install_indices() -> str;
    index_sheet(sheet) -> str.
§4 TESTS
    tests/core/test_fonts.py — every file is there and loads, the four weights and the italic are found, Cyrillic and
    Greek are drawn with it, the style sheet names it first.
"""

from pathlib import Path

FAMILY = 'Inter'
FOLDER = Path(__file__).resolve().parent.parent / 'assets' / 'fonts'
FILES = ('Inter-Regular.otf', 'Inter-Italic.otf', 'Inter-Medium.otf', 'Inter-SemiBold.otf', 'Inter-Bold.otf')
INDEX_FAMILY = 'Azimuth Indices'
INDEX_FILES = tuple(f'AzimuthIndices-{style}.otf' for style in ('Regular', 'Italic', 'Medium', 'SemiBold', 'Bold'))
SYSTEM = "font-family: 'Segoe UI', 'Helvetica Neue', sans-serif;"
_done = []
_indices = []


def install():
    """Register the files of the typeface (once); FAMILY, or '' when nothing could be loaded."""
    if _done:
        return _done[0]
    from PySide6.QtGui import QFontDatabase

    loaded = [QFontDatabase.addApplicationFont(str(FOLDER / name)) for name in FILES if (FOLDER / name).is_file()]
    _done.append(FAMILY if any(i >= 0 for i in loaded) else '')
    return _done[0]


def install_indices(platform=None):
    """Register the fonts of the indices once, on macOS only (rule 4); INDEX_FAMILY, or '' elsewhere or on failure."""
    import sys

    if (platform or sys.platform) != 'darwin':
        return ''
    if _indices:
        return _indices[0]
    from PySide6.QtGui import QFontDatabase

    loaded = [QFontDatabase.addApplicationFont(str(FOLDER / name)) for name in INDEX_FILES if (FOLDER / name).is_file()]
    _indices.append(INDEX_FAMILY if loaded and all(i >= 0 for i in loaded) else '')
    return _indices[0]


def index_sheet(sheet, platform=None):
    """The style sheet with INDEX_FAMILY first in the font of the windows when it is installed (rule 4)."""
    if not install_indices(platform):
        return sheet
    return sheet.replace(SYSTEM, f"font-family: '{INDEX_FAMILY}', 'Helvetica Neue', sans-serif;")
