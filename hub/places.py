"""The places of the program a link of the user manual leads to: a section, an item of the menus of a section.

§1 PURPOSE
    The manual says «Расчёт → Цепочка расчётов». In the PDF that path is a link azimuth://menu/sextant/…: a click
    opens the section in the installed program and shows the item where it is — its menus open one after another and
    the item is highlighted, as a result of «Поиск по меню» (hub/menu_search.reveal). Nothing is run and nothing is
    changed: the item waits for the user, as in the Help menu of macOS.
§2 RULES
    1. A place is named by the section and the Russian path of the item (the keys of the buttons of the panels,
       modules/compass/actions/custom_bar.walk) — the same in every language of the program and of the manual.
    2. The program goes only where its own menus lead: a path that is not an item of the menus of that section now
       is refused and nothing is done (azimuth/links.py keeps the address itself to its form).
    3. docs/manual/places.json — {language: {section: {Russian path: the path as shown in that language}}}: what the
       book (tools/manual_pdf.py) turns into links. It is written by tools/menu_places.py from the menus of the
       program; tests/core/test_manual_links.py says when it is older than the menus.
§3 INTERFACE
    SECTIONS; link_markdown(markdown, lang, path=PLACES) -> the Markdown of the manual with its quoted paths made links
    [«…»](azimuth://menu/<section>/…) — by the PDF (tools/manual_pdf.py) and the dialog of the manual (hub/about.py);
    menu_keys(header) -> {Russian path: shown path} of the menus of a header; find(header, key) ->
    menu_search.Entry | None; match(places, section, quoted) -> (section, key) | None — the place of a path quoted in
    the manual («Расчёт → Цепочка расчётов», or «Цепочка расчётов» under a unique menu).
§4 TESTS
    tests/core/test_manual_links.py, tests/hub/test_places.py.
"""

from __future__ import annotations

ARROW = '→'
# the sections a link may open, in the order of the side panel (the Atlas is the site, home is not a place)
SECTIONS = ('compass', 'crystal', 'sextant', 'spectrum')


def _clean(text):
    return (text or '').replace('&', '').strip()


def _walk(menu, path, shown, out, seen):
    from PySide6.QtWidgets import QWidgetAction

    from azimuth.i18n import source_of

    if menu is None or id(menu) in seen:
        return
    seen.add(id(menu))
    for action in menu.actions():
        if action.isSeparator() or isinstance(action, QWidgetAction) or action.property('menuSearchResult'):
            continue
        title, text = _clean(source_of(action, action.text())), _clean(action.text())
        if not title or not text:
            continue
        key, seen_path = path + (title,), shown + (text,)
        out.setdefault('/'.join(key), '/'.join(seen_path))
        _walk(action.menu(), key, seen_path, out, seen)


def menu_keys(header):
    """{Russian path: path as shown} of every item of the menus of a header and of their submenus."""
    from azimuth.i18n import source_of

    out, seen = {}, set()
    for button in getattr(header, 'menu_buttons', ()):
        try:
            menu, text = button.menu(), _clean(button.text())
            title = _clean(source_of(menu.menuAction(), text)) if menu is not None else ''
        except RuntimeError:
            continue
        if menu is None or not title:
            continue
        _walk(menu, (title,), (text,), out, seen)
    return out


def find(header, key):
    """The item of the Russian path key among the menus of the header, as an entry of «Поиск по меню»."""
    from hub import menu_search

    shown = menu_keys(header).get(key)
    if shown is None:
        return None
    parts = shown.split('/')
    for entry in menu_search.entries(header):
        if entry.widget is None and tuple(entry.path) == tuple(parts[:-1]) and entry.title == parts[-1]:
            return entry
    return None


def _norm(text):
    return ' '.join((text or '').replace('…', '').replace('...', '').replace('ё', 'е').split()).lower()


# the names of the sections in the manuals: a path may start with one («Секстант → Расчёт → …»)
SECTION_NAMES = {'компас': 'compass', 'compass': 'compass', '罗盘': 'compass', 'секстант': 'sextant',
                 'sextant': 'sextant', '六分仪': 'sextant', 'спектр': 'spectrum', 'spectrum': 'spectrum', '光谱': 'spectrum'}


def _search(places, order, section, test):
    """(section, key) of the one item that passes test in the section of the chapter, else of the one other section
    that has one; None (two sections have it: which one is meant is not known)."""
    found = []
    for name in order:
        hits = [key for key, shown in places[name].items() if test([_norm(p) for p in shown.split('/')])]
        if len(hits) == 1:
            if name == section:
                return name, hits[0]
            found.append((name, hits[0]))
        elif len(hits) > 1 and name == section:
            return None  # several in the section the text is about: which one is meant is not known
    return found[0] if len(found) == 1 else None


def match(places, section, quoted):
    """The place (section, Russian key) of a path quoted in the manual, its parts split by «→», or None.
    places: {section: {key: shown}} of one language. Tried in turn, in the section of the chapter first, then in the
    others: the whole path; the path without its first menu; its first menu and its item with submenus between
    (an item moved into a submenu); the longest beginning of two titles or more that is an item («Файл → Настройки… →
    Программы» — the item «Настройки…»). A path may begin with the name of a section («Секстант → Расчёт → …»)."""
    parts = [_norm(p) for p in quoted.split(ARROW)]
    if len(parts) < 2 or not all(parts):
        return None
    if parts[0] in SECTION_NAMES and len(parts) > 2:
        section, parts = SECTION_NAMES[parts[0]], parts[1:]
    order = ([section] if section in places else []) + [s for s in SECTIONS if s != section and s in places]
    tests = (lambda path: path == parts,
             lambda path: len(path) == len(parts) + 1 and path[1:] == parts,
             lambda path: len(path) > len(parts) >= 2 and path[0] == parts[0] and path[-1] == parts[-1]
             and all(p in path for p in parts))
    for test in tests:
        place = _search(places, order, section, test)
        if place:
            return place
    for size in range(len(parts) - 1, 1, -1):
        head = parts[:size]
        place = _search(places, order, section, lambda path: path == head)
        if place:
            return place
    return None


# the quotation marks of the manuals: «…» in Russian and English, “…” in Chinese
QUOTED = __import__('re').compile(r'(«|“)([^«»“”\n]{3,200}?' + ARROW + r'[^«»“”\n]{1,200}?)(»|”)')
# a chapter of the manual and the section of the program it is about (the first words of its heading)
CHAPTERS = (('компас · кристалл', 'crystal'), ('compass · crystal', 'crystal'), ('罗盘 · 晶体', 'crystal'),
            ('компас', 'compass'), ('compass', 'compass'), ('罗盘', 'compass'),
            ('секстант', 'sextant'), ('sextant', 'sextant'), ('六分仪', 'sextant'),
            ('спектр', 'spectrum'), ('spectrum', 'spectrum'), ('光谱', 'spectrum'))


def chapter_section(heading):
    """The section of the program a chapter of the manual is about ('compass' when it is about none of them)."""
    text = ' '.join((heading or '').lower().split())
    return next((section for start, section in CHAPTERS if text.startswith(start)), 'compass')


# a quoted title of one item («Выровнять геометрию») — a link only when it names one item of the menus of the section of
# the chapter and is not a word too common to be that item (the owner, 2026-12-03: «добавь еще больше ссылок по
# мануалу»: the paths with «→» were linked, the items named alone were not)
ANY_QUOTED = __import__('re').compile(r'(«|“)([^«»“”\n]{2,200}?)(»|”)')
COMMON = {'сохранить', 'открыть', 'отменить', 'очистить', 'настройки', 'связи', 'атомы', 'вид', 'файл', 'правка',
          'расчет', 'справка', 'закрыть', 'копировать', 'вставить', 'удалить', 'повторить', 'обновить',
          'save', 'open', 'undo', 'clear', 'settings', 'bonds', 'atoms', 'view', 'file', 'edit', 'calculation', 'help',
          'close', 'copy', 'paste', 'delete', 'redo', 'refresh',
          '保存', '打开', '撤销', '清除', '设置', '键', '原子', '视图', '文件', '编辑', '计算', '帮助', '关闭', '复制', '粘贴',
          '删除', '重做', '刷新'}


def match_title(places, section, quoted):
    """(section, Russian key) of the one item of the menus of the section of the chapter whose own title is quoted
    (its last part, not a menu with items under it), or None."""
    title = _norm(quoted)
    if ARROW in quoted or title in COMMON or len(title) < 3 or section not in places:
        return None
    menus = {_norm(p) for shown in places[section].values() for p in shown.split('/')[:-1]}
    if title in menus:  # a menu, not an item
        return None
    hits = [key for key, shown in places[section].items() if _norm(shown.split('/')[-1]) == title]
    return (section, hits[0]) if len(hits) == 1 else None


def link_paths(text, places, section, make):
    """Every quoted path of text that is an item of the menus — make(quoted text with its marks, section, key)
    in its place, and every quoted title of one item of the section (match_title); the others as they were.
    places: {section: {key: shown}} of the language of the text."""
    def one(found):
        quoted = found.group(2)
        place = match(places, section, quoted) if ARROW in quoted else match_title(places, section, quoted)
        return make(found.group(0), *place) if place else found.group(0)

    return ANY_QUOTED.sub(one, text)


def _places_file():
    from pathlib import Path

    return Path(__file__).resolve().parents[1] / 'docs' / 'manual' / 'places.json'


def link_markdown(markdown, lang, path=None):
    """Every quoted path of the manual that is an item of the menus of the program («Расчёт → Цепочка расчётов») made
    a link [«…»](azimuth://menu/<section>/…): a click opens the section and shows the item. The section is that of the
    chapter («## Секстант» …); not in code blocks, headings, links or `code`. A path that is no item stays text; no
    file of places — the text as it is."""
    import json
    import re

    from azimuth import links

    try:
        known = json.loads((path or _places_file()).read_text(encoding='utf-8')).get(lang, {})
    except (OSError, ValueError, AttributeError):
        return markdown
    out, section, code = [], 'compass', False

    def make(quoted, where, key):
        return f'[{quoted}]({links.menu_address(where, key)})'

    for line in markdown.split('\n'):
        if line.strip().startswith('```'):
            code = not code
        elif not code and line.startswith('## '):
            section = chapter_section(line[3:])
        elif not code and not line.startswith('#'):
            parts = re.split(r'(\[[^\]]*\]\([^)]*\)|`[^`]*`)', line)
            line = ''.join(part if k % 2 else link_paths(part, known, section, make) for k, part in enumerate(parts))
        out.append(line)
    return '\n'.join(out)
