"""«Что нового» sorts Quail's journal into the tabs of the sections (hub/about.split_journal).

Since 0.286.4 every version block of the journal from 0.91.44 on starts with "### <section>": the entries of a
version go to the tab of its section, a general one to «Программа».
"""

import re

import pytest

from hub import about

FIRST = (0, 91, 44)  # the first version of the journal without section headings until 0.286.4
VERSION = re.compile(r'^## (\d+)\.(\d+)\.(\d+)\b')


def blocks(markdown):
    """[(version tuple, [lines of its block])] of the versions of the journal."""
    out = []
    for line in markdown.splitlines():
        found = VERSION.match(line)
        if found:
            out.append((tuple(int(x) for x in found.groups()), []))
        elif line.startswith('## '):
            out.append((None, []))
        elif out:
            out[-1][1].append(line)
    return [(v, lines) for v, lines in out if v is not None]


def test_section_headings():
    assert about.journal_sections('Компас') == ['compass']
    assert about.journal_sections('Секстант и Спектр') == ['sextant', 'spectrum']
    assert about.journal_sections('Compass and Sextant') == ['compass', 'sextant']
    assert about.journal_sections('六分仪与光谱') == ['sextant', 'spectrum']
    assert about.journal_sections('光谱和罗盘') == ['spectrum', 'compass']
    assert about.journal_sections('Секстант и главная') == ['sextant', 'program']
    assert about.journal_sections('Программа') == ['program']
    assert about.journal_sections('0.286.3 — Подписи большой молекулы') is None
    assert about.journal_sections('Windows') is None


def test_combined_heading_goes_to_both_tabs():
    text = ('# Title\n\n## 1.0.1 — today\n\n### Компас и Спектр\n\n- ### 1.0.1 — both\n\nText.\n\n'
            '## 1.0.0 — before\n\n### Программа\n\n- ### 1.0.0 — general\n\nOther.\n')
    parts = about.split_journal(text)
    assert '1.0.1 — both' in parts['compass'] and '1.0.1 — both' in parts['spectrum']
    assert '1.0.1 — both' not in parts['program'] and '1.0.0 — general' in parts['program']
    assert not parts['sextant'].strip()
    assert '## 1.0.0' not in parts['compass']


@pytest.mark.parametrize('language', ['ru', 'en', 'zh'])
def test_every_version_has_a_section(language):
    """The rule for a new entry: its version block starts with the heading of its section."""
    markdown = (about.JOURNAL / f'{language}.md').read_text(encoding='utf-8')
    bare = []
    for version, lines in blocks(markdown):
        if version < FIRST:
            continue
        first = next((line for line in lines if line.strip()), '')
        if not (first.startswith('### ') and about.journal_sections(first[4:])):
            bare.append('.'.join(map(str, version)))
    assert not bare, f'{language}: version blocks without "### <section>": {bare[:10]}'


@pytest.mark.parametrize('language', ['ru', 'en', 'zh'])
def test_recent_entries_fill_the_tabs(language):
    parts = about.split_journal(about.recent((about.JOURNAL / f'{language}.md').read_text(encoding='utf-8')))
    assert parts['program'].lstrip().startswith('# ')
    filled = [key for key in about.SECTION_KEYS if key != 'program' and '## ' in parts[key]]
    assert len(filled) >= 2, (language, filled)


def test_an_empty_section_gets_a_note_of_quill():
    """0.356.7 (the owner: «в разделах, где ничего нет, была надпись от Квил»)."""
    text = '# Title\n\n## 1.0.1 — today\n\n### Компас\n\n- ### 1.0.1 — one\n\nText.\n'
    parts = about.split_journal(text)
    assert about.empty_section(parts['sextant']) and not about.empty_section(parts['compass'])
    for language in ('ru', 'en', 'zh'):
        words = about.PROGRAM[language]
        assert words['quiet'] in about.quiet_note(words) and words['quill_sign'] in about.quiet_note(words)
        assert words['quiet_all'] in about.quiet_note(words, full=True)
    assert 'изменений не было' in about.quiet_note(about.PROGRAM['ru'])
