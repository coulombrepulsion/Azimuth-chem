"""The links of the manual in the program (0.286.0): hub/places.py — the items of the menus of a section, a quoted path
of the manual matched to one of them, the Markdown made links; the window opens the section and shows the item, runs
nothing."""

import json
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest

import pytest

from hub import places
from tests.hub.test_hub import _until, app, hub, site_opened  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
KNOWN = {
    'compass': {'Файл/Открыть…': 'Файл/Открыть…', 'Справка/Что нового': 'Справка/Что нового',
                'Отображение/Схема отображения': 'Отображение/Схема отображения',
                'Правка/Геометрия/Плоскости групп атомов…': 'Правка/Геометрия/Плоскости групп атомов…',
                'Файл/Настройки…': 'Файл/Настройки…'},
    'crystal': {'Кристалл/Межмолекулярные взаимодействия/Поверхность Хиршфельда…':
                'Кристалл/Межмолекулярные взаимодействия/Поверхность Хиршфельда…',
                'Справка/Что нового': 'Справка/Что нового'},
    'sextant': {'Расчёт/Цепочка расчётов': 'Расчёт/Цепочка расчётов', 'Справка/Что нового': 'Справка/Что нового',
                'Вид/ЯМР': 'Вид/ЯМР'},
    'spectrum': {'Вид/ЯМР': 'Вид/ЯМР', 'Справка/Что нового': 'Справка/Что нового'},
}


@pytest.mark.parametrize('section, quoted, found', [
    ('sextant', 'Расчёт → Цепочка расчётов', ('sextant', 'Расчёт/Цепочка расчётов')),
    ('compass', 'Расчёт → Цепочка расчётов', ('sextant', 'Расчёт/Цепочка расчётов')),  # the only section that has it
    ('sextant', 'Справка → Что нового', ('sextant', 'Справка/Что нового')),  # the header of every section: its own
    ('compass', 'Справка → Что нового', ('compass', 'Справка/Что нового')),
    ('crystal', 'Кристалл → Поверхность Хиршфельда', ('crystal', 'Кристалл/Межмолекулярные взаимодействия/Поверхность Хиршфельда…')),
    ('compass', 'Геометрия → Плоскости групп атомов…', ('compass', 'Правка/Геометрия/Плоскости групп атомов…')),
    ('compass', 'Файл → Настройки… → Программы', ('compass', 'Файл/Настройки…')),  # a tab of the dialog: the item
    ('compass', 'Секстант → Расчёт → Цепочка расчётов', ('sextant', 'Расчёт/Цепочка расчётов')),
    ('compass', 'отображение →  схема отображения', ('compass', 'Отображение/Схема отображения')),  # case, spaces
    ('compass', 'Вид → ЯМР', None),  # in two other sections, not in its own: which one is not known
    ('sextant', 'Дополнительные настройки → Электронное состояние', None),
    ('sextant', 'откуда → куда', None),
    ('sextant', 'Расчёт', None),
])
def test_a_quoted_path_is_matched_to_an_item(section, quoted, found):
    assert places.match(KNOWN, section, quoted) == found


@pytest.mark.parametrize('section, quoted, found', [
    # 2026-12-03, the owner: «добавь еще больше ссылок по мануалу» — an item named alone is a link too
    ('crystal', 'Поверхность Хиршфельда…', ('crystal', 'Кристалл/Межмолекулярные взаимодействия/Поверхность Хиршфельда…')),
    ('compass', 'Плоскости групп атомов', ('compass', 'Правка/Геометрия/Плоскости групп атомов…')),
    ('sextant', 'Цепочка расчётов', ('sextant', 'Расчёт/Цепочка расчётов')),
    ('compass', 'Цепочка расчётов', None),  # only in the section of its chapter
    ('compass', 'Геометрия', None),  # a menu, not an item
    ('compass', 'Сохранить', None),  # too common a word to be that item
    ('compass', 'Открыть…', None),
    ('compass', 'Нет такого пункта', None),
])
def test_a_quoted_title_is_matched_to_an_item_of_its_section(section, quoted, found):
    assert places.match_title(KNOWN, section, quoted) == found


def test_the_markdown_of_the_manual_gets_its_links(tmp_path):
    from azimuth import links

    path = tmp_path / 'places.json'
    path.write_text(json.dumps({'ru': KNOWN}, ensure_ascii=False), encoding='utf-8')
    markdown = '\n'.join(['## Секстант', '«Расчёт → Цепочка расчётов» и «Справка → Что нового».',
                          '`«Расчёт → Цепочка расчётов»` [«Расчёт → Цепочка расчётов»](https://x.org)', '```',
                          '«Расчёт → Цепочка расчётов»', '```', '### «Расчёт → Цепочка расчётов»',
                          '## Компас · Кристалл', '«Справка → Что нового»'])
    lines = places.link_markdown(markdown, 'ru', path).split('\n')
    chain = links.menu_address('sextant', 'Расчёт/Цепочка расчётов')
    assert lines[1] == (f'[«Расчёт → Цепочка расчётов»]({chain}) и '
                        f'[«Справка → Что нового»]({links.menu_address("sextant", "Справка/Что нового")}).')
    assert lines[2] == markdown.split('\n')[2]  # in code and in a link already made: as it was
    assert lines[3:7] == markdown.split('\n')[3:7]  # a block of code, a heading
    assert lines[8] == f'[«Справка → Что нового»]({links.menu_address("crystal", "Справка/Что нового")})'
    assert places.link_markdown(markdown, 'en', path) == markdown  # no places of the language: as it was
    assert places.link_markdown(markdown, 'ru', tmp_path / 'none.json') == markdown


def test_the_chapter_says_the_section():
    assert places.chapter_section('Секстант') == 'sextant'
    assert places.chapter_section('Компас · Кристалл') == 'crystal'
    assert places.chapter_section('Compass · Molecule') == 'compass'
    assert places.chapter_section('光谱') == 'spectrum'
    assert places.chapter_section('Интерфейс и настройки') == 'compass'


def test_a_link_opens_the_section_and_shows_the_item_without_running_it(hub, app):
    from azimuth import links
    from PySide6.QtWidgets import QMenu

    hub.resize(1300, 800)
    hub.show()
    hub.show_section('compass', animate=False)
    QTest.qWait(200)
    ran = []
    entry_key = 'Расчёт/Цепочка расчётов'
    assert hub.open_link(links.menu_address('sextant', entry_key)) == 'sextant'
    assert hub.current == 'sextant'
    entry = places.find(hub.header, entry_key)
    assert entry is not None and entry.action is not None
    entry.action.triggered.connect(lambda *_: ran.append(1))
    assert _until(lambda: getattr(hub, 'place_shown', None) is not None)
    shown = hub.place_shown
    try:
        # the menus open one level a step (menu_search.reveal), the item highlighted at the end
        assert isinstance(shown, QMenu) and _until(lambda: shown.activeAction() is entry.action)
        assert not ran  # shown, not run
    finally:
        for menu in hub.findChildren(QMenu):
            menu.hide()
    # a section alone; an item this version has not — the section stays, nothing else
    hub.place_shown = None
    assert hub.open_link(links.section_address('spectrum')) == 'spectrum' and hub.current == 'spectrum'
    assert hub.open_link(links.menu_address('compass', 'Файл/Нет такого пункта')) == 'compass'
    QTest.qWait(600)
    assert hub.current == 'compass' and hub.place_shown is None
    assert hub.open_link('azimuth://menu/home/Файл') is None


def test_every_item_of_places_json_is_an_item_of_the_menus(hub, app):
    # the file of the book against the menus of the program now, in Russian (all three: tests/core/test_manual_links.py)
    known = json.loads((ROOT / 'docs' / 'manual' / 'places.json').read_text(encoding='utf-8'))['ru']
    hub.resize(1300, 800)
    hub.show()
    for section in places.SECTIONS:
        hub.show_section(section, animate=False)
        QTest.qWait(100)
        assert places.menu_keys(hub.header) == known[section], section
