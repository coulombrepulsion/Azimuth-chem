"""QTAIM of calculations made on the server, run by Multiwfn of the server — the MCP tool azimuth_qtaim_server and the
step «qtaim» after azimuth_run_server (the owner, 2026-11-29: «а можно это все тоже сделать возможным для расчета mcp
инструментом» — «Оба варианта»).

§1 WHAT
    The outputs given are those of calculations sent to a server from this computer (their folders here hold
    job.json — azimuth/runtime/records: the server, the folder there). One SLURM job on that server runs Multiwfn for
    each of them, one after another on `cores` threads, in <folder there>/azimuth_qtaim: the critical points
    (multiwfn.TOPOLOGY → topology.txt, CPprop.txt) and, for a molecule with a metal, the AIM basins with the charges and
    the delocalization indices (multiwfn_populations.AIM_BONDS → basins.txt). These files are downloaded next to the
    output here (<folder>/qtaim_server/) and the tables are made here from them by headless_qtaim.run — the same
    tables as azimuth_qtaim gives, written to out_folder.
§2 THE MULTIWFN OF THE SERVER
    Found by the job itself: Multiwfn_noGUI or Multiwfn in PATH, else the newest /opt/Multiwfn*/Multiwfn_noGUI,
    ~/Multiwfn*/Multiwfn_noGUI. Its settings.ini is copied into the folder of the run (isupplyEDF = 2: the core of an
    atom with an ECP from its EDF library). Checked on 192.168.2.103 (Multiwfn 2026.4.10 noGUI, Rocky 9): the same
    answers give on CsF of ORCA what Multiwfn 2026.7.15 of macOS gives — «Cs( 1) Core electrons: 46», 3 critical
    points, DI(Cs, F) 0.55122875 (tests/data/multiwfn/csf_ecp/server_*_2026.4.10.txt). No Multiwfn there — the job
    says so and ends; the tool reports it.
§3 THE JOB
    main(argv): python -m azimuth.headless_qtaim_server --out <folder> --cores N [--server title] [--no-metals]
    [--hours H] <output> … — sends the job (sbatch), watches the queue (WAIT s), downloads, makes the tables; its
    lines are the log of azimuth_status (headless.Jobs.start_qtaim with server=…).
§4 SPECIFICATION
    remote_of(output) -> (server title, folder there, base) (ValueError: not a calculation of a server);
    has_metal(molden_text) -> bool; script(items, cores, metals, hours_line=(), setup='') -> text;
    run(paths, out_folder, cores=8, server=None, metals=True, hours=None, store=None, log=print, connect=None,
        wait=None, resume=None, job_id=None) -> dict (the value of headless_qtaim.run); record_of(folder) -> dict.
§5 A SLOW SERVER, A LOST WATCHER (0.380.0)
    A look at the queue or a download that the server does not answer in time is repeated every WAIT s (up to
    PATIENCE); the job is written into RECORD of its folder here as soon as it has a number, and run(resume=folder)
    watches it again without sending anything. A server without SLURM runs the script at once (START).
§7 TESTS tests/core/test_headless_qtaim_server.py (a fake connection: the script, the download, the tables from the
    recorded outputs of the server).
"""

from __future__ import annotations

import argparse
import re
import shlex
import sys
import time
from pathlib import Path

FOLDER = 'azimuth_qtaim'  # next to the calculation on the server
LOCAL = 'qtaim_server'  # next to the output here
FILES = ('topology.txt', 'CPprop.txt', 'basins.txt', 'missing.txt')
WAIT = 30.0  # s between the looks at the queue
PATIENCE = 6 * 3600.0  # s a server may stay silent before the watching gives up (the job there goes on)
RECORD = 'qtaim.json'  # in the folder of the job here: the server, the folder there, the number, the outputs
NOHUP = 'az-nohup.out'  # what the script printed on a server without SLURM
# sbatch where SLURM is; else the script in the background, its process as the number
PID = 'az.pid'  # 0.387.1: the process of the script on a server without SLURM, written there when it starts
START = ('if command -v sbatch >/dev/null 2>&1; then sbatch job.sh; else nohup bash job.sh > az-nohup.out 2>&1 '
         f'< /dev/null & echo $! > {PID}; echo "no SLURM. Submitted batch job $!"; fi')
# the process of a job without SLURM found again (0.387.1): the one written at its start, else a «bash job.sh» whose
# working folder is the folder of the job; «@pid» without a number — no such process (the job has ended)
FIND = ('here=$(pwd -P); found=$(cat ' + PID + ' 2>/dev/null); if [ -z "$found" ]; then for p in $(pgrep -f "bash job.sh" '
        '2>/dev/null); do if [ "$(readlink /proc/$p/cwd 2>/dev/null)" = "$here" ]; then found=$p; fi; done; fi; '
        'echo "@pid $found"')


def remote_of(output):
    from azimuth.runtime import records
    from modules.sextant import remote_job

    output = Path(output)
    info = records.read(output.parent, remote_job.JOB_JSON) or {}
    if not info.get('folder'):
        raise ValueError(f'{output.name}: не расчёт сервера (рядом нет job.json с его папкой на сервере)')
    return info.get('server') or '', str(info['folder']), output.stem


def has_metal(molden_text):
    from azimuth.core_bases import Z
    from modules.spectrum.analysis.contacts import METALS

    inside = False
    for line in (molden_text or '').splitlines():
        head = line.strip()
        if head.startswith('['):
            inside = head.lower().startswith('[atoms]')
            continue
        parts = head.split()
        if inside and len(parts) >= 3:
            try:
                z = int(parts[2])
            except ValueError:
                continue
            symbol = next((s for s, n in Z.items() if n == z), parts[0])
            if symbol in METALS or parts[0].capitalize() in METALS:
                return True
    return False


def _answers(answers):
    return "printf '%s\\n' " + ' '.join(shlex.quote(a) for a in answers)


def script(items, cores, metals, hours_line=(), setup=''):
    """One SLURM job: items — [(folder there, base, with_basins)]."""
    from modules.sextant import cluster
    from modules.sextant.ssh import shell_path
    from modules.spectrum.wavefunction import multiwfn, multiwfn_populations

    head, body = cluster.split_setup(setup or '')
    lines = ['#!/bin/bash -l', '#SBATCH -J azimuth_qtaim', '#SBATCH -N 1', cluster.WHOLE_CORES, '#SBATCH -n 1',
             f'#SBATCH -c {int(cores)}',
             f'#SBATCH --mem={max(4000, 1000 * int(cores))}M', *hours_line, *head, '#SBATCH -o slurm-%j.out',
             '# written by Azimuth: QTAIM of calculations of this server (headless_qtaim_server.py)', '', *body,
             'HERE="${SLURM_SUBMIT_DIR:-$PWD}"', 'cd "$HERE"',
             'MW="$(command -v Multiwfn_noGUI || command -v Multiwfn)"',
             'if [ -z "$MW" ]; then MW="$(ls -d /opt/Multiwfn*/Multiwfn_noGUI "$HOME"/Multiwfn*/Multiwfn_noGUI '
             '2>/dev/null | sort | tail -n 1)"; fi',
             'if [ -z "$MW" ] || [ ! -x "$MW" ]; then echo "Azimuth: Multiwfn not found on this server" >&2; exit 2; fi',
             'echo "Multiwfn: $MW"',
             'MWD="$(dirname "$MW")"',
             'export OMP_STACKSIZE=200M',
             'ulimit -s unlimited 2> /dev/null || true', '']
    for folder, base, basins in items:
        lines += [
            f'D={shell_path(folder)}',
            f'mkdir -p "$D/{FOLDER}" && cd "$D/{FOLDER}" && rm -f {" ".join(FILES)} && {{',
            f'  if [ -f ../{shlex.quote(base + ".molden.input")} ]; then',
            f'    cp ../{shlex.quote(base + ".molden.input")} input.molden',
            '    cp "$MWD/settings.ini" . 2> /dev/null || true',
            f'    {_answers(multiwfn.TOPOLOGY)} | "$MW" input.molden -nt {int(cores)} > topology.txt 2>&1',
        ]
        if basins and metals:
            lines.append(f'    {_answers(multiwfn_populations.AIM_BONDS)} | "$MW" input.molden -nt {int(cores)} '
                         '> basins.txt 2>&1')
        lines += [
            '    rm -f input.molden settings.ini',
            '  else',
            f'    echo "no {base}.molden.input" > missing.txt',
            '  fi',
            '}',
            'cd "$HERE"',
            f'echo "done {base}"',
            '',
        ]
    return '\n'.join(lines + ['exit 0', ''])


def _read(path):
    return Path(path).read_text(encoding='utf-8', errors='replace') if Path(path).is_file() else ''


def recorded(local):
    """(measure, basins) for headless_qtaim.run from the files of the server downloaded into local."""
    from modules.spectrum.analysis import delocalization
    from modules.spectrum.wavefunction import multiwfn, multiwfn_populations

    def measure(program, wavefunction, cores, step):
        missing = _read(local / 'missing.txt').strip()
        if missing:  # the script found no wavefunction file there: said as it is, not «no critical points»
            raise ValueError(f'на сервере нет файла волновой функции ({missing.removeprefix("no ")}) в папке расчёта — '
                             'анализ не считался. Расчёт сделан на другом сервере или файл оттуда удалён')
        text = _read(local / 'topology.txt')
        if not text:
            raise ValueError('с сервера не пришёл вывод Multiwfn (topology.txt): анализ там не считался')
        cps = multiwfn.parse_cps(_read(local / 'CPprop.txt'))
        if not cps:
            raise ValueError('Multiwfn сервера не нашёл критических точек. Конец его вывода:\n' + multiwfn._tail(text))
        warnings = []
        if 'Some (3,-3) may missing' in text:
            warnings.append('Найдены не все максимумы плотности (ядра).')
        return cps, text, multiwfn.version(text), warnings

    def basins(program, path, nuclear, cores, step):
        import numpy as np

        text = _read(local / 'basins.txt')
        if not text:
            raise ValueError('бассейны AIM на сервере не считались')
        results, left_out = multiwfn_populations.parse_basins(text, len(nuclear))
        lidi = delocalization.parse_aim_lidi(text)
        if not results or lidi is None:
            raise ValueError('Multiwfn сервера не проинтегрировал бассейны AIM. Конец его вывода:\n'
                             + multiwfn._tail(text))
        if abs(left_out[0]) > 0.01:
            raise ValueError(f'в бассейнах без ядра {left_out[0]:.3f} e — заряды AIM не определены однозначно')
        charges = tuple(float(v) for v in np.asarray(nuclear, float)
                        + multiwfn_populations.core_electrons(text, len(nuclear)) - results[0])
        return charges, lidi['di'], lidi['li'], text

    return measure, basins


def _patient(call, log, wait, patience=PATIENCE, pause=WAIT):
    """call() asked again while the server does not answer in time or the connection is lost (0.380.0: one slow
    answer of a busy server ended the watching — «Сервер не ответил вовремя» 65 s after sbatch, the job RUNNING; the
    owner, 2026-12-16). Any other refusal, or a silence longer than patience s, is raised."""
    from modules.sextant.ssh import SshError

    silent, told = 0.0, False
    while True:
        try:
            value = call()
        except SshError as exc:
            if exc.kind not in ('timeout', 'connection') or silent >= patience:
                raise
            if not told:
                log(f'  сервер не отвечает ({str(exc).rstrip(".")}) — жду и спрашиваю снова; задание на сервере идёт само')
                told = True
            wait(pause)
            silent += pause
            continue
        if told:
            log('  сервер снова отвечает')
        return value


def record_of(folder):
    """What was written about a job sent from here into its folder (RECORD), or {}."""
    import json

    try:
        found = json.loads((Path(folder) / RECORD).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def run(paths, out_folder=None, cores=8, server=None, metals=True, hours=None, store=None, log=print, connect=None,
        wait=None, resume=None, job_id=None):
    """resume — the folder of a job sent before (<out_folder>/qtaim-…): nothing is sent again, the job is watched
    from where it is and its files are brought; its paths, server and number come from RECORD there, or — for a job
    of an older version — the paths are given again and the number is read from slurm-<number>.out on the server."""
    import json

    from azimuth import headless_qtaim, headless_server
    from modules.sextant import cluster
    from modules.sextant.ssh import shell_path

    wait = wait or time.sleep
    known = record_of(resume) if resume else {}
    if resume and not Path(resume).is_dir():
        raise ValueError(f'нет папки задания: {resume}')
    paths = [Path(p) for p in (paths or known.get('paths') or [])]
    if not paths:
        raise ValueError('не заданы выводы ORCA (paths): у этого задания нет записи о них')
    if resume:
        server = server if server else known.get('server')
        job_id = job_id or known.get('job_id')
        cores, metals = known.get('cores', cores), known.get('metals', metals)
        out_folder = out_folder or known.get('out_folder') or Path(resume).parent
    if not out_folder:
        raise ValueError('out_folder: нужна папка для таблиц')
    items, titles, made_on = [], set(), []
    for path in paths:
        if not path.is_file():
            raise ValueError(f'нет такого файла: {path}')
        title, folder, base = remote_of(path)
        titles.add(title)
        made_on.append(title)
        molden = path.with_name(base + '.molden.input')
        items.append((folder, base, has_metal(_read(molden)) if molden.is_file() else True))
    if not server:
        if len(titles - {''}) > 1:
            raise ValueError('расчёты с разных серверов: укажите server и пути одного сервера')
        server = next(iter(titles - {''}), None)
    if store is None:
        from PySide6.QtCore import QSettings

        from azimuth import settings as az

        import os

        path = os.environ.get(az.ENVIRONMENT, '').strip()
        store = QSettings(path, QSettings.Format.IniFormat) if path else QSettings(az.ORGANISATION, az.APPLICATION)
    chosen = headless_server.profile(store, server)
    connection = (connect or headless_server.connect)(chosen)
    out = Path(out_folder).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    parent = (chosen.folder or '~').strip().rstrip('/') or '~'

    def note(send, remote, number):
        (send / RECORD).write_text(json.dumps(
            {'server': chosen.title(), 'remote': remote, 'job_id': str(number), 'paths': [str(p) for p in paths],
             'cores': int(cores), 'metals': bool(metals), 'out_folder': str(out),
             'folders': [folder for folder, _, _ in items]}, ensure_ascii=False, indent=1),
            encoding='utf-8')

    if resume:
        send = Path(resume)
        remote = known.get('remote') or f'{parent}/{send.name}'
        if len(known.get('folders') or []) == len(items):  # where the job worked (the files brought to another server)
            items = [(there, base, basins) for there, (_, base, basins) in zip(known['folders'], items)]
        log(f'Сервер {chosen.title()}: задание {remote} — подключаюсь снова, ничего не отправляю')
        if not job_id:  # a job of a version without RECORD: SLURM names its log by the number
            listed = _patient(lambda: connection.text(f'cd {shell_path(remote)} && ls -1'), log, wait)
            numbers = [int(n) for n in re.findall(r'^slurm-(\d+)\.out$', listed, re.M)]
            if numbers:
                job_id = str(max(numbers))
            elif NOHUP in listed.split():
                # 0.387.1: a server without SLURM has no number to give — «возобновление требует номер задачи,
                # которого там нет» (the owner, 2026-12-17, .101). Its process is looked for; none — it has ended
                said = _patient(lambda: connection.text(f'cd {shell_path(remote)} && {FIND}'), log, wait)
                found = re.search(r'@pid (\d+)', said or '')
                job_id = found.group(1) if found else ''
                log(f'На сервере нет SLURM: процесс задания {job_id}' if job_id else
                    'На сервере нет SLURM, процесса задания уже нет: оно закончилось — забираю результаты')
            else:
                raise ValueError(f'в {remote} нет ни slurm-<номер>.out, ни {NOHUP}: задание ещё не начиналось или '
                                 'папка не та — укажите номер задачи (slurm_job)')
        if job_id:
            note(send, remote, job_id)
            log(f'Задача {job_id}')
    else:
        hours_line = headless_server.time_directive(chosen, hours)
        if (getattr(chosen, 'partition', '') or '').strip():
            hours_line = hours_line + [f'#SBATCH -p {chosen.partition.strip()}']
        send = out / f'qtaim-{time.strftime("%Y%m%d-%H%M%S")}'
        # 0.380.2: a calculation made on another server has no folder on this one — its wavefunction file goes with
        # the job (files/NN/), or the job is refused before anything is sent. It was sent all the same, found nothing
        # there and ended «done» with empty tables (the owner, 2026-12-17)
        brought = []
        for k, (path, title, (folder, base, basins)) in enumerate(zip(paths, made_on, items)):
            if not title or title == chosen.title():
                continue
            molden = path.with_name(base + '.molden.input')
            if not molden.is_file():
                raise ValueError(f'{path.name}: расчёт сделан на сервере {title}, а анализ отправляется на '
                                 f'{chosen.title()} — там его папки нет, и файла волновой функции {molden.name} нет '
                                 f'рядом с выводом здесь. Отправьте анализ на {title} или получите этот файл')
            brought.append((k, molden))
        send.mkdir(parents=True, exist_ok=True)
        for k, molden in brought:
            import shutil

            place = send / 'files' / f'{k + 1:02d}'
            place.mkdir(parents=True, exist_ok=True)
            shutil.copy(molden, place / molden.name)
            items[k] = (f'{parent}/{send.name}/files/{k + 1:02d}', items[k][1], items[k][2])
        if brought:
            log(f'Расчётов с другого сервера: {len(brought)} — их файлы волновой функции отправляются с заданием')
        (send / 'job.sh').write_text(script(items, cores, metals, hours_line, getattr(chosen, 'setup', '') or ''),
                                     encoding='utf-8', newline='\n')
        remote = f'{parent}/{send.name}'
        log(f'Сервер {chosen.title()}: {len(items)} расчётов, {cores} ядер; папка задания {remote}')
        connection.upload(send, parent)
        # SLURM where it is; a server without it (0.380.0: «sbatch: command not found» on .101) starts the script at
        # once in the background — the number is then its process, as for the calculations sent there
        answer = connection.text(f'cd {shell_path(remote)} && {START}')
        job_id = cluster.submitted(answer)
        if job_id is None:
            raise ValueError('сервер не поставил задание в очередь: ' + answer.strip())
        note(send, remote, job_id)
        log(f'Задача SLURM {job_id} в очереди' if 'no SLURM' not in answer else
            f'На сервере нет SLURM: задание запущено сразу, процесс {job_id}')
    seen, ready = None, 0
    while job_id:  # '' — a job without SLURM whose process has ended: only its files are brought
        state = cluster.queue_state(_patient(lambda: connection.text(cluster.queue_command(job_id)), log, wait))
        if state is None:
            break
        if state != seen:
            log(f'  {state}')
            seen = state
        # 0.384.0: how many of the calculations the job has finished — its script says «done <name>» after each (the
        # counter stood at «0 из 13» for eight hours and moved only after the download; the owner, 2026-12-17)
        try:
            count = int(connection.text(f'cd {shell_path(remote)} && cat slurm-{int(job_id)}.out {NOHUP} 2>/dev/null '
                                        '| grep -c "^done "; true').split()[0])
        except Exception:  # noqa: BLE001 — the progress is a help: a silent server is asked again at the next look
            count = ready
        if count > ready:
            ready = count
            log(f'  на сервере готово {ready} из {len(items)}')
        wait(WAIT)
    said = ''
    for name in (f'slurm-{job_id}.out', NOHUP):
        try:
            connection.download([name], remote, send)
        except Exception:  # noqa: BLE001 — the log of the job is a help, not the result
            continue
        said += _read(send / name)
    if 'Multiwfn not found' in said:
        raise ValueError('на сервере нет Multiwfn (ни в PATH, ни в /opt/Multiwfn*, ни в ~/Multiwfn*)')
    sources = {}
    for path, (folder, base, _) in zip(paths, items):
        local = path.parent / LOCAL
        local.mkdir(exist_ok=True)
        for name in FILES:  # what an earlier job left here is not this job's answer
            (local / name).unlink(missing_ok=True)
        there = f'{folder}/{FOLDER}'
        present = _patient(lambda: connection.text(f'cd {shell_path(there)} 2>/dev/null && ls -1'), log, wait).split()
        _patient(lambda: connection.download([n for n in FILES if n in present], there, local), log, wait)
        if (local / 'missing.txt').is_file():
            log(f'  {path.name}: на сервере нет {base}.molden.input')
        sources[str(path)] = recorded(local)
        molden = path.with_name(base + '.molden.input')
        if not molden.is_file():  # brought back with the calculation; else taken now
            try:
                connection.download([molden.name], folder, path.parent)
            except Exception:  # noqa: BLE001
                pass
    log('Таблицы — здесь')
    return headless_qtaim.run(paths, out, cores, program='Multiwfn сервера', log=log, metals=metals,
                              sources=lambda p: sources.get(str(p)))


def main(argv=None):
    parser = argparse.ArgumentParser(prog='azimuth.headless_qtaim_server')
    parser.add_argument('--out')
    parser.add_argument('--resume')
    parser.add_argument('--slurm-job')
    parser.add_argument('--cores', type=int, default=8)
    parser.add_argument('--server')
    parser.add_argument('--hours', type=int)
    parser.add_argument('--no-metals', action='store_true')
    parser.add_argument('paths', nargs='*')
    args = parser.parse_args(argv)

    def say(line):
        print(line, flush=True)

    try:
        value = run(args.paths, args.out, max(1, args.cores), args.server, not args.no_metals, args.hours, log=say,
                    resume=args.resume, job_id=args.slurm_job)
    except Exception as exc:  # noqa: BLE001 — every failure said in the log of the job
        say(f'Ошибка: {exc}')
        return 2
    from azimuth import headless_qtaim

    return headless_qtaim.outcome(value, say)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.exit(main())
