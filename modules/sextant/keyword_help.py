"""«Что это?» of the input file and the cards of the methods and the basis sets (docs/plans/ROADMAP.md, the
handbook: item 4 — the keywords of ORCA and Gaussian, item 5 — the cards of the functionals and the basis sets).

§1 WHAT
    help_at(kind, line, column) — the word of an input of ORCA or Gaussian under the cursor and what it does, with the
    page of the manual it was checked against (data/keyword_help.json: the ORCA 6.0 manual at faccts.de, the keyword
    pages of Gaussian 16 at gaussian.com). A method or a basis set of the line gets its card instead.
    method_card(key), basis_card(key) — the card of a method or a basis set of Sextant (core.METHODS, core.BASES):
    its type, what it is for, the usual mistake, the dispersion (methods), with a source (data/method_cards.json).
§2 RULES
    1. The texts are data in three languages (ru, en, zh); the language of the program chooses (azimuth.i18n.LANG).
    2. ORCA: the word without case; «CPCM(water)» is CPCM, «%geom» the block, a word inside a block its option
       («MaxIter», «nroots»). Gaussian: «Opt=(TS,CalcFC)» — the part under the cursor (TS, CalcFC), else the keyword
       before «=» (Opt); «EmpiricalDispersion=GD3BJ» — GD3BJ.
    3. The method and the basis set: the names of the program in core.METHOD_TABLE / BASIS_TABLE (B3LYP, M062X,
       PBE1PBE, def2SVP, 6-31G(d)) back to the keys of Sextant.
§4 SPECIFICATION
    Help(word, title, text, source); help_at(kind, line, column) -> Help | None; method_card(key) -> Help | None;
    basis_card(key) -> Help | None; card_text(help) -> str; card_html(help) -> str (the source a link).
§7 TESTS tests/sextant/test_keyword_help.py.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / 'data'
TOKEN = re.compile(r'[%\w./+\-*()=,\[\]]+', re.UNICODE)
PART = re.compile(r'[%\w./+\-*\[\]]+', re.UNICODE)
FIELDS = ('type', 'use', 'pitfall', 'dispersion')
LABELS = {'type': {'ru': 'Тип', 'en': 'Type', 'zh': '类型'}, 'use': {'ru': 'Для чего', 'en': 'For', 'zh': '用途'},
          'pitfall': {'ru': 'Частая ошибка', 'en': 'Common mistake', 'zh': '常见错误'},
          'dispersion': {'ru': 'Дисперсия', 'en': 'Dispersion', 'zh': '色散'}}
SOURCE = {'ru': 'Источник', 'en': 'Source', 'zh': '来源'}


@dataclass(frozen=True)
class Help:
    word: str
    title: str
    text: str
    source: str


def _lang():
    from azimuth import i18n

    return i18n.LANG if i18n.LANG in ('ru', 'en', 'zh') else 'ru'


@lru_cache(maxsize=None)
def _keywords():
    return json.loads((DATA / 'keyword_help.json').read_text(encoding='utf-8'))


@lru_cache(maxsize=None)
def _cards():
    return json.loads((DATA / 'method_cards.json').read_text(encoding='utf-8'))


def _card(key, entry):
    lang = _lang()
    text = '\n'.join(f'{LABELS[f][lang]}: {entry[f][lang]}' for f in FIELDS if f in entry)
    return Help(key, key, text, entry.get('source', ''))


def method_card(key):
    entry = _cards()['methods'].get(key)
    return _card(key, entry) if entry else None


def basis_card(key):
    if key and key.startswith('CBS('):
        return _card(key, _cards()['cbs'])
    entry = _cards()['bases'].get(key)
    return _card(key, entry) if entry else None


def card_html(found):
    """The card as rich text: the title bold, its lines, the source a link when it is an address."""
    from html import escape

    lines = '<br>'.join(escape(line) for line in found.text.split('\n'))
    source = found.source
    if source.startswith('http'):
        source = f'<a href="{escape(source)}">{escape(source.split("//", 1)[1].split("/", 1)[0])}</a>'
    else:
        source = escape(source)
    head = f'<b>{escape(found.title)}</b><br>{lines}'
    return head + (f'<br><br><small>{SOURCE[_lang()]}: {source}</small>' if source else '')


def card_text(found):
    lang = _lang()
    return found.text + (f'\n\n{SOURCE[lang]}: {found.source}' if found.source else '')


@lru_cache(maxsize=None)
def _program_names():
    """{(kind, name without case): ('method' | 'basis', key)} from the tables of Sextant."""
    from azimuth.core_bases import BASIS_TABLE, METHOD_TABLE

    out = {}
    for column, kind in ((1, 'orca'), (2, 'gaussian')):
        for key, row in METHOD_TABLE.items():
            if len(row) > column and row[column]:
                out[(kind, row[column].lower())] = ('method', key)
        for key, row in BASIS_TABLE.items():
            if row[column]:
                out[(kind, row[column].lower())] = ('basis', key)
    return out


def _span(pattern, line, column):
    for found in pattern.finditer(line):
        if found.start() <= column <= found.end():
            return found.group(), found.start()
    return None, -1


def _entry(kind, word):
    table = _keywords().get(kind, {})
    lowered = {k.lower(): k for k in table}
    key = lowered.get(word.lower())
    if key is None:
        return None
    entry = table[key]
    return Help(key, key, entry[_lang()], entry['source'])


def _named(kind, word):
    """A method or a basis set of the line by the name of the program."""
    found = _program_names().get((kind, word.lower()))
    if found is None:
        return None
    return method_card(found[1]) if found[0] == 'method' else basis_card(found[1])


def help_at(kind, line, column):
    if kind not in ('orca', 'gaussian') or not line:
        return None
    column = max(0, min(column, len(line)))
    token, start = _span(TOKEN, line, column)
    if not token:
        return None
    if kind == 'gaussian' and '/' in token and not token.startswith('%'):  # «B3LYP/def2SVP»: the side under the cursor
        method, _, basis = token.partition('/')
        word = method if column - start <= len(method) else basis
        return _named(kind, word) or _entry(kind, word)
    if kind == 'orca':
        word = token.split('(')[0]  # CPCM(water)
        for candidate in (word, token):
            found = _entry(kind, candidate) or _named(kind, candidate)
            if found:
                return found
        return None
    # Gaussian: the part under the cursor, then the keyword before «=»
    part, _ = _span(PART, line, column)
    head = token.split('=')[0]
    for candidate in (part, head):
        if candidate:
            found = _entry(kind, candidate) or _named(kind, candidate)
            if found:
                return found
    return None
