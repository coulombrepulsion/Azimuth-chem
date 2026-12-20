"""Window tests — Sextant: queues, conformers, chains of calculations and the doctor (from test_gui_sextant.py)."""

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers
from tests.fake_programs import program_script


def test_conformer_search_window(window, app, tmp_path, monkeypatch):
    from modules.compass.panels.trajectory_drawer import PAGES

    # butane — three candidates in the table and the drawer, a fake xtb gives each an energy that
    # depends on the C–C–C–C dihedral (anti lowest), the ranking, the shares, «Взять выбранный», XYZ
    import sys
    import time

    from modules.compass.chemistry import library, torsion
    from modules.compass.chemistry.formats import read_xyz_frames

    fake = tmp_path / 'bin' / 'xtb'
    fake.parent.mkdir()
    fake = program_script(
        fake,
        f'#!{sys.executable}\n'
        'import math, shutil, sys\n'
        'lines = open(sys.argv[1]).read().split("\\n")\n'
        'p = [list(map(float, l.split()[1:4])) for l in lines[2:6]]\n'
        'def sub(a, b): return [a[k] - b[k] for k in range(3)]\n'
        'def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]\n'
        'b1, b2, b3 = sub(p[1], p[0]), sub(p[2], p[1]), sub(p[3], p[2])\n'
        'n1, n2 = cross(b1, b2), cross(b2, b3)\n'
        'phi = math.atan2(math.sqrt(sum(x*x for x in b2)) * sum(b1[k]*n2[k] for k in range(3)), sum(n1[k]*n2[k] for k in range(3)))\n'
        'energy = -15.0 + 0.0015 * (1 + math.cos(phi))\n'
        'shutil.copy(sys.argv[1], "xtbopt.xyz")\n'
        'print("      |                           x T B                           |")\n'
        'print("   * xtb version 6.6.1 (fake)")\n'
        'print("   *** GEOMETRY OPTIMIZATION CONVERGED AFTER 1 ITERATIONS ***")\n'
        'print(f"          | TOTAL ENERGY      {energy:.12f} Eh   |")\n'
        'print(" * finished run on 2026/10/24")\n'
    )
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(fake) if kind == 'xtb' else None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    show_model(window, app)
    window.dirty = False
    butane = library.molecule(next(k for k in library.keys() if k.startswith('Бутан')))
    window.load_molecule(butane)
    w = window.compass_dialogs.conformers()
    try:
        rows = w.search()
        # the conformers on their own page of the drawer, its tab appears with them
        assert not window.drawer.steps and window.drawer.page() == 'conformers'
        assert len(rows) == 3 and w.table.rowCount() == 3 and window.browsing and len(window.drawer.conformers) == 3
        assert window.drawer.tab_bar.isTabVisible(PAGES.index('conformers')) and window.drawer.width() == 372  # a list of the pages
        assert w.refine()
        end = time.monotonic() + 60
        while w.timer.isActive():
            assert time.monotonic() < end, 'the fake xtb did not finish'
            w.poll()
            app.processEvents()
            time.sleep(0.02)
        # CREGEN: gauche+ and gauche− have the same energy and rotational constants — one conformer
        # with two rotamers, so two rows, and the gauche share counts twice
        assert len(w.rows) == 2 and w.rows[0][3] == 0.0 and [r[5] for r in w.rows] == [1, 2]
        a, b, c, d = 0, 1, 2, 3  # the chain of the library butane: C0–C1–C2–C3
        assert abs(abs(torsion.dihedral(w.rows[0][0], a, b, c, d)) - 180) < 1e-6  # anti is lowest
        dE = 0.0015 * 1.5 * 627.5094740631
        assert w.rows[1][3] == pytest.approx(dE, rel=1e-6) and sum(r[4] for r in w.rows) == pytest.approx(1.0)
        from math import exp

        assert w.rows[1][4] / w.rows[0][4] == pytest.approx(2 * exp(-dE / (0.0019872043 * 298.15)), rel=1e-6)
        assert window.drawer.conformers[0][1] == pytest.approx(-15.0, abs=1e-9)
        window.drawer.select_conformer(1)  # the chosen conformer is on the model
        assert [x.position for x in window.molecule.atoms] == [
            pytest.approx(x.position, abs=1e-7) for x in window.drawer.conformers[1][0].atoms]
        tab = window.current_document
        window.new_document()  # another tab has no conformers: no tab «Конформеры»
        assert not window.drawer.tab_bar.isTabVisible(PAGES.index('conformers')) and not window.drawer.conformers
        window.switch_document(tab)  # back: they are kept, the chosen one too
        assert len(window.drawer.conformers) == 2 and window.drawer.conformer_current == 1
        window.close_document(len(window.documents) - 1)
        window.trajectory_tool.set_trajectory_open(True, 'conformers')
        w.show_row(1)
        saved = w.save_xyz(tmp_path / 'conformers.xyz')
        assert len(read_xyz_frames(saved.read_text(encoding='utf-8'))) == 2
        assert w.take(1) and not window.browsing
        assert abs(abs(torsion.dihedral(window.molecule, a, b, c, d)) - 60) < 1e-4
    finally:
        w.close()


def test_conformer_window_bee_colony(window, app, tmp_path, monkeypatch):
    # «Пчелиный поиск (ABC)» — every structure it asks for is an xtb run (a fake xtb: the energy of the
    # C–C–C–C dihedral of butane, the geometry as given); all runs in one folder ABC_…; the conformers kept go to the
    # table and to «Конформеры» of the drawer, anti near the top
    import sys
    import time

    from modules.compass.chemistry import library, torsion

    fake = tmp_path / 'bin' / 'xtb'
    fake.parent.mkdir()
    fake = program_script(
        fake,
        f'#!{sys.executable}\n'
        'import math, shutil, sys\n'
        'lines = open(sys.argv[1]).read().split("\\n")\n'
        'p = [list(map(float, l.split()[1:4])) for l in lines[2:6]]\n'
        'def sub(a, b): return [a[k] - b[k] for k in range(3)]\n'
        'def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]\n'
        'b1, b2, b3 = sub(p[1], p[0]), sub(p[2], p[1]), sub(p[3], p[2])\n'
        'n1, n2 = cross(b1, b2), cross(b2, b3)\n'
        'phi = math.atan2(math.sqrt(sum(x*x for x in b2)) * sum(b1[k]*n2[k] for k in range(3)), sum(n1[k]*n2[k] for k in range(3)))\n'
        'energy = -15.0 + 0.0015 * (1 + math.cos(phi))\n'
        'shutil.copy(sys.argv[1], "xtbopt.xyz")\n'
        'print("   * xtb version 6.6.1 (fake)")\n'
        'print("   *** GEOMETRY OPTIMIZATION CONVERGED AFTER 1 ITERATIONS ***")\n'
        'print(f"          | TOTAL ENERGY      {energy:.12f} Eh   |")\n'
        'print(" * finished run on 2026/10/28")\n'
    )
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(fake) if kind == 'xtb' else None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    # a fixed seed — the fake xtb does not optimize, so with 2 iterations the colony finds anti only in about
    # 3 runs of 4 (40 seeds tried: 10 ended at 44-85° from anti); seed 0 reaches anti exactly
    from modules.compass.chemistry import abc_search

    unseeded = abc_search.search
    monkeypatch.setattr(abc_search, 'search', lambda *a, **k: unseeded(*a, **{**k, 'seed': 0}))
    show_model(window, app)
    window.dirty = False
    butane = library.molecule(next(k for k in library.keys() if k.startswith('Бутан')))
    window.load_molecule(butane)
    w = window.compass_dialogs.conformers()
    try:
        w.abc_confs.setValue(2)
        w.abc_iterations.setValue(2)
        assert w.run_abc() and w.mode == 'abc' and not w.abc_button.isEnabled()
        assert 'глобальный поиск' in w.status.text() and 'xtb № 1' in w.status.text()  # where the search is
        w.abc_progress.update(stage='local', local=3, local_max=2, taken=2, rejected=1)
        assert 'локальный поиск 3 из не больше 2 · найдено 2, отвергнуто 1' in w.abc_status('x')
        w.abc_progress.update(stage='global')
        end = time.monotonic() + 120
        while w.timer.isActive():
            assert time.monotonic() < end, 'the bee colony did not finish'
            w.poll()
            app.processEvents()
            time.sleep(0.01)
        assert w.rows and w.abc is None and w.abc_button.isEnabled() and w.abc_count > 3
        folders = list((tmp_path / 'jobs').iterdir())
        assert len(folders) == 1 and folders[0].name.startswith('ABC_')
        assert abs(abs(torsion.dihedral(w.rows[0][0], 0, 1, 2, 3)) - 180) < 40  # the lowest is close to anti
        assert window.drawer.page() == 'conformers' and window.drawer.conformer_source == 'конформеры (ABC)'
    finally:
        w.close()


def test_conformer_window_runs_crest(window, app, tmp_path, monkeypatch):
    # a fake crest checks its options and writes crest_conformers.xyz (three frames: the structure,
    # a duplicate 0.006 kcal/mol higher, the same structure 3.1 kcal/mol higher, and one 7 kcal/mol higher
    # beyond the energy window); the window reads and sorts it as CREGEN does
    import sys
    import time

    from modules.compass.chemistry import library

    fake = tmp_path / 'bin' / 'crest'
    fake.parent.mkdir()
    fake = program_script(
        fake,
        f'#!{sys.executable}\n'
        'import sys\n'
        'assert sys.argv[1].endswith(".xyz") and sys.argv[2:4] == ["--gfn2", "--chrg"] and "--quick" in sys.argv\n'
        'assert sys.argv[sys.argv.index("--ewin") + 1] == "6" and sys.argv[sys.argv.index("--mdlen") + 1] == "x2"\n'
        # the window of CREGEN; twice the metadynamics for a small molecule (butane, 14 atoms)
        'lines = open(sys.argv[1]).read().splitlines()\n'
        'body = "\\n".join(lines[2:])\n'
        'with open("crest_conformers.xyz", "w") as f:\n'
        '    for e in (-15.0, -14.99999, -14.995, -14.988):\n'
        '        f.write(f"{lines[0]}\\n  {e:.8f}\\n{body}\\n")\n'
        'print(" CREST terminated normally.")\n'
    )
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(fake) if kind == 'crest' else None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    show_model(window, app)
    window.dirty = False
    window.load_molecule(library.molecule(next(k for k in library.keys() if k.startswith('Бутан'))))
    w = window.compass_dialogs.conformers()
    try:
        w.quick.setChecked(True)
        assert w.run_crest()
        assert w.spinner.running()  # the compass turns while CREST searches
        # «Свернуть» — the search goes on behind, the board of the long work shows it (the left panel)
        assert w.away_button.isEnabled() and w.put_away() and not w.isVisible()
        assert window.activities.get('conformers').parked and window.activities.running()
        end = time.monotonic() + 30
        while w.timer.isActive():
            assert time.monotonic() < end, 'the fake crest did not finish'
            w.poll()
            app.processEvents()
            time.sleep(0.02)
        energies = [r[2] for r in w.rows]
        assert not w.spinner.running()
        assert window.activities.get('conformers').state == 'done'  # put away: its end waits in the panel
        w.reopen()
        assert window.activities.get('conformers') is None  # seen in its window
        assert energies == [-15.0, -14.995]  # duplicate dropped (ΔE < 0.05 kcal/mol, RMSD 0), 7 kcal/mol beyond 6
        # the conformers are a page of their own in the drawer, not steps
        assert w.rows[1][3] == pytest.approx(0.005 * 627.5094740631, rel=1e-9) and len(window.drawer.conformers) == 2
        # the structure beyond the window is named, with how far above it lies
        assert 'Выше окна: 1, ближайшая на 7.5 ккал/моль' in w.status.text()
        assert 'Initial geometry optimization failed' in w.crest_failure(' Initial geometry optimization failed!')
        assert 'crest.out' in w.crest_failure('anything else')
    finally:
        w.close()


def test_conformer_window_methods_and_their_settings(window, app, monkeypatch):
    # the method in a drop-down list, only its settings shown; the one suggested for the molecule; the defaults
    from modules.compass.chemistry import library
    from modules.compass.actions.conformer_actions import ConformerWindow

    show_model(window, app)
    window.dirty = False
    window.load_molecule(library.molecule(next(k for k in library.keys() if k.startswith('Бутан'))))
    w = window.compass_dialogs.conformers()
    try:
        w.show()
        app.processEvents()
        assert w.objectName() == 'workspace' and w.go_button.objectName() == 'primary'
        assert w.method.currentData() == 'scan' and w.limit.isVisibleTo(w) and not w.mdlen.isVisibleTo(w)
        assert w.limit.value() == 200 and w.abc_confs.value() == 10 and w.energy_window.value() == 6.0
        assert w.mdlen.value() == 2.0  # butane, 14 atoms: CREST would give it the shortest metadynamics
        heights = {}  # the height of each method the same, however it was come to
        for key, shown, hidden in (('abc', w.abc_confs, w.limit), ('crest', w.mdlen, w.abc_confs), ('scan', w.step, w.quick),
                                   ('abc', w.abc_confs, w.limit)):
            w.method.setCurrentIndex(w.method.findData(key))
            app.processEvents()
            assert shown.isVisibleTo(w) and not hidden.isVisibleTo(w)
            # no description under the choice — every method is told behind «?» by it
            assert w.method_note.text() == '?' and all(title in w.method_note.help for _, title, _ in ConformerWindow.METHODS)
            assert w.energy_window.isVisibleTo(w) and w.temperature.isVisibleTo(w)  # shared by all
            # the window fixed to the settings of the method chosen, nothing over anything
            assert w.minimumSize() == w.maximumSize() == w.size()
            heights[key] = w.height()
            pages = w.pages.mapTo(w, w.pages.rect().bottomLeft()).y()
            assert pages <= w.energy_window.mapTo(w, w.energy_window.rect().topLeft()).y()
        assert len(heights) == 3 and heights['abc'] < heights['scan']  # back from «Перебор»: lower at once
        assert [ConformerWindow.suggested_method(n) for n in (0, 4, 5, 10, 11)] == ['scan', 'scan', 'abc', 'abc', 'crest']
        w.refine_auto.setChecked(False)
        w.method.setCurrentIndex(w.method.findData('scan'))  # the loop above ends on ABC
        rows = w.start_search()  # the scan without xtb: the candidates only, «Уточнить в xtb» enabled
        assert len(rows) == 3 and w.refine_button.isEnabled() and w.job is None
        # 2026-11-18 only the columns with something in them — the candidates have
        # their score, no energies yet
        assert not w.table.isColumnHidden(1) and all(w.table.isColumnHidden(j) for j in (2, 3, 4))
        # with «Сразу уточнить» the candidates are
        # kept for xtb, not shown — the table empty, the drawer not opened again for them
        drawer = window.drawer
        loaded = []
        monkeypatch.setattr(window.trajectory_tool, 'load_conformers', lambda *a, **k: loaded.append(a))
        kept = w.search(show=False)
        assert len(kept) == 3 and w.table.rowCount() == 0 and not loaded
        # an open drawer opened again stays where it is (no second slide)
        window.trajectory_tool.set_trajectory_open(True, 'conformers')
        drawer.slide.setCurrentTime(drawer.slide.duration())
        app.processEvents()
        drawer.open_drawer(True)
        assert drawer.slide.state() != drawer.slide.State.Running
    finally:
        w.close()


def test_queue_of_conformers(window, app, tmp_path, monkeypatch):
    # the conformers of the drawer run as a queue with the same settings: the dialog checks those within
    # 3 kcal/mol; the jobs go one after another (a failure does not stop the queue); at the end the table in «Анализ»
    # and the conformers sorted again by the new energies on the page «Конформеры»; a queue left unfinished is offered
    # again («Продолжить очередь»)
    import sys
    import time
    from dataclasses import replace as _replace

    from modules.sextant import batch as batches
    from modules.sextant.batch_actions import OPEN_KEY, BatchDialog

    data = Path(__file__).parents[1] / 'data' / 'xtb' / 'dvb_sp'
    water = window.coordinate_tool.table_molecule()
    x0 = water.atoms[0].x
    fake = tmp_path / 'bin' / 'xtb'
    fake.parent.mkdir()
    # the energy depends on the shift of the first atom: shift 1 is lower than shift 0; shift 2 fails
    fake = program_script(
        fake,
        f'#!{sys.executable}\nimport sys\n'
        f'lines = open(sys.argv[1]).read().splitlines()\nshift = round(float(lines[2].split()[1]) - {x0!r})\n'
        f'if shift == 2:\n    sys.exit(1)\n'
        f'text = open({str(data / "dvb_sp.out")!r}).read()\n'
        f'sys.stdout.write(text.replace("-26.425939358406", "%.12f" % (-26.4 - 0.002 * shift)))\n'
    )
    saved = window.preferences.value('sextant_program')
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(fake) if kind == 'xtb' else None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')

    def shifted(k):
        return _replace(water, atoms=tuple(_replace(a, x=a.x + k) for a in water.atoms))

    try:
        window.navigate(0)
        window.trajectory_tool.load_conformers([(shifted(0), -26.40, 0.0, 0.6), (shifted(1), -26.399, 0.6, 0.3),
                                (shifted(2), -26.39, 6.3, 0.1)], 'CREST')
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('xtb'))
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        window.input_tool.refresh_input()
        assert not window.batch_button.isHidden()
        source, rows = window.batch_tool.batch_source()
        assert source == 'CREST' and len(rows) == 3 and rows[2][2] == 6.3
        dialog = BatchDialog(window, source, [(name, delta) for name, _, delta, _, _ in rows])
        assert dialog.count.value() == 2 and dialog.chosen() == [0, 1]  # within 3 kcal/mol
        dialog.count.setValue(3)
        assert dialog.chosen() == [0, 1, 2]
        dialog.deleteLater()
        again = BatchDialog(window, source, [(name, delta) for name, _, delta, _, _ in rows], [0, 2])
        assert again.chosen() == [0, 2]  # «Изменить выбор…» starts from the choice made
        again.deleteLater()
        # the queue chosen is seen in the card of the calculation; «Запустить очередь» starts it
        assert window.batch_banner.isHidden() and window.run_button.text() == 'Запустить расчёт'
        window.batch_tool.set_batch_plan([0, 1, 2])
        assert not window.batch_banner.isHidden() and 'Очередь: 3 из 3 · CREST' in window.batch_banner_text.text()
        assert window.run_button.text() == 'Запустить очередь (3)' and window.batch_button.isChecked()
        window.batch_tool.clear_batch_plan()
        assert window.batch_banner.isHidden() and not window.batch_button.isChecked()
        window.batch_tool.set_batch_plan([0, 1, 2])
        queue = window.run_tool.run_calculation()
        assert queue is window.batch and window.batch_plan is None and window.run_button.text() == 'Идёт очередь…'
        # while it runs, the band tells the queue that runs — not a choice to start again
        assert not window.batch_banner.isHidden() and 'Идёт очередь: 1 из 3' in window.batch_banner_text.text()
        assert window.batch_tool.batch_change_button.isHidden() and window.batch_tool.batch_cancel_button.isHidden()
        assert queue is not None and window.batch is queue and queue.items[0].state == 'running'
        assert window.preferences.value(OPEN_KEY) == str(queue.folder)
        jw = window.job_window
        assert not jw.queue.isHidden() and not jw.skip_button.isHidden() and 'Очередь 1 из 3' in jw.heading.text()
        # while the queue runs, one line each above the list; the stages — their last line in a kept line
        assert jw.compact and not jw.heading.wordWrap() and not jw.status.wordWrap() and jw.stages_title.isHidden()
        assert jw.stages.maximumHeight() == jw.stages.fontMetrics().lineSpacing()
        jw.add_stage('a', 'один')
        jw.add_stage('b', 'два')
        assert 'два' in jw.stages.text() and 'один' not in jw.stages.text() and jw.stages_title.isHidden()
        end = time.monotonic() + 60
        while window.batch is not None:
            assert time.monotonic() < end, 'the queue did not finish'
            window.run_tool.poll_job()
            app.processEvents()
            time.sleep(0.05)
        assert [item.state for item in queue.items] == ['done', 'done', 'failed']
        assert window.batch_banner.isHidden() and window.run_button.text() == 'Запустить расчёт'  # over
        assert not jw.compact and jw.heading.wordWrap()  # over: in full again
        assert queue.items[1].energy == pytest.approx(-26.402)
        assert window.preferences.value(OPEN_KEY) is None and window.resume_batch_button.isHidden()
        # the conformers again, the lowest first: the second one is now the first
        conformers = window.drawer.conformers
        assert len(conformers) == 2 and conformers[0][1] == pytest.approx(-26.402)
        assert conformers[1][2] == pytest.approx(0.002 * batches.HARTREE_KCAL) and 'очередь' in window.drawer.conformer_source
        assert conformers[0][0].atoms[0].x == pytest.approx(x0 + 1)
        table = list((queue.folder / 'Анализ').glob('batch_energies.csv'))
        assert table and 'ошибка' in table[0].read_text(encoding='utf-8-sig')
        assert not jw.compass_button.isHidden() and jw.skip_button.isHidden() and 'закончена' in window.run_status.text()
        assert window.run_tool.go_to_result('compass') == 'compass' and window.drawer.page() == 'conformers'
        # a queue left by closing the program: «Продолжить очередь»
        left = batches.Batch('xtb', queue.calc, [batches.BatchItem('c', shifted(0))], queue.folder.parent / 'left')
        left.folder.mkdir()
        left.save()
        window.preferences.setValue(OPEN_KEY, str(left.folder))
        window.navigate(1)
        window.batch_tool.update_batch_buttons()
        assert not window.resume_batch_button.isHidden()
        # a choice is forgotten when the rows of the drawer change (another search)
        window.batch_tool.set_batch_plan([0, 1])
        window.trajectory_tool.load_conformers([(shifted(0), None, None, None), (shifted(1), None, None, None)], 'xtb')
        window.input_tool.refresh_input()
        assert window.batch_plan is None and window.batch_banner.isHidden()
    finally:
        window.preferences.remove(OPEN_KEY)
        window.program.setCurrentIndex(0)
        if saved is None:
            window.preferences.remove('sextant_program')
        else:
            window.preferences.setValue('sextant_program', saved)


def test_fukui_queue_and_window(window, app, tmp_path, monkeypatch):
    # the task «Функции Фукуи (N, N+1, N−1)» of Sextant (ORCA) makes a queue of three single points of the molecule at
    # its geometry — the anion and the cation doublets; then, for the result N of such a queue, «±» → «Функции Фукуи…»:
    # a fake Multiwfn gives the Hirshfeld charges of each wavefunction (the recorded output of water, its charges
    # changed), f⁺ f⁻ f⁰ Δf go onto the model, the table into «Анализ» of the queue, the window tells the sites
    from PySide6.QtWidgets import QMenu

    from azimuth.core import FUKUI_TASK
    from modules.sextant import batch as batches
    from modules.spectrum.readers.orca_properties import Properties

    started = []
    monkeypatch.setattr(window.batch_tool, '_run_batch', lambda queue: started.append(queue) or queue)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    show_model(window, app)
    window.dirty = False
    window.load_molecule(read_xyz(EXAMPLES['Вода · H₂O']))
    window.navigate(1)
    app.processEvents()
    window.program.setCurrentIndex(window.program.findData('psi4'))
    assert window.task.findText(FUKUI_TASK) < 0  # Psi4: not offered (the orbitals of ORCA for Multiwfn)
    window.program.setCurrentIndex(window.program.findData('orca'))
    window.task.setCurrentIndex(window.task.findText(FUKUI_TASK))
    window.task_chosen()
    assert window.calculation().basis == 'def2-SVPD'  # the anion needs diffuse functions
    queue = window.run_tool.run_calculation()
    assert queue is started[0] and queue.purpose == 'fukui' and queue.calc.task == 'Энергия'
    assert [(i.charge, i.multiplicity) for i in queue.items] == [(0, 1), (-1, 2), (1, 2)]
    assert batches.Batch.load(queue.folder).purpose == 'fukui'
    window.task.setCurrentIndex(window.task.findText('Энергия'))
    # the queue done: three job folders with their outputs and Molden files
    data = Path(__file__).parents[1] / 'data' / 'multiwfn'
    recorded = (data / 'pop_water_hirshfeld.txt').read_text(encoding='utf-8')
    charges = {'n': (-0.30463436, 0.15231718, 0.15231718), 'anion': (-0.70, -0.15, -0.15), 'cation': (0.10, 0.45, 0.45)}
    for k, (key, item) in enumerate(zip(('n', 'anion', 'cation'), queue.items)):
        job = queue.folder / f'job{k}'
        job.mkdir()
        item.output, item.state = str(job / 'water.out'), 'done'
        (job / 'water.out').write_text('ORCA', encoding='utf-8')
        (job / 'water.molden.input').write_text(f'[Molden Format]\n{key}\n', encoding='utf-8')
        head, tail = recorded.split('Final atomic charges:')
        for was, now in zip((-0.30463436, 0.15231718, 0.15231718), charges[key]):
            tail = tail.replace(f' {was:.8f}', f' {now:.8f}', 1)
        (tmp_path / f'{key}.txt').write_text(head + 'Final atomic charges:' + tail, encoding='utf-8')
    queue.items[0].energy, queue.items[1].energy, queue.items[2].energy = -76.0, -75.95, -75.55
    queue.save()
    fake = fake_program(tmp_path / 'bin', f'''
key = open('input.molden', encoding='utf-8').read().split()[2]
cat(os.path.join({q(tmp_path)}, key + '.txt'))
''')
    old = window.preferences.value('multiwfn_program', '')
    window.preferences.setValue('multiwfn_program', str(fake))
    water = read_xyz(EXAMPLES['Вода · H₂O'])
    window.result_properties, window.result_source = Properties(geometry=water), 'water.out'
    window.output_path = queue.items[0].output
    window.sibling_molden, window.sibling_gbw = Path(queue.items[0].output).with_name('water.molden.input'), None
    try:
        menu = QMenu()
        window.property_tool.fill_properties_menu(menu)
        assert {a.text(): a for a in leaf_actions(menu)}['Функции Фукуи…'].isEnabled()
        dialog = window.property_tool.show_fukui(window.property_tool.fukui_folder())
        props = window.result_properties
        assert props.charges['fukui+'] == pytest.approx((0.39536564, 0.30231718, 0.30231718))
        assert props.charges['fukui-'] == pytest.approx((0.40463436, 0.29768282, 0.29768282))
        assert sum(props.charges['dual']) == pytest.approx(0, abs=1e-9) and window.overlay_choice['atom'] == 'fukui-plus'
        assert dialog.leaders()['plus'] == 'O1' and dialog.table.rowCount() == 3
        assert 'O1' in dialog.sites.text() and '12.25' in dialog.summary.text()  # IP = 0.45 Eh
        tables = queue.folder / 'Анализ'
        assert (tables / 'fukui_atoms.csv').is_file() and (tables / 'fukui_global.csv').is_file()
        dialog.close()
        window.output_path = str(tmp_path / 'other.out')
        assert window.property_tool.fukui_folder() is None
    finally:
        window.preferences.setValue('multiwfn_program', old)
        window.sibling_molden = None
        window.result_properties = None
        window.output_path = None


def test_cda_queue_and_window(window, app, tmp_path, monkeypatch):
    # the task «Донорно-акцепторная связь CDA» of Sextant (ORCA) — fragment 1 from the atoms
    # selected in Compass, a queue of the complex (fragment 1 first) and the two fragments; then, for the result of the
    # complex, «Связи» → «Донорно-акцепторная связь (CDA)…»: a fake Multiwfn gives the recorded CDA of H3N→BH3 (Multiwfn
    # 2026.7.15, ORCA B3LYP/def2-SVP), the window tells d, b, r, the table goes into «Анализ» of the queue
    import gzip

    from PySide6.QtWidgets import QMenu

    from azimuth.core import CDA_TASK
    from modules.sextant import batch as batches
    from modules.spectrum.readers.orbital_files import read_orbitals
    from modules.spectrum.readers.orca_properties import Properties

    data = Path(__file__).parents[1] / 'data' / 'multiwfn'
    moldens = {part: gzip.decompress((data / f'cda_nh3bh3_{part}.molden.gz').read_bytes()).decode('utf-8')
               for part in ('complex', 'frag1', 'frag2')}
    complex_ = read_orbitals(moldens['complex']).molecule  # N H H H B H H H
    started = []
    monkeypatch.setattr(window.batch_tool, '_run_batch', lambda queue: started.append(queue) or queue)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    show_model(window, app)
    window.dirty = False
    # the acceptor written first (B H H H N H H H): the queue puts fragment 1 (NH3) first in the complex
    order = [4, 5, 6, 7, 0, 1, 2, 3]
    window.load_molecule(Molecule('H3NBH3', tuple(complex_.atoms[k] for k in order)))
    window.navigate(1)
    app.processEvents()
    window.program.setCurrentIndex(window.program.findData('psi4'))
    assert window.task.findText(CDA_TASK) < 0  # Psi4: not offered (the orbitals of ORCA for Multiwfn)
    window.program.setCurrentIndex(window.program.findData('orca'))
    window.task.setCurrentIndex(window.task.findText(CDA_TASK))
    window.task_chosen()
    assert window.cda_atoms.isVisibleTo(window) and window.cda_pick.isVisibleTo(window)
    assert 'укажите атомы фрагмента 1' in window.task_note.text()
    window.viewer.selected = [4, 5, 6, 7]
    assert window.cda_from_selection() == 'N5–H8' and window.cda_atoms.text() == 'N5–H8'  # with the elements
    assert 'фрагмент 1 — H3N' in window.task_note.text() and 'фрагмент 2 — BH3' in window.task_note.text()
    queue = window.run_tool.run_calculation()
    assert queue is started[0] and queue.purpose == 'cda' and queue.calc.task == 'Энергия'
    assert [(i.molecule.formula, i.charge, i.multiplicity) for i in queue.items] == [
        ('BH6N', 0, 1), ('H3N', 0, 1), ('BH3', 0, 1)]
    assert [a.symbol for a in queue.items[0].molecule.atoms] == ['N', 'H', 'H', 'H', 'B', 'H', 'H', 'H']
    assert batches.Batch.load(queue.folder).extra == {'fragments': [[4, 5, 6, 7], [0, 1, 2, 3]],
                                                      'order': [4, 5, 6, 7, 0, 1, 2, 3]}
    window.task.setCurrentIndex(window.task.findText('Энергия'))
    # the queue done: three job folders with their outputs and Molden files
    for k, (part, item) in enumerate(zip(('complex', 'frag1', 'frag2'), queue.items)):
        job = queue.folder / f'job{k}'
        job.mkdir()
        item.output, item.state = str(job / f'{part}.out'), 'done'
        (job / f'{part}.out').write_text('ORCA', encoding='utf-8')
        (job / f'{part}.molden.input').write_text(moldens[part], encoding='utf-8')
    queue.save()
    fake = fake_program(tmp_path / 'bin', f'''
assert args[0] == 'complex.molden' and answers(4) == '16 2 frag1.molden frag2.molden', (args, lines)
cat({q(data / 'cda_nh3bh3_menu.txt')})
''')
    old = window.preferences.value('multiwfn_program', '')
    window.preferences.setValue('multiwfn_program', str(fake))
    window.result_properties, window.result_source = Properties(geometry=complex_), 'complex.out'
    window.output_path = queue.items[0].output
    window.sibling_molden, window.sibling_gbw = Path(queue.items[0].output).with_name('complex.molden.input'), None
    try:
        menu = QMenu()
        window.property_tool.fill_properties_menu(menu, 'bonds')
        assert {a.text(): a for a in leaf_actions(menu)}['Донорно-акцепторная связь (CDA)…'].isEnabled()
        dialog = window.property_tool.show_cda(window.property_tool.cda_folder())
        assert dialog.result['sum']['d'] == 0.268420 and dialog.formulas == ('H3N', 'BH3')
        assert '0.268' in dialog.summary.text() and 'почти чистое донирование' in dialog.summary.text()
        assert dialog.table.rowCount() == 10 and dialog.chosen() == 7  # the B–N σ orbital chosen first
        assert dialog.orbital_button.isVisibleTo(dialog)
        tables = queue.folder / 'Анализ'
        assert (tables / 'cda_orbitals.csv').is_file()
        assert any(p.name.endswith('_multiwfn_cda.txt') for p in (queue.folder / 'job0' / 'Анализ').iterdir())
        dialog.close()
        window.output_path = str(tmp_path / 'other.out')
        assert window.property_tool.cda_folder() is None
    finally:
        window.preferences.setValue('multiwfn_program', old)
        window.sibling_molden = None
        window.result_properties = None
        window.output_path = None
        window.cda_atoms.clear()


def test_binding_queue_is_chosen_and_its_inputs_carry_tasks_and_ghosts(window, app, tmp_path):
    # «Комплексы с ионом» in the choice of the queue; the ion is a single point, BSSE marks ghost atoms
    from modules.sextant import batch, binding
    from modules.sextant.batch_actions import BatchDialog
    from tests.sextant.test_binding import formate

    dialog = BatchDialog(window, 'Структуры: 2', [('a', None), ('b', None)], None, {'orca': True}, flat=[1])
    try:
        assert dialog.binding() is None
        dialog.binding_box.setChecked(True)
        dialog.ion.setCurrentIndex(dialog.ion.findData('Cs'))
        dialog.bsse.setChecked(True)
        assert dialog.binding() == {'ion': 'Cs', 'charge': 1, 'bsse': True}
        assert '1' in dialog.flat_note.text()
    finally:
        dialog.close()
    items, extra = binding.plan([('formate', formate(), -1, 1, {}, ())], 'Cs', bsse=True)
    queue = batch.Batch('orca', replace(window.calculation(), task='Оптимизация'), items, tmp_path, purpose='binding',
                        extra=extra)
    calc, text = window.batch_tool.batch_item_input(queue, items[0])
    assert calc.task == 'Энергия' and text is None and calc.charge == 1
    items[1].state, items[1].geometry, items[1].energy = 'done', formate(), -189.0
    window.batch_tool.batch_item_input(queue, items[2])  # the complex is put on the optimized ligand
    items[2].state, items[2].geometry, items[2].energy = 'done', items[2].molecule, -209.0
    added = binding.follow_ups(queue, items[2])
    calc, text = window.batch_tool.batch_item_input(queue, added[1])
    assert calc.task == 'Энергия' and 'Cs : ' in text and '* xyz -1 1' in text


def test_queue_searches_the_best_conformer_first_when_settings_ask(window, app, tmp_path, monkeypatch):
    # «Настройки → Расчёты» — the switch and the method; each structure of a new queue gets its lowest
    # conformer (here the turns of butane with a fake xtb) before its calculation, and the queue keeps the choice
    import time

    from azimuth import defaults
    from modules.sextant.batch_conformers import METHODS
    from tests.fake_programs import fake_program
    from tests.compass.test_batch_conformers import FAKE_XTB, butane

    fake = fake_program(tmp_path / 'bin', FAKE_XTB, name='xtb')
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(fake) if kind == 'xtb' else None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    program = window.program.currentData()  # the choice of xtb below must not reach the next tests
    dialog = window.show_settings('jobs')
    try:
        assert not dialog.conformer_switch.isChecked() and not dialog.conformer_method.isEnabled()
        assert dialog.conformer_method.count() == len(METHODS)
        # the row looks off while the search is off: a grey box and a grey label (the owner, 2026-12-13)
        method_label = dialog.conformer_method_label
        assert method_label is not None and not method_label.isEnabled()
        off = dialog.conformer_method.grab().toImage()
        off_ground = off.pixelColor(off.width() // 2, 3)
        dialog.conformer_switch.setChecked(True)
        assert method_label.isEnabled()
        on = dialog.conformer_method.grab().toImage()
        assert on.pixelColor(on.width() // 2, 3) != off_ground
        dialog.conformer_method.setCurrentIndex(dialog.conformer_method.findData('scan'))
        assert defaults.get('batch_conformers') and defaults.get('batch_conformer_method') == 'scan'
        dialog.close()
        window.confirm_replace = lambda: True
        for name in ('A', 'B'):  # a set is a project
            (tmp_path / f'{name}.xyz').write_text(butane().xyz(), encoding='utf-8')
        window.open_files_project([tmp_path / 'A.xyz', tmp_path / 'B.xyz'])
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('xtb'))
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        queue = window.batch_tool.start_batch([0, 1], 'local')
        assert queue.extra['conformers'] == {'method': 'scan'}
        end = time.monotonic() + 90
        while not queue.done() and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.05)
        assert queue.done() and [i.state for i in queue.items] == ['done', 'done']
        assert all('перебор поворотов' in i.props['conformer'] for i in queue.items)
        assert (queue.folder / 'conformers' / '01').is_dir()
    finally:
        defaults.put('batch_conformers', False, window.preferences)
        defaults.put('batch_conformer_method', 'auto', window.preferences)
        window.program.setCurrentIndex(max(0, window.program.findData(program)))


def test_the_next_calculation_of_a_queue_does_not_bring_the_window_up(window, app, tmp_path, monkeypatch):
    # away from Sextant the window of
    # the calculation stays hidden behind the hourglass while the queue goes on; back in Sextant the card follows it
    import time
    from dataclasses import replace as _replace

    from tests.fake_programs import fake_program

    data = Path(__file__).parents[1] / 'data' / 'xtb' / 'dvb_sp'
    water = window.coordinate_tool.table_molecule()
    # a fake xtb that starts on Windows too (a .cmd next to the script; a file with #! does not start there — the first
    # run on Windows)
    fake = fake_program(tmp_path / 'bin', f'import sys, time\ntime.sleep(0.3)\n'
                        f'sys.stdout.write(open({str(data / "dvb_sp.out")!r}).read())', name='xtb')
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(fake) if kind == 'xtb' else None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    saved = window.preferences.value('sextant_program')
    try:
        window.navigate(0)
        window.trajectory_tool.load_conformers([(_replace(water, atoms=tuple(_replace(a, x=a.x + k) for a in water.atoms)), -26.4 + k,
                                 0.0, 0.3) for k in range(3)], 'CREST')
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('xtb'))
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        window.input_tool.refresh_input()
        window.batch_tool.set_batch_plan([0, 1, 2])
        queue = window.run_tool.run_calculation()
        assert queue is not None and queue.items[0].state == 'running'
        window.navigate(0)
        jw = window.job_window
        jw.park()  # away from Sextant, the window hidden («Скрыть»; offscreen the main window is never «shown», so
        app.processEvents()  # job_follow does not take the card out of it by itself)
        assert not jw.isVisible() and jw.parked
        seen = set()
        end = time.monotonic() + 60
        while window.batch is not None:
            assert time.monotonic() < end, 'the queue did not finish'
            window.run_tool.poll_job()
            app.processEvents()
            seen.add(jw.isVisible())
            time.sleep(0.05)
        assert seen == {False} and [item.state for item in queue.items] == ['done'] * 3
    finally:
        from modules.sextant.batch_actions import OPEN_KEY

        window.preferences.remove(OPEN_KEY)
        window.program.setCurrentIndex(0)
        if saved is None:
            window.preferences.remove('sextant_program')
        else:
            window.preferences.setValue('sextant_program', saved)


def test_the_list_of_a_long_queue_stays_inside_the_card(window, app):
    # the list of 40
    # structures scrolls inside the card, its bottom never below it; the one that runs (after names wrapped onto two
    # lines) is brought into sight
    from types import SimpleNamespace

    states = ['done'] * 30 + ['running'] + ['waiting'] * 9
    items = [SimpleNamespace(name=f'molecule_{k:02d}' + ('_with_a_very_long_name_that_wraps' * (k % 3 == 0)),
                             state=state, energy=None if state != 'done' else -76.4, note='')
             for k, state in enumerate(states)]
    counts = {s: states.count(s) for s in set(states)}
    counts.setdefault('failed', 0)
    queue = SimpleNamespace(items=items, counts=lambda: counts, done=lambda: False)
    jw = window.job_window
    jw.undock()
    jw.begin('Очередь 31 из 40: molecule_30 · xTB', 'Энергия')
    for k in range(6):
        jw.add_stage(f's{k}', f'Стадия {k}')
    jw.show_batch(queue)
    jw.show()
    jw.resize(560, 420)
    for _ in range(5):
        app.processEvents()
    scroll = jw.queue_scroll
    bottom = scroll.mapTo(jw.frame, scroll.rect().bottomLeft()).y()
    assert bottom <= jw.frame.height() and scroll.height() >= 3 * jw.queue.fontMetrics().lineSpacing()
    middle = jw.queue_line_middle(30)
    shown = scroll.verticalScrollBar().value()
    assert shown <= middle <= shown + scroll.viewport().height()
    jw.hide()


def test_a_short_queue_over_leaves_the_status_unscrolled(window, app):
    # 0.368.1, the owner: «после расчета вроде много места еще, а все равно какая-то прокрутка» — the list of 3 lines
    # took the height by its stretch and the status of the end scrolled in two lines
    from types import SimpleNamespace

    items = [SimpleNamespace(name=name, state='done', energy=-154.8, note='') for name in ('этанол', 'C2H6O · 1',
                                                                                          'C2H6O · 2')]
    counts = {'done': 3, 'failed': 0}
    queue = SimpleNamespace(items=items, counts=lambda: counts, done=lambda: True)
    jw = window.job_window
    jw.undock()
    jw.begin('Очередь 3 из 3: C2H6O · 2 · ORCA', 'Оптимизация + частоты · B3LYP/def2-SVP')
    jw.show_batch(queue)
    jw.status.setText('Очередь закончена: готово 3, с ошибкой 0, остановлено 0. Результаты — в молекулах проекта: '
                      '«Перейти в Компас». Таблица: batch_energies.csv')
    jw.show()
    jw.resize(1100, 640)
    for _ in range(8):
        app.processEvents()
    assert not jw.info_scroll.verticalScrollBar().isVisible()
    assert not jw.queue_scroll.verticalScrollBar().isVisible()
    assert jw.status.height() >= 2 * jw.status.fontMetrics().lineSpacing() - 2
    jw.hide()


def test_a_conformer_search_reports_in_the_window_of_its_place(window):
    # the timer of a search wrote into the window of the place chosen now
    import time
    from types import SimpleNamespace

    window.navigate(1)
    window.run_tool.set_where('local')
    local = window.job_window
    window.run_tool.set_where('server')
    there = window.job_window
    assert local is not there
    before = there.status.text()
    queue = SimpleNamespace(place='local')
    stage = SimpleNamespace(done=False, started=time.monotonic(), step=(2, 5))
    window.batch_tool._conformer_tick(queue, None, stage, None, 'Поиск')  # «Где считать» is the server now
    assert local.status.text().startswith('Поиск · 2 из 5') and there.status.text() == before
    assert window.job_place() == 'server'  # the choice of the user is left as it is
    window.run_tool.set_where('local')


def test_the_doctor_repeats_a_failed_calculation_with_its_remedy(window, app, tmp_path, monkeypatch):
    # a calculation whose SCF did not converge — the window of the calculation offers «Повторить с трудной
    # сходимостью SCF»; one press puts SlowConv into the settings and starts the calculation again (the second run of
    # the fake ORCA, which sees SlowConv in its input, ends normally); the button is offered once
    import time

    real = Path(__file__).parents[1] / 'data' / 'orca601' / 'h2o_energy.out'  # a whole output for the run that works
    orca = tmp_path / 'orca_6' / 'orca'
    orca.parent.mkdir()
    orca = program_script(orca, 'import sys\n'
                          'if "slowconv" in open(sys.argv[1], encoding="utf-8").read().lower():\n'
                          f'    sys.stdout.write(open({str(real)!r}, encoding="utf-8", errors="replace").read())\n'
                          '    sys.exit(0)\n'
                          'print("  SCF NOT CONVERGED AFTER 125 CYCLES")\nsys.exit(1)\n')
    (orca.parent / 'orca_scf').write_text('')
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(orca) if kind == 'orca' else None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    saved = window.preferences.value('sextant_program')

    def finished():
        end = time.monotonic() + 15
        while window.run_tool.poll_job() is None:
            assert time.monotonic() < end, 'the fake orca did not finish'
            app.processEvents()
            time.sleep(0.05)

    try:
        show_model(window, app)
        window.navigate(1)
        app.processEvents()
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.cores.setValue(1)
        window.task.setCurrentIndex(max(0, window.task.findData('Энергия')))
        assert window.calculation().slow_conv == ''
        first = window.run_tool.run_calculation()
        assert first is not None
        finished()
        panel = window.job_window
        assert first.code == 1 and 'SCF' in panel.problem.text()
        assert panel.remedy_button.text() == 'Повторить с трудной сходимостью SCF' and not panel.remedy_button.isHidden()
        # Act: one press
        panel.remedy_button.click()
        app.processEvents()
        second = window.job
        assert second is not None and second is not first and window.calculation().slow_conv == 'SlowConv'
        assert 'slowconv' in second.spec.output.with_suffix('.inp').read_text().lower()
        assert first.spec.output.is_file()  # the calculation before stays with its files
        finished()
        assert second.code == 0 and panel.remedy_button.isHidden()  # it ended normally: nothing to offer
        window.job_window.hide()
    finally:
        window.slow_conv.setCurrentIndex(0)
        window.program.setCurrentIndex(0)
        if saved is None:
            window.preferences.remove('sextant_program')
        else:
            window.preferences.setValue('sextant_program', saved)
        window.dirty = False


def test_a_chain_of_calculations_runs_its_steps_on_the_geometry_before(window, app, tmp_path, monkeypatch):
    # 2026-11-21 («Расчёт → Цепочка расчётов»): an optimization with frequencies, then the energy with a larger basis
    # at the geometry it gave — one queue; the second step takes the final geometry of the first (the fake ORCA prints
    # the optimization of divinylbenzene, so the water of the tab becomes C10H10 there), its basis the larger one
    import time

    from modules.sextant import chain

    data = Path(__file__).parents[1] / 'data' / 'orca_cclib' / 'dvb_gopt_orca6.0.out'
    orca = tmp_path / 'orca_6' / 'orca'
    orca.parent.mkdir()
    orca = program_script(orca, f'import sys\nsys.stdout.write(open({str(data)!r}, encoding="utf-8").read())\n')
    (orca.parent / 'orca_scf').write_text('')
    monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(orca) if kind == 'orca' else None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    saved = window.preferences.value('sextant_program')
    try:
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.cores.setValue(1)
        basis = window.calculation().basis
        # a file edited by hand does not go into the chain — asked first;
        # «Отмена» starts nothing, «Запустить по настройкам» starts the steps made by the settings
        from PySide6.QtWidgets import QMessageBox

        asked = []
        reply = [QMessageBox.StandardButton.Cancel]
        monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: asked.append(a[2]) or reply[0])
        monkeypatch.setattr(window.input_tool, 'edited_input', lambda: '! my own line')
        assert window.batch_tool.start_chain('big', 'local') is None and 'шаги цепочки' in asked[-1]
        reply[0] = QMessageBox.StandardButton.Yes
        queue = window.batch_tool.start_chain('big', 'local')
        monkeypatch.undo()
        monkeypatch.setattr(window.run_tool, 'configured_program', lambda kind: str(orca) if kind == 'orca' else None)
        monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
        assert queue is not None and queue.purpose == 'chain'
        assert [i.props['task'] for i in queue.items] == ['Оптимизация + частоты', 'Энергия']
        end = time.monotonic() + 90
        while not queue.done() and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.05)
        assert [i.state for i in queue.items] == ['done', 'done']
        assert queue.items[0].geometry is not None and queue.items[1].molecule.formula == 'C10H10'
        calc, _ = window.batch_tool.batch_item_input(queue, queue.items[1])
        assert calc.task == 'Энергия' and calc.basis == chain.larger_basis(basis)
        while 'Цепочка закончена' not in window.run_status.text() and time.monotonic() < end:  # the end comes 0.3 s
            app.processEvents()  # after the last step (batch_job_finished → start_next_batch_item → batch_complete)
            time.sleep(0.05)
        assert 'Цепочка закончена' in window.run_status.text()
    finally:
        if saved is not None:
            window.preferences.setValue('sextant_program', saved)


def test_a_chain_chosen_in_the_list_of_tasks(window, app, monkeypatch):
    # a chain in «Задача» shows its steps under it; the first is the form's, the second has its own method and basis
    # (following the form until chosen by hand); «Запустить расчёт» starts the chain with them
    from modules.sextant.chain_steps import CHAIN_ROLE

    saved = window.preferences.value('sextant_program')
    started = []
    monkeypatch.setattr(window.batch_tool, '_run_batch', lambda queue: started.append(queue) or queue)
    try:
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('orca'))
        app.processEvents()
        assert not window.main_form.isRowVisible(window.chain_steps)
        window.task.setCurrentIndex(window.task.findData('uv', CHAIN_ROLE))
        assert window.calculation().task == 'Оптимизация + частоты'  # the form and the input: of the first step
        assert window.main_form.isRowVisible(window.chain_steps) and len(window.chain_steps.rows) == 2
        rows = window.chain_steps.table()
        assert rows[1][0] == 'Спектр UV-Vis (TD-DFT)' and rows[1][1:] == rows[0][1:]  # follows the form
        window.basis.setCurrentIndex(window.basis.findData('def2-TZVP'))
        assert window.chain_steps.table()[1][2] == 'def2-TZVP'
        method = window.chain_steps.rows[1][1]
        method.setCurrentIndex(method.findData('CAM-B3LYP'))
        method.activated.emit(method.currentIndex())  # chosen by hand: it stays
        window.basis.setCurrentIndex(window.basis.findData('def2-SVP'))
        assert window.chain_steps.table()[1][1:] == ('CAM-B3LYP', 'def2-SVP')
        queue = window.run_tool.run_calculation()
        assert started and queue is started[-1] and queue.purpose == 'chain'
        assert queue.items[1].props['calc'] == {'method': 'CAM-B3LYP'} and 'CAM-B3LYP/def2-SVP' in queue.items[1].name
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        assert not window.main_form.isRowVisible(window.chain_steps)
    finally:
        window.task.setCurrentIndex(window.task.findText('Оптимизация + частоты'))
        if saved is not None:
            window.preferences.setValue('sextant_program', saved)


def test_the_chains_of_the_task_list_are_after_a_thin_line(window, app):
    # the owner, 2026-11-29: «в задаче цепочка пустым местом отделена — нужно линией тонкой»; the list keeps the line
    # when the theme gives it a new view (app_theme.style_combo)
    from PySide6.QtCore import Qt

    window.navigate(1)
    window.program.setCurrentIndex(window.program.findData('xtb'))
    model = window.task.model()
    separators = [r for r in range(model.rowCount())
                  if model.index(r, 0).data(Qt.ItemDataRole.AccessibleDescriptionRole) == 'separator']
    assert separators and window.task.property('thinSeparators')
    window.task.setProperty('quail_list', False)
    window.style_combo(window.task)
    assert window.task.view().itemDelegate().objectName() == 'thinSeparators'
    window.program.setCurrentIndex(0)
