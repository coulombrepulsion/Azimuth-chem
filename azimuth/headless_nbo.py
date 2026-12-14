"""NBO without the window: the natural charges, the natural bond orbitals and their interactions as data.

analyse(path, source='auto', threshold=0.5, top=40, resonance=False, out=None, configured=None) — the tool azimuth_nbo
of the MCP server (tools/azimuth_mcp.py; the owner, 2026-12-14: «можно сделать, что выполнялся на MCP-сервере»).

Rules:
1. Where the analysis comes from. source 'output' — the analysis the NBO program printed into an output (.out, .log;
   modules/spectrum/analysis/nbo.read); 'own' — computed here from the wavefunction (a Molden file, .fchk, .gbw, an
   ORCA output with the orbitals: headless_wavefunction.load, then natural_bonds.analyse); 'auto' — the printed one
   when the file has it, else our own. The answer names which it was («source», «version»).
2. What is answered: the atoms (natural charge, natural spin density of an open shell, natural configuration), for
   each spin the orbitals (label as the NBO program writes it, occupancy, energy, the share and the hybrid of each
   centre), the Lewis and non-Lewis occupancies, the interactions E(2) ≥ threshold (kcal/mol), the strongest `top`
   first; the Wiberg indices ≥ 0.05 with the valencies (our own analysis only); with resonance=True the resonance
   structures with their weights and the natural bond orders (our own analysis only: they need its density).
3. The whole analysis (every orbital and every interaction above the threshold) is written as JSON into `out`
   (default «Анализ» beside the file), never over a file; the answer carries its path and only the strongest `top`
   interactions, so that a large molecule does not flood the answer.
"""

import json
from pathlib import Path

WIBERG_SHOWN = 0.05
PI_S = 3.0  # % of s on every hybrid below which a bond orbital is π


def _from_output(path):
    from azimuth import headless_wavefunction as hw
    from modules.spectrum.analysis import nbo

    path = Path(str(path)).expanduser()
    if not path.is_file() or path.suffix not in ('.out', '.log', '.gz'):
        return None
    return nbo.read(hw._text(path))


def _own(path, configured):
    from azimuth import headless_wavefunction as hw
    from modules.spectrum.analysis import natural_bonds

    found = hw.load(path, configured)
    positions = [tuple(a.position) for a in found.molecule.atoms]
    return natural_bonds.analyse(found), positions


def _orbital(item, symbols):
    from modules.spectrum.analysis import nbo

    row = {'number': item.number, 'label': nbo.label(item, symbols), 'kind': item.kind,
           'occupancy': round(item.occupancy, 5), 'lewis': nbo.lewis(item.kind)}
    if item.energy is not None:
        row['energy_hartree'] = round(item.energy, 5)
    if item.kind in ('BD', 'BD*') and item.centers:
        # σ or π by the hybrids: the number alone does not say it — BD(1) of C=O of formamide is the π bond, as in NBO 7
        row['bond'] = 'π' if all(c.s < PI_S for c in item.centers) else 'σ'
    if item.centers:
        row['centers'] = [{'atom': c.atom + 1, 'symbol': c.symbol, 'share_percent': None if c.share is None else round(c.share, 2),
                           'hybrid': c.hybrid, 's_percent': round(c.s, 2), 'p_percent': round(c.p, 2),
                           'd_percent': round(c.d, 2)} for c in item.centers]
    return row


def _part(part, symbols, threshold):
    from modules.spectrum.analysis import nbo

    orbitals = [_orbital(part.orbitals[n], symbols) for n in sorted(part.orbitals)]
    name = lambda n: nbo.label(part.orbitals[n], symbols) if n in part.orbitals else str(n)  # noqa: E731
    interactions = [{'donor': name(i.donor), 'acceptor': name(i.acceptor), 'e2_kcal_mol': round(i.e2, 2),
                     'gap_hartree': round(i.gap, 3), 'fock_hartree': round(i.fock, 3), 'units': i.units}
                    for i in sorted(part.interactions, key=lambda i: -i.e2) if i.e2 >= threshold]
    lewis = sum(o['occupancy'] for o in orbitals if o['lewis'])
    total = sum(o['occupancy'] for o in orbitals)
    return {'spin': part.spin or 'all', 'lewis_occupancy': round(lewis, 4), 'non_lewis_occupancy': round(total - lewis, 4),
            'lewis_percent': round(100 * lewis / total, 3) if total else None, 'orbitals': orbitals,
            'interactions': interactions}


def _wiberg(matrix, symbols):
    pairs = []
    count = len(symbols)
    for a in range(count):
        for b in range(a + 1, count):
            value = float(matrix[a][b])
            if value >= WIBERG_SHOWN:
                pairs.append({'atoms': [a + 1, b + 1], 'pair': f'{symbols[a]}{a + 1}–{symbols[b]}{b + 1}',
                              'index': round(value, 4)})
    pairs.sort(key=lambda p: -p['index'])
    valencies = [round(float(sum(matrix[a][b] for b in range(count) if b != a)), 4) for a in range(count)]
    return {'pairs': pairs, 'valencies': valencies}


def _resonance(part, symbols, positions):
    from modules.spectrum.analysis import natural_resonance

    found = natural_resonance.analyse(part, symbols, positions)
    return {'spin': part.spin or 'all', 'fit': round(float(found.fit), 4),
            'structures': [{'weight_percent': round(100 * s.weight, 2), 'structure': natural_resonance.label_of(s, symbols),
                            'changes': s.changes} for s in found.structures],
            'bond_orders': [{'pair': f'{symbols[a]}{a + 1}–{symbols[b]}{b + 1}', 'order': round(float(n), 3)}
                            for (a, b), n in sorted(found.bond_orders.items())],
            'valencies': {f'{symbols[a]}{a + 1}': round(float(v), 3) for a, v in sorted(found.valencies.items())}}


def analyse(path, source='auto', threshold=0.5, top=40, resonance=False, out=None, configured=None):
    from azimuth import headless_wavefunction as hw

    if source not in ('auto', 'own', 'output'):
        raise ValueError("source: 'auto', 'own' or 'output'")
    analysis, positions, origin = None, None, 'output'
    if source in ('auto', 'output'):
        analysis = _from_output(path)
        if analysis is None and source == 'output':
            raise ValueError(f'no NBO analysis printed in {path} (ORCA «! NBO», Gaussian «Pop=NBO»)')
    if analysis is None:
        analysis, positions = _own(path, configured)
        origin = 'own'
    symbols = list(analysis.symbols)
    atoms = []
    for k, symbol in enumerate(symbols):
        row = {'atom': k + 1, 'symbol': symbol}
        if analysis.charges is not None and k < len(analysis.charges):
            row['natural_charge'] = round(float(analysis.charges[k]), 5)
        if analysis.spins is not None and k < len(analysis.spins):
            row['natural_spin'] = round(float(analysis.spins[k]), 5)
        if k < len(analysis.configurations):
            row['configuration'] = analysis.configurations[k]
        atoms.append(row)
    whole = {'path': str(path), 'source': origin, 'version': analysis.version, 'threshold_kcal_mol': threshold,
             'atoms': atoms, 'parts': [_part(p, symbols, threshold) for p in analysis.parts]}
    if analysis.wiberg is not None:
        whole['wiberg'] = _wiberg(analysis.wiberg, symbols)
    if resonance:
        if origin != 'own':
            whole['resonance'] = {'note': "resonance structures need our own analysis: source='own' with a wavefunction"}
        else:
            try:
                whole['resonance'] = [_resonance(p, symbols, positions) for p in analysis.parts]
            except Exception as error:  # noqa: BLE001 — the rest of the analysis is answered all the same
                whole['resonance'] = {'note': f'{type(error).__name__}: {error}'}
    place = Path(str(path)).expanduser()
    # a folder of a calculation: «Анализ» inside it, not beside it
    folder = hw._folder(place / 'x' if place.is_dir() else place, out)
    file = hw._file(folder, hw._stem(path), 'nbo', '.json')
    file.write_text(json.dumps(whole, ensure_ascii=False, indent=1), encoding='utf-8')
    answer = dict(whole, file=str(file))
    answer['parts'] = []
    for part in whole['parts']:
        short = dict(part)
        short['interactions_total'] = len(part['interactions'])
        short['interactions'] = part['interactions'][:max(0, int(top))]
        # the orbitals of the answer: the Lewis ones and those in the interactions shown; all of them are in the file
        named = {i['donor'] for i in short['interactions']} | {i['acceptor'] for i in short['interactions']}
        short['orbitals_total'] = len(part['orbitals'])
        short['orbitals'] = [o for o in part['orbitals'] if o['lewis'] or o['label'] in named]
        answer['parts'].append(short)
    return answer
