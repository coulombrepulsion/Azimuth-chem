"""«Построить → Протоны → Протонировать при pH…» (0.331.0): the ionizable groups of the structure (protonation.py)
at the pH chosen, their protons put on and taken off as one edit, the charge changed with them. A function of
StructureTool (self — the tool: self.w is its port)."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDoubleSpinBox, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout

from azimuth.i18n import tr

PH = 'protonation_ph'


def protonate_at_ph(self):
    """The window: the pH, the groups and what happens to each; «Применить» — one undoable edit. -> the window."""
    from modules.compass.chemistry import protonation

    if not self.w.molecule.atoms:
        return None
    box = QDialog(self.w.widget)
    box.setWindowTitle(tr('Протонирование при pH'))
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    lay = QVBoxLayout(box)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(8)
    row = QHBoxLayout()
    row.addWidget(QLabel('pH'))
    ph = QDoubleSpinBox()
    ph.setRange(0.0, 14.0)
    ph.setDecimals(1)
    ph.setSingleStep(0.1)
    try:
        ph.setValue(float(self.w.preferences.value(PH, 7.4)))
    except (TypeError, ValueError):
        ph.setValue(7.4)
    row.addWidget(ph)
    row.addStretch(1)
    lay.addLayout(row)
    view = QTextBrowser()
    view.setMinimumSize(460, 220)
    lay.addWidget(view, 1)
    from azimuth.ui_windows import help_button

    row = QHBoxLayout()
    row.addWidget(help_button(tr('pKa — типичные значения групп в воде; соседние группы сдвигают их на единицы. Группа с pKa '
                                 'в пределах единицы от pH помечена: для неё посчитайте pKa (Секстант).')))  # «?» (0.365.0)
    row.addStretch(1)
    close = QPushButton(tr('Закрыть'))
    apply = QPushButton(tr('Применить'))
    apply.setDefault(True)
    row.addWidget(close)
    row.addWidget(apply)
    lay.addLayout(row)
    state = {}

    def refresh():
        molecule = self.w.molecule
        try:
            state['plan'] = protonation.plan(molecule, ph.value(), molecule.residues)
        except (ValueError, IndexError) as exc:
            state['plan'] = None
            view.setPlainText(str(exc))
            apply.setEnabled(False)
            return
        view.setPlainText(protonation.text(molecule, state['plan']))
        apply.setEnabled(bool(state['plan'].add or state['plan'].remove))

    def chosen():
        plan = state.get('plan')
        if plan is None or not (plan.add or plan.remove):
            return False
        before = self.w.charge.value()
        if not self._change(lambda m: protonation.apply(m, plan)):
            return False
        self.w.charge.setValue(before + plan.charge)
        self.w.preferences.setValue(PH, ph.value())
        self.w.notify(tr('pH {:.1f}: протонов добавлено {}, снято {}; заряд молекулы {}.').format(
            plan.ph, len(plan.add), len(plan.remove), self.w.charge.value()), 9000)
        refresh()
        return True

    ph.valueChanged.connect(lambda *_: refresh())
    apply.clicked.connect(chosen)
    close.clicked.connect(box.close)
    box.ph, box.view, box.apply_button, box.chosen = ph, view, apply, chosen  # for the tests
    refresh()
    box.show()
    return box


def show_tautomers(self, folder=None):
    """«Построить → Протоны → Таутомеры (RDKit)…» (0.334.0): the tautomers of the structure in 3D (tautomers.py),
    opened as a set of structures — each its own tab of the project, to be computed and compared (Sextant). -> the
    path of the SDF | None."""
    import tempfile
    from pathlib import Path

    from azimuth.tasks import run_waiting
    from modules.compass.chemistry import tautomers

    molecule = self.w.molecule
    if not molecule.atoms:
        return None
    python = self.w.opening_tool.rdkit_python()
    if python is None:
        return None
    document = self.w.document() if self.w.has('document') else None
    formal = getattr(document, 'file_formal', ()) or ()
    formal = formal if len(formal) == len(molecule.atoms) else ()
    name = ''.join(ch if ch.isalnum() or ch in '-_' else '_' for ch in (molecule.title or 'molecule'))[:40]
    target = Path(folder or tempfile.mkdtemp(prefix='azimuth-tautomers-')) / f'{name or "molecule"}-tautomers.sdf'
    try:
        count = run_waiting(self.w.widget, tr('RDKit: таутомеры…'),
                            lambda step: tautomers.run(python, molecule, target, formal))
    except InterruptedError:
        return None
    except ValueError as exc:
        self.w.error(exc)
        return None
    self.w.opening_tool.open_path(str(target))
    self.w.notify(tr('Таутомеров: {} (первый — канонический по правилам RDKit). Энергии MMFF в свойствах — ориентир; '
                     'какой таутомер устойчивее, покажет расчёт с растворителем.').format(count), 12000)
    return target
