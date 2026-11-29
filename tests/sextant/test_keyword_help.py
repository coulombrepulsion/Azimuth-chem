"""«Что это?» of the input file and the cards of the methods (modules/sextant/keyword_help.py).

Oracles: the pages of the ORCA 6.0 manual and of the Gaussian 16 keywords each text names (the default DefGrid2 and the
largest DefGrid3; MaxIter 3N, at least 50; the TDA on by default in ORCA; NStates 3 in Gaussian; SMD — the recommended
choice for ΔG of solvation), the fractions of exact exchange of the functionals as their authors define them (B3LYP 20 %,
PBE0 25 %, M06-2X 54 %, B2PLYP 53 %).
"""

import json

from azimuth import i18n
from azimuth.core_bases import BASIS_TABLE, METHOD_TABLE
from modules.sextant import keyword_help as kh


def at(kind, line, word, offset=1):
    return kh.help_at(kind, line, line.index(word) + offset)


def test_the_words_of_an_orca_input():
    line = '! B3LYP D3BJ def2-SVP Opt Freq TightSCF CPCM(water) DefGrid3'
    assert at('orca', line, 'TightSCF').word == 'TightSCF' and '10⁻⁸' in at('orca', line, 'TightSCF').text
    assert at('orca', line, 'CPCM').word == 'CPCM' and at('orca', line, 'water').word == 'CPCM'
    assert 'DefGrid2' in at('orca', line, 'DefGrid3').text  # the default named
    assert at('orca', line, 'Opt').source.endswith('geomopt.html')
    assert at('orca', line, 'B3LYP').word == 'B3LYP' and '20 %' in at('orca', line, 'B3LYP').text  # a card
    assert at('orca', line, 'def2-SVP').word == 'def2-SVP'
    assert at('orca', 'tightscf', 'tightscf').word == 'TightSCF'  # without case
    assert '3N' in at('orca', '  MaxIter 200', 'MaxIter').text
    assert at('orca', '%tddft', 'tddft').word == '%tddft' and 'tda' in at('orca', '  tda true', 'tda').text.lower()
    assert kh.help_at('orca', '* xyz 0 1', 3) is None and kh.help_at('orca', '', 0) is None
    assert kh.help_at('psi4', line, 3) is None


def test_the_words_of_a_gaussian_input():
    route = '#P B3LYP/6-31G(d) Opt=(TS,CalcFC,NoEigenTest) Freq EmpiricalDispersion=GD3BJ SCRF=(SMD,Solvent=Water)'
    assert at('gaussian', route, 'TS,').word == 'TS' and at('gaussian', route, 'CalcFC').word == 'CalcFC'
    assert at('gaussian', route, 'Opt').word == 'Opt' and at('gaussian', route, 'GD3BJ').word == 'GD3BJ'
    assert at('gaussian', route, 'Freq').word == 'Freq' and '298,15' in at('gaussian', route, 'Freq').text
    assert 'ΔG' in at('gaussian', route, 'SMD').text  # SCRF, the recommended SMD
    assert at('gaussian', route, 'B3LYP').word == 'B3LYP' and at('gaussian', route, '6-31G').word == '6-31G*'
    assert at('gaussian', '%nprocshared=4', 'nprocshared').word == '%nprocshared'
    i18n.set_language('en')
    try:
        assert at('gaussian', route, 'Freq').text.startswith('Force constants')
        assert kh.method_card('PBE0').text.startswith('Type: A hybrid functional: 25 %')
    finally:
        i18n.set_language('ru')


def test_every_method_and_basis_has_its_card():
    for key in METHOD_TABLE:
        card = kh.method_card(key)
        assert card is not None and card.source, key
        assert all(label in card.text for label in ('Тип:', 'Для чего:', 'Частая ошибка:', 'Дисперсия:')), key
    for key in BASIS_TABLE:
        card = kh.basis_card(key)
        assert card is not None and card.source and 'Тип:' in card.text, key
    assert '54 %' in kh.method_card('M06-2X').text and '53 %' in kh.method_card('B2PLYP').text
    assert kh.method_card('nothing') is None and 'Источник:' in kh.card_text(kh.method_card('HF'))


def test_three_languages_and_a_source_everywhere():
    data = json.loads((kh.DATA / 'keyword_help.json').read_text(encoding='utf-8'))
    for kind in ('orca', 'gaussian'):
        for key, entry in data[kind].items():
            assert all(entry[lang].strip() for lang in ('ru', 'en', 'zh')), key
            assert entry['source'].startswith(('https://www.faccts.de/docs/orca/', 'https://gaussian.com/')), key
    cards = json.loads((kh.DATA / 'method_cards.json').read_text(encoding='utf-8'))
    for group in ('methods', 'bases'):
        for key, card in cards[group].items():
            for field in kh.FIELDS:
                if field in card:
                    assert all(card[field][lang].strip() for lang in ('ru', 'en', 'zh')), (key, field)
