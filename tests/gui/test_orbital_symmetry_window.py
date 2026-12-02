"""The symmetry of the orbitals in the orbital window (modules/spectrum/views/orbitals_view.py): the labels in the
table and above the levels, the point group and «Таблица характеров…» — the handbook on that group."""

from pathlib import Path

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def test_the_labels_and_the_table_of_the_group(app):
    from azimuth.handbook_window import HandbookDialog
    from modules.spectrum.readers.orbital_files import read_orca
    from modules.spectrum.views.orbitals_view import OrbitalsDialog

    data = Path(__file__).resolve().parents[1] / 'data' / 'orca_usesym' / 'H2O_HF_def2-SVP.out'
    dialog = OrbitalsDialog(read_orca(data.read_text()), 'H2O_HF_def2-SVP.out', lambda *a: None)
    assert [dialog.table.item(r, 2).text() for r in range(5)] == ['1a₁', '2a₁', '1b₂', '3a₁', '1b₁']
    assert dialog.group_label.text() == 'Симметрия орбиталей — в точечной группе C2v.'
    assert not dialog.characters_button.isHidden()
    dialog.levels.resize(220, 400)
    assert not dialog.levels.grab().isNull()  # the levels with their labels are drawn
    handbook = dialog.show_characters()
    assert isinstance(handbook, HandbookDialog) and handbook.group.currentText() == 'C2v'
    assert handbook.tabs.tabText(handbook.tabs.currentIndex()) == 'Таблицы характеров'
    handbook.close()
    dialog.close()


def test_the_labels_of_azimuth_for_a_gaussian_file(app):
    # a Gaussian fchk has no labels: the window labels the orbitals from the geometry and says so
    from modules.spectrum.readers.orbital_files import read_orbitals
    from modules.spectrum.views.orbitals_view import OrbitalsDialog

    data = Path(__file__).resolve().parents[1] / 'data' / 'orbitals' / 'water_mp2_g16.fchk'
    dialog = OrbitalsDialog(read_orbitals(data.read_text()), 'water_mp2_g16.fchk', lambda *a: None)
    assert [dialog.table.item(r, 2).text() for r in range(5)] == ['1a₁', '2a₁', '1b₂', '3a₁', '1b₁']
    assert 'определена Азимутом' in dialog.group_label.text() and 'C2v' in dialog.group_label.text()
    dialog.close()


def test_the_checkbox_of_sextant(window, app):
    # «Симметрия молекулы — UseSym (ORCA)» in «Дополнительные настройки…»: the keyword in the input, for ORCA only
    try:
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.use_symmetry.setChecked(True)
        window.input_tool.refresh_input()
        assert window.calculation().use_symmetry and window.use_symmetry.isEnabled()
        keywords = next(line for line in window.preview.toPlainText().splitlines() if line.startswith('!'))
        assert keywords.endswith(' UseSym')
    finally:
        window.use_symmetry.setChecked(False)
        window.program.setCurrentIndex(0)
        window.dirty = False


def test_the_approximate_labels(app):
    # a geometry 0.06 Å off C3v: the exact labels leave the orbitals out, the checkbox gives those «≈» of C3v
    from modules.spectrum.readers.orbital_files import read_orca
    from modules.spectrum.views.orbitals_view import OrbitalsDialog

    data = Path(__file__).resolve().parents[1] / 'data'

    def _read(folder, name):
        return read_orca((data / folder / f'{name}_HF_def2-SVP.out').read_text())

    dialog = OrbitalsDialog(_read('orbital_symmetry_approximate', 'NH3_distorted'), 'NH3', lambda *a: None)
    assert dialog.approximate_box is not None and not dialog.approximate_box.isChecked()
    assert 'C3v' in dialog.approximate_box.text() and '0.06' in dialog.approximate_box.text()
    assert dialog.table.item(0, 2).text() == ''
    dialog.approximate_box.setChecked(True)
    assert [dialog.table.item(r, 2).text() for r in range(5)] == ['≈1a₁', '≈2a₁', '≈1e', '≈1e', '≈3a₁']
    assert 'приближённо' in dialog.group_label.text()
    dialog.approximate_box.setChecked(False)
    assert dialog.table.item(0, 2).text() == ''
    dialog.close()
    exact = OrbitalsDialog(_read('orbital_symmetry', 'NH3'), 'NH3', lambda *a: None)
    assert exact.approximate_box is None  # nothing to offer
    exact.close()


def test_the_table_of_a_group_outside_the_first_eighteen(app):
    # Ih of B₁₂H₁₂²⁻: the handbook has its table now — the button shows it
    from modules.spectrum.readers.orbital_files import read_orca
    from modules.spectrum.views.orbitals_view import OrbitalsDialog

    data = Path(__file__).resolve().parents[1] / 'data' / 'orbital_symmetry_groups' / 'B12H12_Ih_HF_def2-SVP.out'
    dialog = OrbitalsDialog(read_orca(data.read_text()), 'B12H12', lambda *a: None)
    assert 'Ih' in dialog.group_label.text() and not dialog.characters_button.isHidden()
    handbook = dialog.show_characters()
    assert handbook.group.currentText() == 'Ih' and handbook.characters.rowCount() == 10
    handbook.close()
    dialog.close()
