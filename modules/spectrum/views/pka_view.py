"""«Инструменты → pKa…» of Spectrum: pKa of an acid in water from G of the gas and ΔG of solvation (analysis/pka.py).

§1 PURPOSE
    The roadmap of the owner (2026-12-04, «COSMO-RS и pKa»): the acid HA and its base A⁻, each a result «Оптимизация +
    частоты» (G of the gas at 1 atm) and a ΔG of solvation (a COSMO-RS run of ORCA beside, or typed in); relative to a
    reference acid of a known pKa (its two results the same way) or absolute through the proton.
§4 SPECIFICATION
    PkaDialog(owner, read=None, solvation_of=None): mode (QComboBox 'relative' | 'absolute'), reference (QComboBox of
    pka.REFERENCES), reference_pka (QDoubleSpinBox); for each of ROLES = ('acid', 'base', 'reference_acid',
    'reference_base'): names[role] (QLabel), solvations[role] (QDoubleSpinBox, kcal/mol); set_result(role, path),
    set_solvation(role, path) (a COSMO-RS output or its .json), compute() -> pKa | None, result (QLabel), note (QLabel).
§7 TESTS tests/gui/test_pka_window.py.
"""

from pathlib import Path

from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
                               QVBoxLayout)

from azimuth.i18n import tr
from azimuth.ui import button, help_button, label

ROLES = ('acid', 'base', 'reference_acid', 'reference_base')
TITLES = {'acid': 'Кислота HA', 'base': 'Основание A⁻', 'reference_acid': 'Опорная кислота HB',
          'reference_base': 'Опорное основание B⁻'}


class PkaDialog(QDialog):
    def __init__(self, owner, read=None, solvation_of=None):
        super().__init__(owner)
        self.setWindowTitle(tr('pKa в воде'))
        self.read = read
        self.solvation_of = solvation_of
        self.species = dict.fromkeys(ROLES)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.mode = QComboBox()
        self.mode.addItem(tr('Относительно опорной кислоты'), 'relative')
        self.mode.addItem(tr('Абсолютный (через ΔG протона)'), 'absolute')
        self.mode.currentIndexChanged.connect(lambda *_: self.mode_changed())
        top.addWidget(self.mode)
        self.reference = QComboBox()
        from modules.spectrum.analysis import pka

        for name, (value, acid, base) in pka.REFERENCES.items():
            self.reference.addItem(f'{tr(name)} ({acid} / {base}), pKa {value:g}'.replace('.', ','), name)
        self.reference.currentIndexChanged.connect(lambda *_: self.reference_chosen())
        top.addWidget(self.reference, 1)
        self.reference_pka = QDoubleSpinBox()
        self.reference_pka.setRange(-20, 60)
        self.reference_pka.setDecimals(2)
        self.reference_pka.setPrefix('pKa ')
        self.reference_pka.valueChanged.connect(lambda *_: self.compute())
        top.addWidget(self.reference_pka)
        top.addWidget(help_button(tr('pKa по термодинамическому циклу: G газа — результат «Оптимизация + частоты» (одним '
                                     'методом для всех веществ), ΔG сольватации — расчёт COSMO-RS ORCA на той же '
                                     'геометрии (или введите число). Относительно опорной кислоты точнее: ошибки '
                                     'сольватации двух анионов во многом сокращаются.')))
        lay.addLayout(top)
        grid = QGridLayout()
        self.names, self.solvations, self.rows = {}, {}, {}
        for k, role in enumerate(ROLES):
            title = QLabel(tr(TITLES[role]))
            name = QLabel('—')
            name.setWordWrap(True)
            self.names[role] = name
            pick = button(tr('Результат с частотами…'), lambda *_, r=role: self.choose_result(r))
            solvation = QDoubleSpinBox()
            solvation.setRange(-500, 100)
            solvation.setDecimals(2)
            solvation.setSuffix(tr(' ккал/моль'))
            solvation.setToolTip(tr('ΔG сольватации, 1 моль/л → 1 моль/л'))
            solvation.valueChanged.connect(lambda *_: self.compute())
            self.solvations[role] = solvation
            cosmo = button(tr('Из COSMO-RS…'), lambda *_, r=role: self.choose_solvation(r))
            widgets = (title, pick, name, QLabel(tr('ΔG сольв.')), solvation, cosmo)
            for c, widget in enumerate(widgets):
                grid.addWidget(widget, k, c)
            self.rows[role] = widgets
        grid.setColumnStretch(2, 1)
        lay.addLayout(grid)
        self.result = label('', 'title')
        lay.addWidget(self.result)
        self.note = label('', 'subtitle')
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(button(tr('Закрыть'), self.accept))
        lay.addLayout(bottom)
        self.reference_chosen()
        self.mode_changed()
        self.resize(860, 420)

    def relative(self):
        return self.mode.currentData() == 'relative'

    def mode_changed(self):
        for role in ('reference_acid', 'reference_base'):
            for widget in self.rows[role]:
                widget.setVisible(self.relative())
        self.reference.setVisible(self.relative())
        self.reference_pka.setVisible(self.relative())
        return self.compute()

    def reference_chosen(self):
        from modules.spectrum.analysis import pka

        self.reference_pka.setValue(pka.REFERENCES[self.reference.currentData()][0])
        return self.compute()

    def choose_result(self, role):
        from modules.spectrum.views.reaction_view import RESULT_FILTER

        path, _ = QFileDialog.getOpenFileName(self, tr('Результат «Оптимизация + частоты»'), '', tr(RESULT_FILTER))
        return self.set_result(role, path) if path else None

    def choose_solvation(self, role):
        path, _ = QFileDialog.getOpenFileName(self, tr('Расчёт COSMO-RS ORCA'), '',
                                              tr('ORCA (*.out *.json);;Все файлы (*)'))
        return self.set_solvation(role, path) if path else None

    def set_result(self, role, path):
        from modules.spectrum.analysis import reaction

        read = self.read or reaction.read_species
        try:
            species = read(str(path), Path(path).stem)
        except (ValueError, OSError) as exc:
            self.note.setText(str(exc))
            return None
        self.species[role] = species
        self.names[role].setText(species.label + (f' ({species.formula})' if species.formula else '')
                                 + (f', {tr("заряд")} {species.charge:+d}' if species.charge else ''))
        self.compute()
        return species

    def set_solvation(self, role, path):
        """ΔG of solvation from a COSMO-RS run of ORCA: its own number if it printed one, else computed here."""
        try:
            value = (self.solvation_of or solvation_of_run)(Path(path))
        except (ValueError, OSError, KeyError) as exc:
            self.note.setText(tr('COSMO-RS: ') + str(exc))
            return None
        self.solvations[role].setValue(value)
        return value

    def compute(self):
        from modules.spectrum.analysis import pka, reaction

        if not hasattr(self, 'result'):
            return None
        roles = ROLES if self.relative() else ROLES[:2]
        missing = [tr(TITLES[r]) for r in roles if self.species[r] is None]
        if missing:
            self.result.setText('pKa = —')
            self.note.setText(tr('Нужны результаты с частотами: ') + ', '.join(missing))
            return None
        states = {}
        for role in roles:
            s = self.species[role]
            g = reaction.value(s, 'G')
            if g is None:
                self.result.setText('pKa = —')
                self.note.setText(tr('В результате {} нет частот — G газа не посчитать.').format(s.label))
                return None
            states[role] = pka.State(g, self.solvations[role].value(), s.charge, s.counts)
        warnings = pka.check(states['acid'], states['base'])
        if self.relative():
            warnings += pka.check(states['reference_acid'], states['reference_base'])
            value = pka.relative(states['acid'], states['base'], states['reference_acid'], states['reference_base'],
                                 self.reference_pka.value())
            how = tr('относительно опорной кислоты (pKa {})').format(f'{self.reference_pka.value():g}')
        else:
            value = pka.absolute(states['acid'], states['base'])
            how = tr('абсолютный: G(H⁺, газ) = {} ккал/моль, ΔG сольватации H⁺ = {} ккал/моль').format(
                f'{pka.proton():.2f}', f'{pka.PROTON_SOLVATION:g}')
        levels = {self.species[r].level for r in roles if self.species[r].level}
        if len(levels) > 1:
            warnings.append(tr('результаты посчитаны разными методами: ') + ', '.join(sorted(levels)))
        self.result.setText(f'pKa = {value:.2f}'.replace('.', ',').replace('-', '−'))
        self.note.setText(how + '. ' + tr('Ошибка в 1,36 ккал/моль — единица pKa.')
                          + ''.join(' ⚠ ' + w for w in warnings))
        return value


def solvation_of_run(path):
    """ΔG of solvation (kcal/mol) of a COSMO-RS run of ORCA given by its output or its job .json."""
    from modules.spectrum.analysis import cosmors

    path = Path(path)
    if path.suffix == '.out':
        from modules.spectrum.readers.orca import read_cosmors

        found = read_cosmors(path.read_text(encoding='utf-8', errors='replace'))
        if found is None:
            raise ValueError('это не расчёт «! COSMORS» ORCA')
        if found.get('orca') is not None:
            return found['orca']
        job = cosmors.find_job(path.parent, path.stem)
        if job is None:
            raise ValueError('рядом нет задания ORCA (.json) и поверхностей .orcacosmo')
        path = job
    return cosmors.solvation_of_job(cosmors.job(path))
