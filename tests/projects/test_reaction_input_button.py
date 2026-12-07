"""«Реакция из уравнения…»: the button «Разобрать» analyses the equation typed (0.365.0).

Oracle: the report of the owner, 2026-12-07 — «QLineEdit.setText(bool)» at a click: «clicked» passed its «checked».
"""

from PySide6.QtWidgets import QApplication, QPushButton

from azimuth.reaction_input_view import EquationWindow
from tests.projects.test_projects import app  # noqa: F401 — the shared isolated Qt fixture


def test_the_button_analyses_the_text_typed(tmp_path, app):  # noqa: F811
    window = EquationWindow(None, tmp_path / 'none', lambda rows, built: None)
    try:
        window.equation.setText('2 NO2 = N2O4')
        parse = next(b for b in window.findChildren(QPushButton) if b.text() == 'Разобрать')
        parse.click()
        QApplication.processEvents()
        assert window.equation.text() == '2 NO2 = N2O4'  # not replaced by «False»
    finally:
        window.deleteLater()
