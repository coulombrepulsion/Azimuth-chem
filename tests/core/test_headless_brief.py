"""Short answers about the jobs (azimuth/headless_brief.py; Jobs.statuses, Jobs.listing).

Oracles: by hand — what a short answer has to keep (the state, the energy, convergence, the count of imaginary
frequencies, the names of the problems, the files of the tables of QTAIM) and what it must not carry (the geometry, the
tables, the tail of the output); the moments «since» names, computed with datetime; the size of the answer in characters.
"""

import json
import time
from datetime import datetime

import pytest

from azimuth import headless, headless_brief

GEOMETRY = '40\\nx\\n' + 'C 0.0 0.0 0.0\\n' * 40
STATUS = {'job': 's3-101010', 'state': 'finished', 'exit_code': 0, 'seconds': 4000, 'server': 'srv', 'folder': '/x/calc',
          'slurm_job': '6401', 'cycles': 12, 'tail': 'a\n' * 30 + 'ORCA TERMINATED NORMALLY\n',
          'result': {'energy_hartree': -894.654319, 'normal_exit': True, 'optimization_converged': True, 'steps': 8,
                     'atoms': 40, 'imaginary_frequencies': 0, 'geometry_xyz': GEOMETRY, 'frequencies_cm1': [100.0] * 12,
                     'notes': ['x'], 'file': '/x/calc/a.out',
                     'problems': [{'what': 'SCF не сошёлся', 'why': 'long ' * 200}]}}
QTAIM = {'job': 'q5-111111', 'state': 'finished_with_failures', 'exit_code': 4, 'progress': '13/13', 'out_folder': '/x/t',
         'errors': {'b.out': 'нет файла волновой функции'}, 'tail': 'Готово: таблицы в /x/t\nНе получилось: 1 из 13',
         'result': {'files': {'bonds': '/x/t/qtaim_bonds.csv'}, 'molecules': [{'path': 'a.out', 'error': ''}] * 12 + [
             {'path': 'b.out', 'error': 'нет файла волновой функции'}],
             'tables': {'bonds': {'header': ['a'] * 20, 'rows': [['1.0'] * 20] * 400}}}}


def test_a_short_answer_keeps_what_one_decides_by():
    short = headless_brief.brief(STATUS)
    assert short['state'] == 'finished' and short['slurm_job'] == '6401' and short['last_line'] == 'ORCA TERMINATED NORMALLY'
    assert short['result'] == {'energy_hartree': -894.654319, 'normal_exit': True, 'optimization_converged': True,
                               'steps': 8, 'atoms': 40, 'imaginary_frequencies': 0, 'file': '/x/calc/a.out',
                               'problems': ['SCF не сошёлся']}
    assert 'tail' not in short and 'geometry' not in json.dumps(short)
    assert len(json.dumps(short, ensure_ascii=False)) < 600 < len(json.dumps(STATUS, ensure_ascii=False))
    analysed = headless_brief.brief(QTAIM)
    assert analysed['result'] == {'files': {'bonds': '/x/t/qtaim_bonds.csv'}, 'molecules': 13, 'failed': 1}
    assert analysed['errors'] == {'b.out': 'нет файла волновой функции'} and analysed['progress'] == '13/13'
    assert len(json.dumps(analysed, ensure_ascii=False)) < 500 and len(json.dumps(QTAIM)) > 40_000
    queue = headless_brief.brief({'job': 'b1', 'state': 'running', 'counts': {'running': 2}, 'positions': [
        {'position': 1, 'title': 'm1', 'job': 's1', 'state': 'running', 'folder': '/x/long/path', 'energy_hartree': None}]})
    assert queue['positions'] == [{'position': 1, 'title': 'm1', 'job': 's1', 'state': 'running'}]
    assert headless_brief.brief('text') == 'text'


def test_since_names_a_moment():
    now = datetime(2026, 12, 17, 18, 0, 0)
    assert headless_brief.when('2026-12-17', now) == datetime(2026, 12, 17).timestamp()
    assert headless_brief.when('2026-12-17 14:30', now) == datetime(2026, 12, 17, 14, 30).timestamp()
    assert headless_brief.when('2026-12-17T14:30:05', now) == datetime(2026, 12, 17, 14, 30, 5).timestamp()
    assert headless_brief.when('14:30', now) == datetime(2026, 12, 17, 14, 30).timestamp()
    with pytest.raises(ValueError, match='since'):
        headless_brief.when('yesterday', now)


def test_the_list_of_jobs_is_filtered_and_several_are_asked_at_once(tmp_path):
    rows = [{'job': 's1-1', 'kind': 'server', 'seconds': 7200, 'title': '2026-12-17_Eu_complex_orca', 'server': 'srv'},
            {'job': 'q2-1', 'kind': 'qtaim', 'seconds': 60, 'out_folder': '/x/tables_Tb'},
            {'job': 'c3-1', 'kind': 'calculation', 'seconds': 30, 'program': 'orca', 'folder': '/x/water'}]
    assert [r['job'] for r in headless_brief.chosen(rows, text='eu_')] == ['s1-1']
    assert [r['job'] for r in headless_brief.chosen(rows, kind='QTAIM')] == ['q2-1']
    hour_ago = datetime.fromtimestamp(time.time() - 3600).strftime('%Y-%m-%d %H:%M:%S')
    assert [r['job'] for r in headless_brief.chosen(rows, since=hour_ago)] == ['q2-1', 'c3-1']
    assert headless_brief.chosen(rows) == rows and headless_brief.chosen(rows, text='tb', kind='server') == []

    jobs = headless.Jobs()
    jobs.jobs['t9-1'] = {'kind': 'tests', 'started': time.time() - 5}
    jobs.status = lambda ident, lines=40: dict(STATUS, job=ident) if ident == 's3-101010' else headless.Jobs.status(jobs, ident, lines)
    listed = jobs.listing()
    assert listed[0]['job'] == 't9-1' and listed[0]['started'][:4] == time.strftime('%Y') and jobs.listing(kind='server') == []
    several = jobs.statuses(['s3-101010', 'nothing'])
    assert several[0]['result']['energy_hartree'] == -894.654319 and 'tail' not in several[0]
    assert several[1]['job'] == 'nothing' and 'no job' in several[1]['error']
