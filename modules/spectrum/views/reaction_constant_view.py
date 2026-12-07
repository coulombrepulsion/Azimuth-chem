"""«Проект → Константа равновесия…» (0.350.0): ΔG°, ΔH°, −TΔS° and lg K of the reaction of the project
(modules/spectrum/analysis/reaction_constant.py) — the equation from the roles of its molecules, the results of
their calculations; the temperature, the standard state, quasi-RRHO, the water as the solvent, the measured lg K;
the report, a table along the temperature and a CSV.

§4 SPECIFICATION
    ConstantWindow(parent, equation, species, problems=()): temperature (QDoubleSpinBox), standard (QComboBox
    '1M' | 'gas'), qrrho, water (QCheckBox), measured (QLineEdit), text (QTextBrowser), note; refresh() -> Result |
    None; along() -> [Result] (the table of reaction_constant.TEMPERATURES added to the text); save_csv(path=None).
§7 TESTS tests/projects/test_project_reaction.py::test_the_equilibrium_constant_of_the_project.
"""

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLineEdit,
                               QTextBrowser, QVBoxLayout)

from azimuth.i18n import tr
from azimuth.ui import button, help_button, label
from modules.spectrum.analysis import reaction_constant as rc

HELP = ('Константа равновесия реакции проекта: ΔG° = Σν G°(продукты) − Σν G°(реагенты), lg K = −ΔG°/(RT ln 10). G '
        'каждого вещества — из его расчёта частот (идеальный газ, жёсткий ротатор, гармонический осциллятор; для низких '
        'частот — квази-RRHO Гримме). В растворе константы считают в моль/л: каждое вещество получает поправку '
        'газ 1 атм → 1 М (+1,89 ккал/моль), а вода как растворитель — ещё RT ln 55,34 и в K не входит. Все вещества '
        'должны быть посчитаны одним методом, базисом и моделью растворителя. 1 ккал/моль в ΔG° — это 0,73 единицы '
        'lg K: абсолютная константа надёжна до 1–2 единиц, сравнение похожих реакций точнее. Для иона металла в '
        'воде вместо голого иона берите аквакомплекс и обмен лигандов: M(H2O)n + L ⇌ ML + n H2O. Роли и '
        'коэффициенты задаются правым щелчком по молекуле в списке проекта.')
HELP_REFERENCE = ('Опорная реакция: похожая реакция с известной константой, посчитанная тем же методом (например, '
                  'комплекс того же иона с родственным лигандом). Её ошибка расчёт − опыт вычитается из lg K — '
                  'систематические ошибки метода и модели растворителя во многом сокращаются.')


class ConstantWindow(QDialog):
    def __init__(self, parent, equation, species, problems=()):
        super().__init__(parent)
        self.setWindowTitle(tr('Константа равновесия'))
        self.equation, self.species, self.results, self.result = equation, list(species), [], None
        lay = QVBoxLayout(self)
        head = QHBoxLayout()
        title = label(equation.text, 'subtitle')
        title.setWordWrap(True)
        head.addWidget(title, 1)
        head.addWidget(help_button(tr(HELP)))
        lay.addLayout(head)
        form = QFormLayout()
        self.temperature = QDoubleSpinBox()
        self.temperature.setRange(1.0, 3000.0)
        self.temperature.setDecimals(2)
        self.temperature.setValue(298.15)
        self.temperature.setSuffix(' K')
        form.addRow(tr('Температура:'), self.temperature)
        self.standard = QComboBox()
        self.standard.addItem(tr('раствор: 1 моль/л'), '1M')
        self.standard.addItem(tr('газ: 1 атм'), 'gas')
        form.addRow(tr('Стандартное состояние:'), self.standard)
        self.qrrho = QCheckBox(tr('Квази-RRHO для низких частот (Гримме)'))
        self.qrrho.setChecked(True)
        form.addRow('', self.qrrho)
        self.water = QCheckBox(tr('Вода — растворитель (чистая жидкость, в K не входит)'))
        self.water.setChecked(True)
        form.addRow('', self.water)
        self.measured = QLineEdit()
        self.measured.setPlaceholderText(tr('lg K опыта — для сравнения'))
        form.addRow(tr('Опыт:'), self.measured)
        reference = QHBoxLayout()  # 0.352.0: the error of a similar reaction by the same method taken away
        self.reference_calc, self.reference_exp = QLineEdit(), QLineEdit()
        self.reference_calc.setPlaceholderText(tr('расчёт'))
        self.reference_exp.setPlaceholderText(tr('опыт'))
        for w in (self.reference_calc, self.reference_exp):
            w.editingFinished.connect(self.refresh)
            reference.addWidget(w)
        reference.addWidget(help_button(tr(HELP_REFERENCE)))
        self.reference_calc.setToolTip(tr('lg K похожей реакции, посчитанной тем же методом, и её опытное значение: '
                                          'их разность вычитается из lg K этой реакции'))
        form.addRow(tr('Опорная реакция, lg K:'), reference)
        lay.addLayout(form)
        self.text = QTextBrowser()
        lay.addWidget(self.text, 1)
        self.note = label('', 'subtitle')
        self.note.setWordWrap(True)
        if problems:
            self.note.setText(tr('Не вошло: ') + '; '.join(problems))
        lay.addWidget(self.note)
        row = QHBoxLayout()
        row.addWidget(button(tr('Таблица по температуре'), lambda: self.along()))
        row.addWidget(button(tr('Сохранить CSV…'), lambda: self.save_csv()))
        row.addStretch(1)
        row.addWidget(button(tr('Закрыть'), self.close))
        lay.addLayout(row)
        for w in (self.temperature, ):
            w.valueChanged.connect(lambda *_: self.refresh())
        self.standard.currentIndexChanged.connect(lambda *_: self.refresh())
        for w in (self.qrrho, self.water):
            w.toggled.connect(lambda *_: self.refresh())
        self.measured.editingFinished.connect(self.refresh)
        self.resize(640, 640)
        self.refresh()

    def _options(self):
        return {'standard': self.standard.currentData(), 'qrrho': self.qrrho.isChecked(),
                'liquid': None if self.water.isChecked() else {}}

    @staticmethod
    def _number(field):
        try:
            return float(field.text().replace(',', '.')) if field.text().strip() else None
        except ValueError:
            return None

    def _measured(self):
        return self._number(self.measured)

    def _reference(self):
        pair = self._number(self.reference_calc), self._number(self.reference_exp)
        return pair if None not in pair else None

    def refresh(self):
        try:
            self.result = rc.evaluate(self.equation, self.species, self.temperature.value(), **self._options())
        except ValueError as exc:
            self.result = None
            self.text.setPlainText(str(exc))
            return None
        self.results = [self.result]
        self.text.setPlainText(rc.report(self.result, self.equation, self._measured(), self._reference()))
        return self.result

    def along(self):
        """The constant from 250 to 400 K (reaction_constant.TEMPERATURES) under the report."""
        try:
            rows = rc.table(self.equation, self.species, rc.TEMPERATURES, **self._options())
        except ValueError as exc:
            self.text.setPlainText(str(exc))
            return []
        self.results = rows
        lines = ['', tr('T, K      ΔG°, ккал/моль   lg K')]
        lines += [f'{r.temperature:7.2f}   {r.delta["G"] * rc.KCAL:+12.2f}   {r.lg_k:+8.2f}' for r in rows]
        self.text.append('\n'.join(lines))
        return rows

    def save_csv(self, path=None):
        if not self.results:
            return None
        if path is None:
            from PySide6.QtWidgets import QFileDialog

            path, _ = QFileDialog.getSaveFileName(self, tr('Сохранить таблицу'), 'reaction_K.csv', 'CSV (*.csv)')
        if not path:
            return None
        with open(path, 'w', encoding='utf-8-sig', newline='') as handle:
            handle.write(rc.csv_text(self.results))
        return path
