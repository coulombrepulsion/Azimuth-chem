"""«Инструменты → Наложить белок на вкладку» (0.337.0): the protein of the tab fitted onto that of another tab by
their aligned sequences (protein_align.py); the other one drawn over the model as its Cα trace with the RMSD; the
alignment in a report. Functions of StructureTool (self — the tool: self.w is its port)."""

from azimuth.i18n import tr


def fill_align_tabs(self, menu):
    """The other tabs with a protein; and «Убрать наложенный белок» when one is shown."""
    menu.clear()
    here = self.w.current_document if getattr(self.w, 'documents', None) else -1
    found = 0
    for k, d in enumerate(getattr(self.w, 'documents', [])):
        molecule = d.molecule
        if k == here or molecule is None or not molecule.atoms or not molecule.residues:
            continue
        title = self.w.document_title(k)
        item = menu.addAction(title)
        item.setToolTip(tr('Выровнять последовательности и наложить эту структуру на белок той вкладки по Cα'))
        item.triggered.connect(lambda checked=False, m=molecule, t=title: self.align_protein(m, t))
        found += 1
    if not found:
        menu.addAction(tr('Других вкладок с белком (из PDB) нет')).setEnabled(False)
    if getattr(self.w.viewer, 'protein_ghost', None):
        menu.addSeparator()
        menu.addAction(tr('Убрать наложенный белок')).triggered.connect(self.clear_protein_ghost)
    return found


def clear_ghost(self, checked=False):
    self.w.viewer.protein_ghost = None
    self.w.viewer.update()


def trace(molecule):
    """[[Cα positions of a chain, consecutive residues]] — broken where two Cα are farther than 4.5 Å."""
    from modules.compass.chemistry.protein_align import chains

    out = []
    for residues in chains(molecule).values():
        segment, last = [], None
        for _, _, alpha in residues:
            if alpha is None:
                continue
            point = molecule.atoms[alpha].position
            if last is not None and sum((a - b) ** 2 for a, b in zip(point, last)) > 4.5 ** 2:
                if len(segment) > 1:
                    out.append(segment)
                segment = []
            segment.append(point)
            last = point
        if len(segment) > 1:
            out.append(segment)
    return out


def align_protein(self, reference, title):
    """The structure of the tab moved onto reference (one edit); its Cα trace over the model; the report. -> Match."""
    from modules.compass.chemistry import protein_align as pa

    current = self.w.molecule
    if not current.residues:
        self.w.notify(tr('В этой вкладке не белок из PDB — выравнивать нечего.'), 8000)
        return None
    try:
        match = pa.superpose(reference, current)
    except ValueError as exc:
        self.w.error(exc)
        return None
    name = self.w.document_title(self.w.current_document) if getattr(self.w, 'documents', None) else tr('модель')
    self.w.model_menu_tool.edit_structure(pa.moved(self.w.coordinate_tool.table_molecule(), match), turned=True)
    caption = [tr('Наложено на вкладку «{}»').format(title),
               tr('RMSD Cα {:.2f} Å ({} пар ядра из {}), идентичность {:.0f} %').format(
                   match.rmsd_core, len(match.kept), len(match.pairs), 100 * match.identity)]
    self.w.viewer.protein_ghost = (trace(reference), caption, len(current.atoms))
    self.w.viewer.update()
    self._report(tr('Наложение белков'), pa.report(match, '«' + title + '»', '«' + name + '»'))
    self.w.notify(caption[1], 10000)
    return match
