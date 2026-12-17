"""Short answers about the jobs (azimuth_status brief, a list of jobs at once, the filter of azimuth_jobs).

§1 PURPOSE
    The owner, 2026-12-17: «Статус каждого готового расчёта возвращает всю геометрию, а готовый анализ — все таблицы
    целиком (до 300 КБ текста). Нужен краткий режим, статус сразу для списка заданий и фильтр списка по названию или
    дате».
§2 RULES
    brief(status): the state of the job and the numbers one decides by — no geometry, no tables, no tail of the
    output (its last line only). Of the result of a calculation: the energy, whether it ended and converged, the count
    of imaginary frequencies, what went wrong (the names of the problems); of QTAIM: the files of the tables, how many
    molecules and which failed; the positions of a queue or a batch as one short row each. The whole answer stays
    behind the same call without brief.
    chosen(rows, text, since, kind): the rows of the list of jobs whose id, title, folder, program or server holds
    text (case ignored), started at or after since («2026-12-17», «2026-12-17 14:30», «14:30» — today), of the kind.
§3 INTERFACE brief(status) -> dict; when(text, now=None) -> seconds since the epoch; chosen(rows, text='', since='',
    kind='') -> rows.
§7 TESTS tests/core/test_headless_brief.py.
"""

import time
from datetime import datetime

KEPT = ('job', 'state', 'restored', 'exit_code', 'seconds', 'progress', 'server', 'where', 'folder', 'out_folder', 'cycles',
        'last_energy_hartree', 'slurm_job', 'server_job', 'in_queue', 'at_once', 'counts', 'interaction', 'qtaim', 'after',
        'errors', 'note', 'timed_out', 'waited', 'ahead_in_queue', 'time_left_s', 'near_limit', 'next',
        'restarted_from', 'stages')
RESULT = ('energy_hartree', 'normal_exit', 'optimization_converged', 'scf_failed', 'steps', 'atoms',
          'imaginary_frequencies', 'heat_of_formation_kcal', 'file', 'files', 'hyperfine_mhz', 'error')
ROW = ('position', 'title', 'role', 'job', 'state', 'energy_hartree', 'error')


def brief(status):
    if not isinstance(status, dict):
        return status
    out = {k: status[k] for k in KEPT if k in status and status[k] not in (None, '', [], {})}
    tail = [line for line in str(status.get('tail') or '').splitlines() if line.strip()]
    if tail:
        out['last_line'] = tail[-1][:300]
    found = status.get('result')
    if isinstance(found, dict):
        short = {k: found[k] for k in RESULT if k in found and found[k] not in (None, [], {})}
        if found.get('problems'):
            short['problems'] = [str(p.get('what', p))[:200] if isinstance(p, dict) else str(p)[:200] for p in found['problems']]
        if isinstance(found.get('molecules'), list):  # QTAIM: the tables stay in their files
            short['molecules'] = len(found['molecules'])
            failed = [m for m in found['molecules'] if isinstance(m, dict) and m.get('error')]
            if failed:
                short['failed'] = len(failed)
        path = found.get('reaction_path')
        if isinstance(path, dict):
            short['reaction_path'] = {k: path.get(k) for k in ('barrier_kj', 'reaction_kj', 'climbing_image', 'converged')}
        out['result'] = short
    if isinstance(status.get('positions'), list):
        out['positions'] = [{k: row[k] for k in ROW if k in row and row[k] not in (None, '')} for row in status['positions']]
    return out


def when(text, now=None):
    """The moment «2026-12-17», «2026-12-17 14:30», «2026-12-17T14:30:00» or «14:30» (today) names, s of the epoch."""
    text = str(text).strip()
    now = now or datetime.now()
    for form in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%dT%H:%M', '%Y-%m-%d'):
        try:
            return datetime.strptime(text, form).timestamp()
        except ValueError:
            continue
    for form in ('%H:%M:%S', '%H:%M'):
        try:
            clock = datetime.strptime(text, form)
        except ValueError:
            continue
        return now.replace(hour=clock.hour, minute=clock.minute, second=clock.second, microsecond=0).timestamp()
    raise ValueError(f'since: {text!r} is not a date or a time (2026-12-17, 2026-12-17 14:30, 14:30)')


def chosen(rows, text='', since='', kind=''):
    text, kind = str(text or '').lower(), str(kind or '').lower()
    after = when(since) if since else None
    now = time.time()
    out = []
    for row in rows:
        if kind and str(row.get('kind', '')).lower() != kind:
            continue
        if after is not None and now - float(row.get('seconds') or 0) < after:
            continue
        if text and not any(text in str(row.get(k, '')).lower() for k in ('job', 'title', 'folder', 'program', 'server',
                                                                          'out_folder', 'task')):
            continue
        out.append(row)
    return out
