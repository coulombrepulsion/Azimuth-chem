"""Window tests — crystals and projects: the kind of a project, its tabs, its folder (from test_gui_files.py)."""

import os
import sys

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def test_a_crystal_is_a_project(window, tmp_path):
    # a CIF opened gets a project tab with the file in its folder; a tab of molecules shows «Компас · Молекула», the tab
    # of the crystal brings its crystal back; a second CIF is a tab of its own; a closed tab leaves its folder on disk
    # (when something was calculated in it — a CIF only looked at leaves none)
    from azimuth import crystal_projects, projects
    from modules.compass.chemistry import surface
    from tests.sextant.test_qe_inputs import silicon

    window.dirty = False
    molecules = window.ensure_project_tab()  # the water of the example in a project of molecules
    window.save_research_project()
    path = tmp_path / 'si.cif'
    path.write_text(surface.write_cif(silicon()), encoding='utf-8')
    window.opening_tool.open_path(str(path))
    window.crystal_window.reject()
    crystal = window.research_path()
    assert crystal_projects.is_crystal(crystal) and (crystal.parent / 'crystal.cif').is_file()
    assert window.compass_mode == 'crystal' and window.project_tabs.count() == 2
    assert window.research_document_path() == crystal  # the calculations go into its folder
    assert Path(window.run_tool.jobs_root()) == crystal.parent / 'calculations'
    assert window.project_molecules.rowCount() == 1 and 'кристалл' in window.project_caption.text()
    shown = window.document()
    window.activate_project_tab(window.project_sessions.index(molecules))
    assert window.compass_mode == 'molecule' and window.research_path() == molecules and window.molecule.formula == 'H2O'
    window.activate_project_tab(window.project_sessions.index(crystal))
    assert window.compass_mode == 'crystal' and window.document() is shown and window.crystal is not None
    cscl = str(Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'CsCl.cif')
    # a CIF opened while a crystal project is shown — one more crystal of it, in
    # its tab; its list has both, a row chosen shows its crystal
    window.opening_tool.open_example_path(cscl)
    window.crystal_window.reject()
    assert window.research_path() == crystal and window.project_tabs.count() == 2 and window.document() is shown
    assert [c['title'] for c in crystal_projects.crystals(crystal)][1] == 'CsCl' and (crystal.parent / 'crystal-2.cif').is_file()
    assert window.project_molecules.rowCount() == 2 and 'Cs' in window.molecule.formula
    assert window.project_mode_tabs.isTabEnabled(1)  # the batch of crystals (crystal_batch.py)
    window.project_molecule_chosen(0)
    assert crystal_projects.active(crystal) == crystal_projects.FIRST and 'Si' in window.molecule.formula
    assert window.document() is shown and len(window.documents) == 1
    window.activate_project_tab(window.project_sessions.index(molecules))  # from a tab of molecules — a project of its own
    window.opening_tool.open_example_path(cscl)
    window.crystal_window.reject()
    second = window.research_path()
    assert second != crystal and crystal_projects.is_crystal(second) and window.project_tabs.count() == 3
    assert window.document() is not shown and len(window.documents) == 2  # each crystal project — a tab of its own
    window.activate_project_tab(window.project_sessions.index(crystal))
    assert window.document() is shown and 'Si' in window.molecule.formula
    window.close_project_tab(window.project_sessions.index(crystal))
    # a CIF only looked at leaves no folder; one with a calculation stays — and one with two crystals
    assert crystal not in window.project_sessions and crystal.parent.exists() and shown not in window.documents
    crystal_projects.record_run(second, {'folder': 'calculations/scf', 'task': 'scf'})
    window.close_project_tab(window.project_sessions.index(second))
    assert second not in window.project_sessions and second.is_file()
    assert projects.Project.view(second).data[crystal_projects.KEY]['title'] == 'CsCl'
    for d in window.all_documents():
        d.dirty = False
    window.crystal_tool.set_compass_mode('molecule')


def test_a_crystal_leaves_its_project_and_comes_back(window, tmp_path, monkeypatch):
    # 0.375.1, the owner: «Нужно» (удаление кристалла из проекта): the crystal shown removed — the next one is shown;
    # its file stays; «Вернуть удалённые» puts it back in the list; the last crystal stays
    from azimuth import crystal_projects

    window.dirty = False
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
    window.crystal_window.reject()
    crystal = window.research_path()
    window.opening_tool.open_example_path(str(examples / 'benzoic_acid.cif'))
    window.crystal_window.reject()
    assert window.project_molecules.rowCount() == 2 and crystal_projects.active(crystal) != crystal_projects.FIRST
    assert 'C' in window.molecule.formula and 'Cs' not in window.molecule.formula
    gone = window.remove_project_molecules(['crystal:2'], delete_files=False)  # Delete in the list: the same
    assert gone == ['2'] and window.project_molecules.rowCount() == 1 and 'Cs' in window.molecule.formula
    assert (crystal.parent / 'crystal-2.cif').is_file()
    said = []
    monkeypatch.setattr(window, 'error', lambda exc: said.append(str(exc)))
    assert window.remove_project_crystals(['crystal'], confirm=False) == [] and window.project_molecules.rowCount() == 1
    assert said and 'Последний кристалл' in said[0]
    back = window.restore_project_molecules()
    assert len(back) == 1 and window.project_molecules.rowCount() == 2
    for d in window.all_documents():
        d.dirty = False
    window.crystal_tool.set_compass_mode('molecule')


def test_closing_the_only_crystal_project_stays_in_crystal(window, tmp_path):
    manifest, _ = crystal_project_with_charges(tmp_path)
    for path in list(window.project_sessions):  # only the crystal project open
        window.close_project_tab(window.project_sessions.index(path))
    window.open_project_path(str(manifest))
    assert window.compass_mode == 'crystal'
    window.close_project_tab(window.project_sessions.index(Path(manifest).resolve()))
    assert window.compass_mode == 'crystal' and not window.crystal and Path(manifest).is_file()
    window.crystal_tool.set_compass_mode('molecule')


def test_molecules_after_a_crystal_are_not_in_its_project(window):
    # «Компас · Молекула» after a crystal project, with no project of molecules —
    # the tab «Новый проект» is the current one, and the molecule saved goes into a new project of molecules
    from azimuth import crystal_projects
    from azimuth.core import read_xyz

    window.dirty = False
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
    window.crystal_window.reject()
    crystal = window.research_path()
    assert crystal_projects.is_crystal(crystal)
    window.crystal_tool.set_compass_mode('molecule')
    tabs = [window.project_tabs.tabText(k) for k in range(window.project_tabs.count())]
    assert window.research_path() is None and tabs[-1] == 'Новый проект'
    assert window.project_tabs.currentIndex() == len(tabs) - 1
    window.load_molecule(read_xyz('3\nwater\nO 0 0 0\nH 0 0.76 0.58\nH 0 -0.76 0.58'))
    made = window.ensure_project_tab()
    assert made != crystal and not crystal_projects.is_crystal(made)
    assert window.project_tabs.currentIndex() == window.project_sessions.index(made)
    for d in window.all_documents():
        d.dirty = False


def test_sextant_follows_the_kind_of_the_project_tab(window, monkeypatch):
    from azimuth.core import read_xyz

    window.dirty = False
    window.load_molecule(read_xyz('3\nwater\nO 0 0 0\nH 0 0.76 0.58\nH 0 -0.76 0.58'))
    molecules = window.ensure_project_tab()
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
    window.crystal_window.reject()
    crystal = window.research_path()
    page = window.crystal_mode_tool.page
    # the tab of a project of molecules has the icon of a molecule, that of a crystal — of a crystal
    tabs = window.project_tabs
    assert tabs.tabData(window.project_sessions.index(molecules)) == 'molecule' and not tabs.tabIcon(0).isNull()
    assert tabs.tabData(window.project_sessions.index(crystal)) == 'crystal'
    window.navigate(1)
    for target, is_crystal in ((molecules, False), (crystal, True), (molecules, False)):
        window.project_tabs.setCurrentIndex(window.project_sessions.index(target))
        assert (window.calc_stack.currentWidget() is page) == is_crystal
        assert window.project_tabs.currentIndex() == window.project_sessions.index(target)
    assert 'Quantum ESPRESSO' not in [window.program.itemText(k) for k in range(window.program.count())]
    window.project_tabs.setCurrentIndex(window.project_sessions.index(crystal))
    programs = window.crystal_mode_tool.panel.program_box
    assert [programs.itemData(k) for k in range(programs.count())] == ['qe', 'cp2k'] + (
        [] if os.name == 'nt' else ['gpaw', 'siesta'])  # GPAW: 0.368.0
    # with the server chosen the crystal page has the buttons of the server and of its files, as a molecule (the owner's
    # Windows, 2026-11-24: there were none)
    tool, panel = window.crystal_mode_tool, window.crystal_mode_tool.panel
    assert not tool.server_button.isVisibleTo(page) and not tool.server_files_button.isVisibleTo(page)

    class Profile:
        def title(self):
            return 'lab'

    monkeypatch.setattr(panel, 'server_profile', lambda: Profile())
    panel.update_where()
    tool.set_where('server')
    assert panel.on_server() and tool.server_button.isVisibleTo(page) and tool.server_files_button.isVisibleTo(page)
    tool.set_where('local')
    assert not tool.server_button.isVisibleTo(page)
    for d in window.all_documents():
        d.dirty = False


def test_a_new_project_has_no_kind_until_something_is_in_it(window, monkeypatch):
    from azimuth import crystal_projects
    from azimuth.core import read_xyz

    window.dirty = False
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.load_molecule(read_xyz('3\nwater\nO 0 0 0\nH 0 0.76 0.58\nH 0 -0.76 0.58'))
    molecules = window.ensure_project_tab()
    tabs = window.project_tabs
    assert tabs.tabData(window.project_sessions.index(molecules)) == 'molecule'
    window.new_project_tab()
    empty = window.research_path()
    assert tabs.tabData(window.project_sessions.index(empty)) == '' and tabs.tabIcon(tabs.currentIndex()).isNull()
    window.navigate(1)
    assert window.program.findData('qe') >= 0 and window.program.findData('cp2k') >= 0
    # a program of a crystal chosen: a CIF is opened, it takes the place of the empty project, its page — with CP2K
    def open_cif():
        window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
        window.crystal_window.reject()
        return 'CsCl.cif'

    monkeypatch.setattr(window.crystal_tool, 'open_cif', open_cif)
    before = window.program.currentData()
    window.program.setCurrentIndex(window.program.findData('cp2k'))
    crystal = window.research_path()
    assert crystal_projects.is_crystal(crystal) and empty not in window.project_sessions
    assert window.project_sessions == [molecules, crystal]
    assert window.calc_stack.currentWidget() is window.crystal_mode_tool.page
    assert window.crystal_mode_tool.panel.program == 'cp2k'
    assert window.program.findData('qe') < 0 and window.program.currentData() == before
    assert window.preferences.value('sextant_program') != 'cp2k'
    for d in window.all_documents():
        d.dirty = False


def test_the_tab_of_a_loose_molecule_stays_beside_a_crystal(window):
    # the tab stays and brings the molecule back
    from azimuth.core import read_xyz

    window.dirty = False
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
    window.crystal_window.reject()
    window.crystal_tool.set_compass_mode('molecule')
    window.load_molecule(read_xyz('5\nmethane\nC 0 0 0\nH 0.63 0.63 0.63\nH -0.63 -0.63 0.63\nH -0.63 0.63 -0.63\n'
                                  'H 0.63 -0.63 -0.63'))
    tabs = window.project_tabs
    # the molecule drawn of no project, left for another tab, is written into a draft
    # project of its own — its tab is a project tab from then on, it cannot vanish
    for section in (0, 1):
        window.navigate(section)
        tabs.setCurrentIndex(0)
        assert window.compass_mode == 'crystal' and tabs.count() == 2 and tabs.tabData(1) == 'molecule'
        assert len(window.project_sessions) == 2
        kept = window.project_sessions[1]
        tabs.setCurrentIndex(1)
        assert window.compass_mode == 'molecule' and window.research_path() == kept
        assert window.molecule.formula == 'CH4' and tabs.currentIndex() == 1
    assert window.calc_stack.currentWidget() is not window.crystal_mode_tool.page
    for d in window.all_documents():
        d.dirty = False


def test_a_new_project_made_in_the_crystal_stays_there(window):
    from azimuth import crystal_projects

    window.dirty = False
    examples = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals'
    window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
    window.crystal_window.reject()
    cscl = window.research_path()
    empty = window.new_project_tab()
    tabs = window.project_tabs
    assert window.compass_mode == 'crystal' and window.crystal is None and tabs.tabData(tabs.currentIndex()) == ''
    tabs.setCurrentIndex(window.project_sessions.index(cscl))
    tabs.setCurrentIndex(window.project_sessions.index(empty))
    assert window.compass_mode == 'crystal' and window.research_path() == empty and window.crystal is None
    window.opening_tool.open_example_path(str(examples / 'CsCl.cif'))
    window.crystal_window.reject()
    second = window.research_path()
    assert crystal_projects.is_crystal(second) and empty not in window.project_sessions
    window.navigate(1)
    window.navigate(2)  # Spectrum of the crystal — the project of the crystal stays, no new project
    assert window.stack.currentIndex() == 2 and window.results_stack.currentWidget() is window.crystal_results
    assert window.research_path() == second and len(window.project_sessions) == 2
    # as the empty Spectrum of a molecule — the tabs with the first one alone, in it Quill with her
    # magnifier and the hint in place of the plots and the table; no list of runs
    empty = window.crystal_results
    tabs = empty.tabs
    assert tabs.isVisibleTo(empty) and empty.empty.isVisibleTo(empty) and not empty.runs.isVisibleTo(empty)
    assert [tabs.isTabVisible(k) for k in range(tabs.count())].count(True) == 1
    assert tabs.currentIndex() == empty.optimization_tab and empty.steps_table.rowCount() == 0
    assert empty.steps_table.isVisibleTo(empty) and not empty.energy_plot.isVisibleTo(empty)  # the table empty
    assert tabs.header.isVisibleTo(empty) and tabs.header.count() == 1  # the tabs on the top of the frame, as a molecule's
    # the cards share the width 2 : 3, as a molecule's — in a splitter whose handle the user moves (0.249.33)
    split = empty.tabs.widget(empty.optimization_tab).layout().itemAt(0).widget()
    assert split.objectName() == 'sideSplit' and split.count() == 2
    assert [split.widget(k).sizePolicy().horizontalStretch() for k in range(2)] == [2, 3]
    assert not empty.empty_quill.pixmap().isNull() and empty.empty_quill.isVisibleTo(empty)
    from PySide6.QtCore import Qt

    assert 'Секстанте' in empty.empty_text.text() and empty.empty_text.alignment() & Qt.AlignmentFlag.AlignHCenter
    # another tab of a crystal chosen in Spectrum — Spectrum stays, with the results of that crystal
    window.project_tabs.setCurrentIndex(window.project_sessions.index(cscl))
    assert window.stack.currentIndex() == 2 and window.results_stack.currentWidget() is window.crystal_results
    assert window.research_path() == cscl and 'CsCl' in window.crystal_results.heading.text()
    for d in window.all_documents():
        d.dirty = False


def test_a_project_opens_from_the_crystal(window, tmp_path, monkeypatch):
    # the dialog of «Открыть CIF…» and of
    # the folder of the empty field takes a project too; the project of a crystal is then among «Недавние файлы»
    from PySide6.QtWidgets import QFileDialog

    from azimuth import crystal_projects
    from modules.compass.chemistry import surface
    from tests.sextant.test_qe_inputs import silicon

    path = crystal_projects.create(tmp_path / 'projects', 'Si', surface.write_cif(silicon()))
    window.crystal_tool.set_compass_mode('crystal')
    assert 'Открыть проект' in window.viewer.empty_text
    asked = []

    def chosen(parent, title, start, kinds):
        asked.append(kinds)
        return str(path), ''

    monkeypatch.setattr(QFileDialog, 'getOpenFileName', chosen)
    assert window.crystal_tool.open_cif() == str(path)
    assert '*.qcc' in asked[0] and window.compass_mode == 'crystal' and window.research_path() == Path(path).resolve()
    assert str(Path(path).resolve()) in window.file_tool.recent_files()


def test_the_folder_of_projects_opens(window, tmp_path, monkeypatch):
    # the file dialog of the system in «Проекты/Кристаллы» from «Компас · Кристалл», in «Проекты/Молекулы» otherwise,
    # project.qcc chosen
    from PySide6.QtWidgets import QFileDialog

    from azimuth import crystal_projects
    from modules.compass.chemistry import surface
    from tests.sextant.test_qe_inputs import silicon

    monkeypatch.setenv('AZIMUTH_PROJECTS_DIR', str(tmp_path))
    crystal = crystal_projects.create(window.projects_root('crystal'), 'Si', surface.write_cif(silicon()))
    from azimuth import project_folders

    crystals = project_folders.kind_root(tmp_path, 'crystal')  # «Кристаллы», «Crystals» on Windows
    assert Path(crystal).parent.parent == crystals
    asked = []

    def chosen(parent, title, start, kinds):
        asked.append((start, kinds))
        return answer[0], ''

    monkeypatch.setattr(QFileDialog, 'getOpenFileName', chosen)
    answer = [str(crystal)]
    window.crystal_tool.set_compass_mode('crystal')
    window.open_project()
    assert asked[-1] == (str(crystals), 'Азимут (*.qcc)') and window.research_path() == Path(crystal).resolve()
    window.crystal_tool.set_compass_mode('molecule')
    answer[0] = ''
    assert window.open_project() is None  # nothing chosen; no «Молекулы» yet — the folder of projects
    assert asked[-1][0] == str(tmp_path)
    path = window.new_project_tab()
    assert Path(path).parent.parent == project_folders.kind_root(tmp_path, 'molecule')


def test_the_place_of_a_crystal_is_no_window(window, monkeypatch):
    # the panel of Sextant keeps «Где считать» out of its form; with a server set up the list was shown — with no
    # parent, as a window of its own
    from types import SimpleNamespace

    from modules.compass.actions.qe_window import QePanel

    panel = QePanel(window, None, '', None, compact=False, where_in_form=False)
    monkeypatch.setattr(panel, 'server_profile', lambda: SimpleNamespace(title=lambda: 'кластер'))
    panel.update_where()
    assert panel.where.count() == 2 and not panel.where.isVisible() and not panel.where_label.isVisible()
    panel.deleteLater()


def test_a_crystal_project_opens_with_its_steps(window, tmp_path):
    # the project of a crystal with an optimization done opens with its steps in the panel of the steps, the last one
    # shown
    import shutil

    from azimuth import crystal_projects

    cif = Path(__file__).resolve().parents[2] / 'examples' / '10-crystals' / 'CsCl.cif'
    manifest = crystal_projects.create(tmp_path, 'CsCl', cif.read_text(encoding='utf-8'))
    shutil.copytree(Path(__file__).resolve().parents[1] / 'data' / 'cp2k' / 'cscl_cellopt',
                    Path(manifest).parent / 'calculations' / 'cp2k-CsCl-1')
    crystal_projects.record_run(manifest, {'folder': 'calculations/cp2k-CsCl-1', 'program': 'cp2k'})
    window.open_project_path(str(manifest))
    assert window.compass_mode == 'crystal' and len(window.drawer.steps) == 11 and window.drawer.current == 10
    assert window.browsing and abs(window.drawer.steps[-1].adopted.cell.a - 5.2841042) < 1e-6
