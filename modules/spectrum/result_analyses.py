"""The analyses of a result in Spectrum that live on its tabs: the topology of the density, the maps and profiles,
the delocalization, the excitations and their NTO, the density of states. Methods of SpectrumWorkspace (self is the
window), kept here to make workspace.py shorter.

Split off modules/spectrum/workspace.py (0.222.29).
"""

from pathlib import Path
from PySide6.QtCore import Qt
from azimuth.i18n import tr


# -- the detailed table of the critical points of the result -------------------------------------------------
def xtb_wavefunction(self):
    """The result shown is of xtb (GFN): its orbitals are of a minimal basis without the core electrons."""
    output = getattr(self, 'output', None)
    return str(getattr(output, 'program', '') or '').lower() == 'xtb'


XTB_NOTE = ('Волновая функция xtb (GFN) приближённая: минимальный базис, без остовных электронов. Критические точки '
            'по ней ищутся, но часть ядер и связей может не найтись — для QTAIM нужен расчёт HF или DFT (например, '
            'B3LYP/def2-SVP в ORCA).')


def find_result_topology(self):
    """«Найти критические точки» of the tab «Топология ЭП»: the search of the panel of Compass for the orbitals of
    the result (so that the list there and the table here show the same points). Every end is said on this tab
    (0.249.33; the owner: a press on the button after a GFN calculation seemed to do nothing): why nothing was
    searched, how many points, the notes of the search; for xtb — that its wavefunction is approximate."""
    status = self.topology_panel.status
    drawer = self.density_tool.ensure_density_content() if hasattr(self, 'density_tool') else None
    if drawer is None or drawer.panel is None:
        status.setText(tr('Критические точки не искались: орбитали результата не прочитаны (нужен файл Molden, fchk '
                          'или .gbw рядом с выводом).'))
        return None
    panel = drawer.panel
    if getattr(panel, 'multiwfn', None) is None or panel.multiwfn() is None:
        status.setText(tr('Критические точки не искались: не найден Multiwfn или файл орбиталей для него. Укажите '
                          'Multiwfn в «Настройках» или установите его («Установить программы для расчёта…»).'))
        return None
    try:
        found = panel.find_points()
    except Exception as exc:  # noqa: BLE001 — said on the tab, not lost
        status.setText(tr('Поиск критических точек не удался: ') + f'{type(exc).__name__}: {exc}')
        return None
    if found is None:
        status.setText(tr('Критические точки не найдены.') + (' ' + tr(XTB_NOTE) if xtb_wavefunction(self) else ''))
        return None
    count = len(found.points) + len(getattr(found, 'nuclei', ()))
    notes = ' '.join(getattr(found, 'notes', ()) or ())
    status.setText(' '.join(part for part in (tr(f'Найдено критических точек: {count}.'), notes,
                                              tr(XTB_NOTE) if xtb_wavefunction(self) and not notes else '') if part))
    return found


def topology_found(self, orbital_set, source, topology):
    """The points found in the panel of Compass (or handed to it): the table of Spectrum shows them too."""
    self.topology_panel.show_for(orbital_set, source, topology)
    self.topology_panel.sync_model_button(getattr(self.viewer, 'aim', None) is not None)
    self.result_tabs.setTabVisible(self.topology_tab, True)


def field_shown(self, index):
    """The tab «Карты и профили» opened — the last map and profile built for these orbitals."""
    if index == getattr(self, 'field_tab', -1) and self.result_tabs.isTabVisible(index):
        return self.field_panel.load_saved()
    return False


def deloc_shown(self, index):
    """The tab «Делокализация» opened — what Multiwfn computed for these orbitals before."""
    if index == getattr(self, 'deloc_tab', -1) and self.result_tabs.isTabVisible(index):
        return self.deloc_panel.load_saved()
    return False


def topology_shown(self, index):
    """The tab «Топология ЭП»
    opened — the points kept for the orbitals of the result are shown then (their orbitals read once, as the tab
    «Плотность состояний» does), not when the result is opened."""
    if index != getattr(self, 'topology_tab', -1) or not self.result_tabs.isTabVisible(index):
        return False
    drawer = getattr(self, 'density_drawer', None)
    panel = drawer.panel if drawer is not None else None
    if (panel is not None and panel.topology is not None) or not hasattr(self, 'density_tool'):
        return False
    if not self.saved_topology_here():
        return False
    self.density_tool.ensure_density_content()
    self.refresh_topology_tab()
    return True


def saved_topology_here(self):
    """Are points kept (field_tables.save_topology) for the file of orbitals of the result shown?"""
    from modules.spectrum.wavefunction import field_tables

    path = self.result_orbitals() if hasattr(self, 'result_orbitals') else None
    if path is None:
        return False
    stem = Path(path).name.split('.')[0]
    return (Path(path).parent / field_tables.ANALYSIS / f'{stem}_{field_tables.SAVED_TOPOLOGY}.json').is_file()


def refresh_topology_tab(self):
    """After a result is shown: the table keeps the points of these orbitals only."""
    drawer = getattr(self, 'density_drawer', None)
    panel = drawer.panel if drawer is not None else None
    if panel is not None and panel.topology is not None:
        self.topology_panel.show_for(panel.orbital_set, panel.source, panel.topology)
    else:
        self.topology_panel.clear()


def excitation_source(self):
    """(Multiwfn, the wavefunction of the result, its TD-DFT output, cores) or None."""
    path = getattr(self, 'output_path', None)
    if path is None or not hasattr(self, 'property_tool'):
        return None
    source = self.property_tool.multiwfn_source()
    if source is None:
        return None
    program, wavefunction, cores = source
    return program, wavefunction, Path(path), cores


def transfer_context(self):
    """(the symbols of the atoms of the model, the atoms selected on it) for «Перенос заряда»."""
    molecule = getattr(self, 'molecule', None)
    if molecule is None or not molecule.atoms:
        return None
    viewer = getattr(self, 'viewer', None)
    return [a.symbol for a in molecule.atoms], lambda: sorted(getattr(viewer, 'selected', None) or ())


def show_nto(self, entry, which='hole'):
    """The hole (which='hole') or particle NTO of the heaviest pair of a state on the model: the orbitals of
    its .nto file (orca_2mkl) in the drawer of Compass, the row of that NTO chosen and shown; ValueError said."""
    from modules.spectrum.analysis import nto

    path = getattr(self, 'output_path', None)
    if path is None:
        raise ValueError(tr('Нет файла вывода этого результата.'))
    configured = self.run_tool.configured_program('orca') if hasattr(self, 'run_tool') else None
    orbitals = nto.nto_orbitals(path, entry, configured)
    pair = entry.pairs[0]
    number = pair.hole if which == 'hole' else pair.particle
    index = nto.orbital_index(orbitals, pair.spin, number)
    title = tr(f'NTO состояния {entry.state}: ') + (tr('откуда') if which == 'hole' else tr('куда')) + f' {number}{pair.spin}'  # noqa: E501
    drawer = self.density_tool.open_density_drawer(orbitals, title, tab=0)
    if drawer is None or drawer.orbitals_table is None:
        return False
    drawer.orbitals_table.selectRow(index)
    return drawer.show_orbital()


def dos_orbitals(self):
    """(OrbitalSet, name) of the result for «Плотность состояний» — those of the panel of Compass when it
    has them (read once), else read now under a wait cursor."""
    drawer = getattr(self, 'density_drawer', None)
    if drawer is not None and drawer.panel is not None and getattr(self, 'density_key', None) \
            and self.density_key[0] == 'path' and self.density_key[1] == str(self.result_orbitals()):
        return drawer.orbital_set, drawer.panel.source
    from PySide6.QtWidgets import QApplication

    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        return self.load_result_orbitals() if hasattr(self, 'load_result_orbitals') else None
    finally:
        QApplication.restoreOverrideCursor()


def dos_shown(self, index):
    """The tab «Плотность состояний» opened — its orbitals read (once per result)."""
    if index == getattr(self, 'dos_tab', -1) and self.result_tabs.isTabVisible(index):
        return self.dos_panel.load()
    return False


def nbo_select(self, atoms):
    """A row of the tab «NBO» chosen: its atoms (from 0) marked on the model of Compass — only when the model is the
    structure of the result (result_overlay.match), never on the atoms of another structure."""
    from modules.compass.view.result_overlay import match

    viewer = getattr(self, 'viewer', None)
    props = getattr(getattr(self, 'output', None), 'properties', None)
    if viewer is None or props is None or match(props, getattr(self, 'molecule', None)) is None:
        return False
    viewer.set_selection(list(atoms))
    return True


def nbo_computed(self, analysis):
    """NBO computed here (tab «NBO»): its natural charges (and spin densities) go to the properties of the result —
    on the model of Compass as «Заряды NBO (натуральные)», as when they are read from the output of NBO."""
    output = getattr(self, 'output', None)
    props = getattr(output, 'properties', None)
    if props is None or analysis.charges is None or len(analysis.charges) != len(props.geometry.atoms):
        return False
    props.charges['npa'] = tuple(analysis.charges)
    if analysis.spins is not None:
        props.spins['npa'] = tuple(analysis.spins)
    nbo_offer(self)  # the NBOs of each spin in the list «Орбитали» of Compass
    return True


def nbo_spins(self):
    """The spins whose NBOs the list «Орбитали» of Compass offers (0.309.1): those of the analysis with coefficients
    ('alpha', 'beta' or the one part of a closed shell), [None] while the analysis can still be computed from the
    orbitals of the result, [] — no NBO (a result without orbitals, or the NBOs of the output of the program NBO)."""
    panel = getattr(self, 'nbo_panel', None)
    if panel is None:
        return []
    analysis = panel.analysis
    if analysis is not None:
        return [p.spin for p in analysis.parts if p.vectors is not None]
    return [None] if panel.compute_button.isVisibleTo(panel) else []


def nbo_orbitals(self, spin=None, kind='nbo'):
    """The NBOs of a spin of the result as orbitals of the table of Compass (natural_bonds.orbital_set, made once per
    analysis) — the analysis computed first when there is none yet (as «Посчитать NBO по орбиталям» of Spectrum);
    spin None — the first part. None when there are none. kind 'nlmo' (0.323.0): the NLMOs of that part
    (natural_nlmo.py, computed once by the tab «NBO»)."""
    from modules.spectrum.analysis import natural_bonds

    panel = getattr(self, 'nbo_panel', None)
    if panel is None:
        return None
    analysis = panel.analysis
    if analysis is None:
        if not panel.compute_button.isVisibleTo(panel):
            return None
        analysis = panel.compute()  # the tables of Spectrum and the natural charges too
        if analysis is None:
            return None
    part = next((p for p in analysis.parts if p.vectors is not None and (spin is None or p.spin == spin)), None)
    if part is None:
        return None
    kept = getattr(self, '_nbo_sets', {})
    found = kept.get((id(part), kind))
    if found is None:
        source = self.dos_orbitals()
        if not source:
            return None
        if kind == 'nlmo':
            from modules.spectrum.analysis import natural_nlmo

            nlmos = panel.nlmos(part)
            if nlmos is None:
                return None
            found = natural_nlmo.orbital_set(source[0], nlmos, analysis.symbols, tr('NLMO (посчитано Азимутом)'))
        else:
            found = natural_bonds.orbital_set(source[0], part, analysis.symbols, tr('NBO (посчитано Азимутом)'))
        kept = {k: v for k, v in kept.items() if any(id(p) == k[0] for p in analysis.parts)}
        kept[(id(part), kind)] = found
        self._nbo_sets = kept
    return found


def nbo_offer(self):
    """The NBOs in the list of the kinds of orbitals of the drawer of Compass, when it shows this result."""
    drawer = getattr(self, 'density_drawer', None)
    if drawer is not None and drawer.panel is not None and getattr(drawer, 'orbital_kind', None) is not None:
        drawer.offer_nbo()


def nbo_on_model(self, part, number, symbols, kind='nbo'):
    """An NBO computed here (tab «NBO» of Spectrum, «На модели» / «Акцептор на модели») on the model: «Орбитали» of
    Compass with «NBO» of its spin chosen in the list of the kinds (0.309.1; it was a set of its own put in place of the
    orbitals of the result), the row of that NBO chosen and shown."""
    drawer = self.density_tool.open_density_drawer(tab=0)
    if drawer is None or drawer.orbitals_table is None:
        return False
    if not drawer.choose_nbo(part.spin, kind):
        return False
    index = next((k for k, o in enumerate(drawer.table_set.orbitals) if o.number == number), None)
    if index is None:
        return False
    drawer.orbitals_table.selectRow(index)
    return drawer.show_orbital()


def nbo_shown(self, index):
    """The tab «NBO» opened for a result of «NBO (Азимут)» of Sextant (azimuth.core.NBO_HERE_MARK in its output): the
    NBO computed from its orbitals at once, without «Посчитать NBO по орбиталям» (once per result)."""
    if index != getattr(self, 'nbo_tab', -1) or not getattr(self, 'nbo_auto', False):
        return None
    if not self.result_tabs.isTabVisible(index):
        return None
    self.nbo_auto = False
    return self.nbo_panel.compute()
