"""QTAIM of ORCA results without the window — the MCP tool azimuth_qtaim (the owner, 2026-11-28: «Нужен
MCP-инструмент azimuth_qtaim(paths, cores = 7)»).

§1 WHAT
    For every output of ORCA given (<base>.out, e.g. «complex_t.out»), one after another on `cores` processes:
    1. the orbitals — <base>.molden.input next to it, else made from <base>.gbw by orca_2mkl <base> -molden
       (runner.molden_from_gbw: the ORCA chosen in Azimuth, orca_2mkl next to it);
    2. the critical points by Multiwfn (multiwfn.run_topology), the topology and the weak interactions named
       (contacts.classify) with the charge ORCA printed — the same steps as «QTAIM для очереди»
       (modules/spectrum/wavefunction/batch_qtaim.analyse), whose per-molecule tables go to «Анализ» of its folder;
    3. the tables of all of them — batch_qtaim.tables: «summary», «bonds», «contacts» — as CSV in out_folder
       (qtaim_summary.csv, qtaim_bonds.csv, qtaim_contacts.csv) and in qtaim_result.json there.
§2 THE CORE OF HEAVY ATOMS (ECP)
    Cs, Sr and the other heavy atoms of def2 bases carry a pseudopotential (def2-ECP): the Molden file has only the
    valence electrons, and without the density of the core Multiwfn finds no maximum on such a nucleus and wrong
    points near it. Multiwfn adds it from its built-in library of electron density functions (EDF) when it reads a file
    whose atoms lack electrons (settings.ini isupplyEDF = 2, its default; checked on CsF B3LYP/def2-SVP of ORCA 6.0.1
    by orca_2mkl, Multiwfn 2026.7.15 of Homebrew: «Loading electron density functions (EDF) information from
    built-in EDF library», «Cs( 1) Core electrons: 46», the maximum on Cs found). It is checked for every molecule,
    not assumed: the atoms with an ECP read from the Molden file ([Pseudo]), the output of Multiwfn for its lines
    about EDF; a molecule with an ECP and no such line gets the note «EDF не загружена» in its row (`edf` of the
    molecule: True, False, None — no ECP).
§2a THE BONDS OF A METAL (the owner, 2026-11-29: «добавь» — the AIM charges and the delocalization indices)
    A molecule with a metal (contacts.METALS) gets one more run of Multiwfn: the AIM basins integrated once for the
    charges and for LI and DI (multiwfn_populations.run_aim_bonds: 17 → … → 7 → 4); its contacts are named again with
    them (contacts.classify(…, aim)): DI of every bond, the AIM charge of the metal, the charge of the ligand as a
    whole — neutral, anion, cation. CsF B3LYP/def2-SVP: q(Cs) +0.846, q(F) −0.845, DI 0.551. metals=False skips it
    (minutes for a large complex).
§3 THE JOB
    main(argv) — `python -m azimuth.headless_qtaim --out <folder> --cores 7 <output> …`: a process of its own, started
    by headless.Jobs.start_qtaim; its lines are the log azimuth_status shows; the result JSON at the end.
§4 SPECIFICATION
    base_of(path) -> Path; charge_of(text) -> int; molden_of(output, configured=None) -> Path (ValueError: no .gbw,
    no orca_2mkl); ecp_atoms(molden_text) -> [(index, symbol)]; edf_loaded(multiwfn_text) -> bool;
    run(paths, out_folder, cores=7, orca=None, program=None, step=None, log=print, analyse=None, measure=None) -> dict
    (measure — multiwfn.run_topology, a recorded one in the tests; sources(path) -> (measure, basins) | None — the
    outputs of Multiwfn made on the server, headless_qtaim_server);
    main(argv=None) -> int.
§7 TESTS tests/core/test_headless_qtaim.py (the recorded topology of CsF with EDF by Multiwfn; the molden made by a
    fake orca_2mkl; the tables written; an ECP atom without EDF said).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

CHARGE = re.compile(r'Total Charge\s+Charge\s*\.+\s*(-?\d+)')
FILES = {'summary': 'qtaim_summary.csv', 'bonds': 'qtaim_bonds.csv', 'contacts': 'qtaim_contacts.csv'}
RESULT = 'qtaim_result.json'
EDF_MARKERS = ('Core electrons', 'EDF')  # «Cs(    1)  Core electrons:  46» when it loads them


def base_of(path):
    path = Path(path)
    return path.with_suffix('') if path.suffix.lower() in ('.out', '.log') else path


def charge_of(text):
    found = CHARGE.findall(text or '')
    return int(found[-1]) if found else 0


def molden_of(output, configured=None):
    """<base>.molden.input next to the output, made from <base>.gbw by orca_2mkl when it is not there."""
    from modules.sextant import runner

    base = base_of(output)
    target = base.with_name(base.name + '.molden.input')
    if target.is_file():
        return target
    return runner.molden_from_gbw(base.with_name(base.name + '.gbw'), configured)


def ecp_atoms(molden_text):
    """The atoms of a Molden file whose core a pseudopotential took: [(1-based index, symbol)]. orca_2mkl keeps the
    atomic number in [Atoms] («Cs 1 55 x y z») and lists them in [Pseudo] with the charge of the valence («Cs 1 9»,
    CsF B3LYP/def2-SVP, ORCA 6.0.1); other writers put that charge into the third column of [Atoms] — both are read."""
    from azimuth.core_bases import Z

    found, section = {}, ''
    for line in (molden_text or '').splitlines():
        head = line.strip()
        if head.startswith('['):
            section = head.lower().split(']')[0] + ']'
            continue
        parts = head.split()
        if section not in ('[atoms]', '[pseudo]') or len(parts) < 3:
            continue
        try:
            symbol, index, charge = parts[0][:1].upper() + parts[0][1:].lower(), int(parts[1]), int(float(parts[2]))
        except ValueError:
            continue
        z = Z.get(symbol, 0)
        if z and charge < z and (section == '[pseudo]' or len(parts) >= 6):
            found[index] = symbol
    return sorted(found.items())


def edf_loaded(multiwfn_text):
    return any(marker in (multiwfn_text or '') for marker in EDF_MARKERS)


def run(paths, out_folder, cores=7, orca=None, program=None, step=None, log=print, analyse=None, measure=None,
        metals=True, basins=None, sources=None):
    from modules.spectrum.wavefunction import batch_qtaim, field_tables, multiwfn

    analyse = analyse or batch_qtaim.analyse
    measure = measure or multiwfn.run_topology
    from modules.spectrum.wavefunction import multiwfn_populations

    basins = basins or multiwfn_populations.run_aim_bonds
    out = Path(out_folder)
    out.mkdir(parents=True, exist_ok=True)
    if program is None:
        raise ValueError('Multiwfn не найден — укажите его в «Настройках» Азимута '
                         'или установите (brew install multiwfn).')
    results, molecules = [], []
    paths = [Path(p) for p in paths]
    for k, path in enumerate(paths):
        log(f'[{k + 1}/{len(paths)}] {path.name}')
        entry = {'path': str(path), 'molden': None, 'error': '', 'ecp_atoms': [], 'edf': None}
        molecules.append(entry)
        if not path.is_file():
            entry['error'] = 'нет такого файла'
            log('  ✗ ' + entry['error'])
            continue
        text = path.read_text(encoding='utf-8', errors='replace')
        try:
            molden = molden_of(path, orca)
        except ValueError as exc:
            entry['error'] = str(exc)
            log('  ✗ ' + entry['error'])
            results.append(batch_qtaim.Result(base_of(path).name, None, error=str(exc)))
            continue
        entry['molden'] = str(molden)
        entry['ecp_atoms'] = [f'{s}{i}' for i, s in ecp_atoms(molden.read_text(encoding='utf-8', errors='replace'))]
        said = {}
        own = sources(path) if sources is not None else None  # the outputs of Multiwfn made elsewhere (the server)
        measure_k, basins_k = own if own else (measure, basins)

        def topology(program_, wavefunction, cores_, inner, said=said, measure_k=measure_k):
            found = measure_k(program_, wavefunction, cores_, inner)
            said['text'] = found[1]
            return found

        item = SimpleNamespace(name=base_of(path).name, state='done', output=str(path), folder=str(path.parent),
                               charge=charge_of(text))
        found = analyse(program, [item], cores, step, run=topology)
        if entry['ecp_atoms']:
            entry['edf'] = edf_loaded(said.get('text', ''))
            if not entry['edf'] and found and not found[0].error:
                found[0].notes = tuple(found[0].notes) + (
                    'EDF не загружена: остовная плотность атомов с ECP ({}) не учтена.'.format(
                        ', '.join(entry['ecp_atoms'])),)
        if metals and found and not found[0].error:
            _metal_bonds(found[0], program, molden, cores, item.charge, basins_k, entry, log)
        results.extend(found)
        for result in found:
            if result.error:
                entry['error'] = result.error
                line = '✗ ошибка: ' + result.error
            else:
                line = f'✓ точек: {len(result.topology.points) + len(result.topology.nuclei)}'
            if entry['ecp_atoms']:
                line += f'; ECP: {", ".join(entry["ecp_atoms"])}, EDF: {"да" if entry["edf"] else "нет"}'
            log('  ' + line)
    tables = batch_qtaim.tables(results)
    written = {}
    for name, (header, rows) in tables.items():
        path = out / FILES.get(name, f'qtaim_{name}.csv')
        field_tables.write_csv(path, header, rows)
        written[name] = str(path)
    value = {'molecules': molecules, 'files': written,
             'tables': {name: {'header': list(header), 'rows': [list(r) for r in rows]}
                        for name, (header, rows) in tables.items()}}
    (out / RESULT).write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
    log(f'Готово: таблицы в {out}')
    return value


ALL_FAILED, SOME_FAILED = 3, 4  # exit codes of the job: no molecule analysed; some of them not
COLLECTED = 'qtaim_collected_{}.csv'


def collect(folders, out_file=None, table='contacts', metal_only=True):
    """One table of many QTAIM jobs (0.385.0; the owner, 2026-12-17: «Сбор связей металл–донор из многих расчётов в
    один CSV я делал вручную скриптом… „собрать таблицу по списку папок“»). folders — the folders of the tables
    (out_folder of azimuth_qtaim) or folders above them: every RESULT under each is read. table — 'contacts' (with
    metal_only: the bonds of the metals only), 'bonds' or 'summary'. The rows get the folder they came from in the
    first column; a file whose header differs (another version or language) is named in 'skipped', not mixed in.
    Returns {'file', 'rows', 'sources': {folder: rows}, 'missing': [folders without a result], 'skipped'}."""
    from azimuth.i18n import tr
    from modules.spectrum.analysis import contacts
    from modules.spectrum.wavefunction import field_tables

    if table not in FILES:
        raise ValueError(f'table: one of {", ".join(FILES)}')
    folders = [Path(str(f)).expanduser() for f in (folders or [])]
    if not folders:
        raise ValueError('folders: the folders of the tables of QTAIM (or folders above them)')
    metal = {name for kind in contacts.METAL_KINDS for name in (contacts.NAMES[kind], tr(contacts.NAMES[kind]))}
    header, rows, sources, missing, skipped = None, [], {}, [], []
    for folder in folders:
        found = sorted(folder.rglob(RESULT)) if folder.is_dir() else []
        if not found:
            missing.append(str(folder))
            continue
        for path in found:
            try:
                data = json.loads(path.read_text(encoding='utf-8'))['tables'][table]
                head, body = list(data['header']), [list(r) for r in data['rows']]
            except (OSError, ValueError, KeyError, TypeError):
                skipped.append(f'{path}: not a result of QTAIM with the table {table}')
                continue
            if header is None:
                header = head
            elif head != header:
                skipped.append(f'{path}: its columns differ from those of the first table')
                continue
            if table == 'contacts' and metal_only and len(head) > 1:
                body = [r for r in body if len(r) > 1 and r[1] in metal]
            rows += [[str(path.parent)] + r for r in body]
            sources[str(path.parent)] = len(body)
    if header is None:
        raise ValueError('no table of QTAIM in these folders: ' + '; '.join(missing + skipped))
    out = Path(str(out_file)).expanduser() if out_file else folders[0] / COLLECTED.format(table)
    out.parent.mkdir(parents=True, exist_ok=True)
    field_tables.write_csv(out, [tr('Папка')] + header, rows)
    return {'file': str(out), 'table': table, 'rows': len(rows), 'columns': [tr('Папка')] + header, 'sources': sources,
            'missing': missing, 'skipped': skipped}


def outcome(value, log=print):
    """The exit code of a QTAIM job by its molecules (0.380.2: a job whose every molecule failed ended with 0 and was
    «done» with empty tables): 0 — all analysed, SOME_FAILED, ALL_FAILED; the count said in the log."""
    molecules = (value or {}).get('molecules') or []
    failed = [m for m in molecules if m.get('error')]
    if not failed:
        return 0
    log(f'Не получилось: {len(failed)} из {len(molecules)} — ' + '; '.join(
        f'{Path(m["path"]).name}: {str(m["error"]).splitlines()[0]}' for m in failed[:5]))
    return ALL_FAILED if len(failed) == len(molecules) else SOME_FAILED


def _metal_bonds(result, program, molden, cores, charge, basins, entry, log):
    """The AIM charges and DI of a molecule with a metal; its contacts named again with them."""
    from modules.spectrum.analysis import contacts
    from modules.spectrum.readers.orbital_files import read_orbitals

    if not any(s in contacts.METALS for s in result.symbols):
        return
    log('  заряды AIM и индексы делокализации (металл)…')
    try:
        orbital_set = read_orbitals(Path(molden).read_text(encoding='utf-8-sig', errors='replace'))
        charges, di, _li, _text = basins(program, molden, orbital_set.charges, cores, None)
    except (OSError, ValueError, KeyError, IndexError) as exc:
        message = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        entry['aim_error'] = message
        result.notes = tuple(result.notes) + ('заряды AIM и DI не получены: ' + message,)
        log('  ' + result.notes[-1])
        return
    result.aim = {'charges': tuple(charges), 'di': di}
    result.contacts = contacts.classify(orbital_set.molecule, result.topology, charge, result.aim)
    entry['aim_charges'] = [round(float(q), 4) for q in charges]


def _configured():
    """(ORCA, Multiwfn) chosen in the settings of Azimuth, else found as the program finds them."""
    from modules.spectrum.wavefunction import multiwfn

    orca = mw = None
    try:
        from azimuth.settings import open_settings

        store = open_settings()
        orca = store.value('programs/orca', '') or None
        mw = store.value('multiwfn_program', '') or None
    except Exception:  # noqa: BLE001 — no Qt here: search as the program does
        pass
    return orca, multiwfn.find(mw)


def main(argv=None):
    parser = argparse.ArgumentParser(prog='azimuth.headless_qtaim')
    parser.add_argument('--out', required=True)
    parser.add_argument('--cores', type=int, default=7)
    parser.add_argument('--no-metals', action='store_true')
    parser.add_argument('paths', nargs='+')
    args = parser.parse_args(argv)
    orca, program = _configured()

    def say(line):
        print(line, flush=True)

    try:
        value = run(args.paths, args.out, max(1, args.cores), orca, program, log=say, metals=not args.no_metals)
    except ValueError as exc:
        say(f'Ошибка: {exc}')
        return 2
    return outcome(value, say)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.exit(main())
