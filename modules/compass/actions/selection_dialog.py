"""«Правка → Выделение → Выделить по условию…» and «Выделить остатки целиком» (0.328.0): the language of
modules/compass/chemistry/selection.py on the structure of Compass. Functions of StructureTool (self — the tool: self.w
is its port)."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QVBoxLayout

from azimuth.i18n import tr

HISTORY = 'selection_rules'


def select_by_rule(self):
    """The window: the rule, the number of atoms it selects (as it is typed), examples; «Выделить» replaces the
    selection, «Добавить» adds to it. Kept open (not modal): rule after rule on the model. -> the dialog."""
    from modules.compass.chemistry import selection

    if not self.w.molecule.atoms:
        return None
    old = getattr(self, '_rule_box', None)
    if old is not None:
        old.show()
        old.raise_()
        old.activateWindow()
        return old
    box = QDialog(self.w.widget)
    box.setWindowTitle(tr('Выделить по условию'))
    box.setWindowModality(Qt.WindowModality.NonModal)
    lay = QVBoxLayout(box)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(8)
    lay.addWidget(QLabel(tr('Условие: цепь, остатки, атомы, расстояние; «и», «или», «не», скобки. '
                            'Слова PyMOL тоже понимаются.')))
    edit = QLineEdit()
    edit.setPlaceholderText(tr('цепь A и остатки 10–50'))
    lay.addWidget(edit)
    count = QLabel(' ')
    count.setWordWrap(True)
    lay.addWidget(count)
    lay.addWidget(QLabel(tr('Примеры (щелчок — подставить):')))
    examples = QListWidget()
    past = [r for r in str(self.w.preferences.value(HISTORY, '') or '').split('\n') if r.strip()]
    for rule in list(dict.fromkeys(past[:8] + list(selection.EXAMPLES))):
        examples.addItem(rule)
    examples.setMaximumHeight(170)
    lay.addWidget(examples)
    row = QHBoxLayout()
    add = QPushButton(tr('Добавить к выделению'))
    apply = QPushButton(tr('Выделить'))
    apply.setDefault(True)
    close = QPushButton(tr('Закрыть'))
    row.addStretch(1)
    for b in (close, add, apply):
        row.addWidget(b)
    lay.addLayout(row)

    def found():
        molecule = self.w.molecule
        return selection.select(edit.text(), molecule, molecule.residues, self.w.viewer.selected)

    def preview():
        if not edit.text().strip():
            count.setText(' ')
            return
        try:
            atoms = found()
        except ValueError as exc:
            count.setText(tr('Не понятно: {}').format(exc))
            return
        count.setText(tr('Атомов: {}').format(len(atoms)) + _residue_count(self.w.molecule, atoms))

    def chosen(extra):
        try:
            atoms = found()
        except ValueError as exc:
            count.setText(tr('Не понятно: {}').format(exc))
            return None
        if extra:
            atoms = list(dict.fromkeys(list(self.w.viewer.selected) + atoms))
        self.w.viewer.set_selection(atoms)
        rule = edit.text().strip()
        kept = [rule] + [r for r in past if r != rule]
        past[:] = kept[:20]
        self.w.preferences.setValue(HISTORY, '\n'.join(past))
        preview()
        return atoms

    edit.textChanged.connect(preview)
    examples.itemClicked.connect(lambda item: edit.setText(item.text()))
    apply.clicked.connect(lambda: chosen(False))
    add.clicked.connect(lambda: chosen(True))
    edit.returnPressed.connect(lambda: chosen(False))
    close.clicked.connect(box.close)
    box.finished.connect(lambda *_: setattr(self, '_rule_box', None))
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    self._rule_box = box
    box.edit, box.count, box.apply, box.add = edit, count, apply, add  # for the tests
    box.resize(480, box.sizeHint().height())
    box.show()
    return box


def _residue_count(molecule, atoms):
    info = molecule.residues
    if not info or not atoms:
        return ''
    keys = {info[k].key for k in atoms if k < len(info) and info[k] is not None}
    return tr(', остатков: {}').format(len(keys)) if keys else ''


def select_residues(self):
    """The residues of the selected atoms, whole (PyMOL «byres sele»)."""
    from modules.compass.chemistry import selection

    molecule = self.w.molecule
    if not molecule.residues:
        self.w.notify(tr('В структуре нет остатков (она не из PDB).'))
        return []
    atoms = selection.select('byres selected', molecule, molecule.residues, self.w.viewer.selected)
    self.w.viewer.set_selection(atoms)
    return atoms
