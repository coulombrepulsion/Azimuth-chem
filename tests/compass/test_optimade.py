"""Calculated crystals from Materials Project and OQMD through OPTIMADE (modules/compass/chemistry/optimade.py) — with a
fake server: no network in the tests.

Oracles: the reduced formulas of OPTIMADE written by hand (elements alphabetically, counts over their divisor: TiO2 →
«O2Ti», Ti2O4 → «O2Ti», NaCl → «ClNa», SrTiO3 → «O3SrTi»); the filter grammar of the OPTIMADE specification
(chemical_formula_reduced="…", elements HAS ALL "…", nelements=N); the record of TiO2 mp-655656 as
optimade.materialsproject.org answered on 2026-12-04 (lattice, sites, _mp_stability); the fields of OQMD as its
info/structures listed them on the same day (_oqmd_delta_e, _oqmd_stability, _oqmd_band_gap, _oqmd_entry_id).
"""

from contextlib import contextmanager
import io
import json
import math
from urllib.parse import parse_qs, urlparse

import pytest

from modules.compass.chemistry import crystal as cr
from modules.compass.chemistry import optimade

MP_TIO2 = {
    'id': 'mp-655656', 'type': 'structures',
    'attributes': {
        'chemical_formula_reduced': 'O2Ti', 'nsites': 12, 'space_group_symbol_hermann_mauguin': 'C2/m',
        'lattice_vectors': [[3.135762, -5.769836, 0.0], [3.135762, 5.769836, 0.0], [0.0, 0.0, 10.463535]],
        'species_at_sites': ['Ti'] * 4 + ['O'] * 8,
        'species': [{'name': 'Ti', 'chemical_symbols': ['Ti'], 'concentration': [1.0]},
                    {'name': 'O', 'chemical_symbols': ['O'], 'concentration': [1.0]}],
        'cartesian_site_positions': [
            [3.135762, -2.9334192414159994, 0.004792299030000001], [4.680331745292, -2.3674157648656547e-16, 0.59981168034],
            [3.135762, 2.9334192414159994, 0.004792299030000001], [1.5911922547080002, -1.0910199951297273e-16, 0.59981168034],
            [1.5974198780400002, 1.567041298912, 10.063440812205], [0.0, 0.0, 1.45920273696],
            [3.135762, -2.9577102509759996, 1.6326986107950001], [4.67410412196, -1.567041298912, 10.063440812205],
            [3.135762, 2.957710250976, 1.6326986107950001], [1.5974198780400002, -1.567041298912, 10.063440812205],
            [4.67410412196, 1.5670412989120002, 10.063440812205], [3.135762, 0.0, 1.5418228093200002]],
        '_mp_stability': {
            'gga_gga+u_r2scan': {'energy_above_hull': 0.3051777808333327, 'formation_energy_per_atom': -3.0168416747222238},
            'gga_gga+u': {'energy_above_hull': 0.3051777808333327, 'formation_energy_per_atom': -3.197308469444444}},
    }}
MP_RUTILE = {'id': 'mp-2657', 'type': 'structures', 'attributes': {
    'chemical_formula_reduced': 'O2Ti', 'nsites': 6, 'space_group_symbol_hermann_mauguin': 'P4_2/mnm',
    '_mp_stability': {'gga_gga+u': {'energy_above_hull': 0.0, 'formation_energy_per_atom': -3.51}}}}
OQMD_RUTILE = {'id': '3962', 'type': 'structures', 'attributes': {
    'chemical_formula_reduced': 'O2Ti', 'nsites': 6, '_oqmd_spacegroup': 'P4_2/mnm', '_oqmd_delta_e': -3.46,
    '_oqmd_stability': 0.0, '_oqmd_band_gap': 1.78, '_oqmd_prototype': 'TiO2', '_oqmd_entry_id': 8053}}


def fake(answers):
    asked = []

    @contextmanager
    def urlopen(request, timeout):
        address = getattr(request, 'full_url', request)
        asked.append(request)
        yield io.BytesIO(answers(address).encode('utf-8'))

    return urlopen, asked


def test_reduced_formulas_and_the_filter():
    assert optimade.reduced('TiO2') == 'O2Ti' == optimade.reduced('Ti2O4') == optimade.reduced('Ti O2')
    assert optimade.reduced('NaCl') == 'ClNa' and optimade.reduced('SrTiO3') == 'O3SrTi'
    assert optimade.reduced('Si') == 'Si' and optimade.reduced('') == ''
    for bad in ('rutile', '2Ti', 'TiO2!'):
        with pytest.raises(ValueError):
            optimade.reduced(bad)
    assert optimade.query('TiO2') == 'chemical_formula_reduced="O2Ti"'
    assert optimade.query(elements=('ti', 'O', 'O'), exact=True) == 'elements HAS ALL "Ti","O" AND nelements=2'
    with pytest.raises(ValueError):
        optimade.query()
    address = optimade.url('mp', 'TiO2', limit=50)
    parsed = urlparse(address)
    assert f'{parsed.scheme}://{parsed.netloc}{parsed.path}' == 'https://optimade.materialsproject.org/v1/structures'
    q = parse_qs(parsed.query)
    assert q['filter'] == ['chemical_formula_reduced="O2Ti"'] and q['page_limit'] == ['50']
    assert '_mp_stability' in q['response_fields'][0]
    assert optimade.url('oqmd', elements=['Si']).startswith('https://oqmd.org/optimade/v1/structures?')
    assert optimade.entry_url('mp', 'mp-2657') == 'https://optimade.materialsproject.org/v1/structures/mp-2657'


def test_the_entries_of_both_databases():
    urlopen, asked = fake(lambda a: json.dumps({'data': [MP_TIO2, MP_RUTILE], 'meta': {'data_returned': 44}}))
    entries, count = optimade.search('mp', 'TiO2', urlopen=urlopen)
    assert count == 44 and [e.id for e in entries] == ['mp-2657', 'mp-655656']  # the stable first
    # the server of Materials Project refuses the signature of Python (403, Cloudflare 1010): the program's own
    assert asked[0].get_header('User-agent').startswith('Azimuth/')
    rutile = entries[0]
    assert (rutile.formula, rutile.group, rutile.sites, rutile.hull, rutile.formation, rutile.gap) == \
        ('O2Ti', 'P4_2/mnm', 6, 0.0, -3.51, None)
    assert rutile.page == 'https://next-gen.materialsproject.org/materials/mp-2657'
    assert math.isclose(entries[1].formation, -3.197308469444444)  # GGA/GGA+U, not r2SCAN
    serve, _ = fake(lambda a: json.dumps({'data': [OQMD_RUTILE], 'meta': {'data_returned': 1}}))
    (one,), count = optimade.search('oqmd', 'TiO2', urlopen=serve)
    assert (one.group, one.formation, one.hull, one.gap, one.prototype) == ('P4_2/mnm', -3.46, 0.0, 1.78, 'TiO2')
    assert one.page == 'https://oqmd.org/materials/entry/8053' and count == 1
    empty, _ = fake(lambda a: json.dumps({'data': [], 'meta': {'data_returned': 0}}))
    assert optimade.search('oqmd', elements=['Xe'], urlopen=empty) == ([], 0)


def test_the_cif_of_an_entry_reads_back():
    serve, asked = fake(lambda a: json.dumps({'data': MP_TIO2}))
    text = optimade.fetch('mp', 'mp-655656', urlopen=serve)
    assert asked[0].full_url == 'https://optimade.materialsproject.org/v1/structures/mp-655656'
    crystal = cr.parse_cif(text)
    c = crystal.cell
    assert math.isclose(c.a, math.hypot(3.135762, 5.769836), abs_tol=1e-4) and math.isclose(c.c, 10.463535, abs_tol=1e-5)
    assert math.isclose(c.gamma, math.degrees(math.acos((3.135762 ** 2 - 5.769836 ** 2) /
                                                       (3.135762 ** 2 + 5.769836 ** 2))), abs_tol=1e-3)
    assert crystal.formula_sum == 'O8 Ti4' and len(crystal.sites) == 12
    wrong, _ = fake(lambda a: json.dumps({'data': {'id': 'mp-1', 'attributes': {}}}))
    with pytest.raises(ValueError):
        optimade.fetch('mp', 'mp-1', urlopen=wrong)
    with pytest.raises(ValueError):
        optimade.entry_url('mp', '../info')


def test_a_busy_server_is_asked_once_more():
    from urllib.error import HTTPError

    tries = []

    @contextmanager
    def urlopen(request, timeout):
        tries.append(request.full_url)
        if len(tries) == 1:
            raise HTTPError(request.full_url, 502, 'Bad Gateway', {}, None)
        yield io.BytesIO(json.dumps({'data': [OQMD_RUTILE], 'meta': {'data_returned': 1}}).encode())

    assert optimade._read(optimade.url('oqmd', 'TiO2'), 5, urlopen, pause=0)['data'][0]['id'] == '3962'
    assert len(tries) == 2

    @contextmanager
    def missing(request, timeout):
        tries.append(request.full_url)
        raise HTTPError(request.full_url, 404, 'Not Found', {}, None)
        yield  # noqa

    tries.clear()
    with pytest.raises(HTTPError):
        optimade._read(optimade.entry_url('oqmd', '1'), 5, missing, pause=0)
    assert len(tries) == 1  # not a busy server: no second try
