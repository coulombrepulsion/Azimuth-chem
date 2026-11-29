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
        wait=None) -> dict (the value of headless_qtaim.run).
§7 TESTS tests/core/test_headless_qtaim_server.py (a fake connection: the script, the download, the tables from the
    recorded outputs of the server).
"""

from __future__ import annotations

import argparse
import shlex
import sys
import time
from pathlib import Path

FOLDER = 'azimuth_qtaim'  # next to the calculation on the server
LOCAL = 'qtaim_server'  # next to the output here
FILES = ('topology.txt', 'CPprop.txt', 'basins.txt', 'missing.txt')
WAIT = 30.0  # s between the looks at the queue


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
    lines = ['#!/bin/bash -l', '#SBATCH -J azimuth_qtaim', '#SBATCH -N 1', '#SBATCH -n 1', f'#SBATCH -c {int(cores)}',
             f'#SBATCH --mem={max(4000, 1000 * int(cores))}M', *hours_line, *head, '#SBATCH -o slurm-%j.out',
             '# written by Azimuth: QTAIM of calculations of this server (headless_qtaim_server.py)', '', *body,
             'cd "$SLURM_SUBMIT_DIR"',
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
            'cd "$SLURM_SUBMIT_DIR"',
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
        text = _read(local / 'topology.txt')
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


def run(paths, out_folder, cores=8, server=None, metals=True, hours=None, store=None, log=print, connect=None,
        wait=None):
    from azimuth import headless_qtaim, headless_server
    from modules.sextant import cluster
    from modules.sextant.ssh import shell_path

    paths = [Path(p) for p in paths]
    items, titles = [], set()
    for path in paths:
        if not path.is_file():
            raise ValueError(f'нет такого файла: {path}')
        title, folder, base = remote_of(path)
        titles.add(title)
        molden = path.with_name(base + '.molden.input')
        items.append((folder, base, has_metal(_read(molden)) if molden.is_file() else True))
    if server is None:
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
    hours_line = headless_server.time_directive(chosen, hours)
    if (getattr(chosen, 'partition', '') or '').strip():
        hours_line = hours_line + [f'#SBATCH -p {chosen.partition.strip()}']
    out = Path(out_folder).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    send = out / f'qtaim-{time.strftime("%Y%m%d-%H%M%S")}'
    send.mkdir(parents=True, exist_ok=True)
    (send / 'job.sh').write_text(script(items, cores, metals, hours_line, getattr(chosen, 'setup', '') or ''),
                                 encoding='utf-8', newline='\n')
    parent = (chosen.folder or '~').strip().rstrip('/') or '~'
    remote = f'{parent}/{send.name}'
    log(f'Сервер {chosen.title()}: {len(items)} расчётов, {cores} ядер; папка задания {remote}')
    connection.upload(send, parent)
    answer = connection.text(f'cd {shell_path(remote)} && sbatch job.sh')
    job_id = cluster.submitted(answer)
    if job_id is None:
        raise ValueError('сервер не поставил задание в очередь: ' + answer.strip())
    log(f'Задача SLURM {job_id} в очереди')
    seen = None
    while True:
        state = cluster.queue_state(connection.text(cluster.queue_command(job_id)))
        if state is None:
            break
        if state != seen:
            log(f'  {state}')
            seen = state
        (wait or time.sleep)(WAIT)
    try:
        connection.download([f'slurm-{job_id}.out'], remote, send)
    except Exception:  # noqa: BLE001 — the log of SLURM is a help, not the result
        pass
    said = _read(send / f'slurm-{job_id}.out')
    if 'Multiwfn not found' in said:
        raise ValueError('на сервере нет Multiwfn (ни в PATH, ни в /opt/Multiwfn*, ни в ~/Multiwfn*)')
    sources = {}
    for path, (folder, base, _) in zip(paths, items):
        local = path.parent / LOCAL
        local.mkdir(exist_ok=True)
        there = f'{folder}/{FOLDER}'
        present = connection.text(f'cd {shell_path(there)} 2>/dev/null && ls -1').split()
        connection.download([n for n in FILES if n in present], there, local)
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
    parser.add_argument('--out', required=True)
    parser.add_argument('--cores', type=int, default=8)
    parser.add_argument('--server')
    parser.add_argument('--hours', type=int)
    parser.add_argument('--no-metals', action='store_true')
    parser.add_argument('paths', nargs='+')
    args = parser.parse_args(argv)

    def say(line):
        print(line, flush=True)

    try:
        run(args.paths, args.out, max(1, args.cores), args.server, not args.no_metals, args.hours, log=say)
    except Exception as exc:  # noqa: BLE001 — every failure said in the log of the job
        say(f'Ошибка: {exc}')
        return 2
    return 0


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.exit(main())
