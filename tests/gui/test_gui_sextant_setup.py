"""Window tests — Sextant: the setup, the cards and the buttons of the page — sizes, rows, what fits (from
test_gui_sextant.py)."""

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers


def test_sextant_page_keeps_less_text(window, app):
    # no note on the calculation programs, no memory line in the card of the molecule; what the lines of the
    # input mean is behind «?» next to its title (a popup), for every program
    window.navigate(1)
    window.program.setCurrentIndex(window.program.findData('orca'))
    assert not hasattr(window, 'programs_note')
    assert 'Электронов' in window.state_info.text() and 'Память' not in window.state_info.text()
    # the card says how big the calculation is (the atoms, the basis functions, method/basis and the task)
    assert 'базисных функций' in window.state_info.text() and 'Атомов: ' in window.state_info.text()
    assert window.preview_notice.isHidden() and '%pal' in window.input_help_button.toolTip()
    assert window.input_help_button.text() == '?' and '%maxcore' in window.show_input_help()
    window.program.setCurrentIndex(window.program.findData('psi4'))
    assert 'memory' in window.input_help_button.toolTip() and 'Память' not in window.state_info.text()
    window.program.setCurrentIndex(window.program.findData('orca'))


def test_sextant_families_state_advice_and_advanced_settings(window, app, monkeypatch):
    # the method and the basis are chosen through families (a menu of families with submenus); charge and
    # multiplicity follow the structure until changed by hand (then a remark); the advice is applied with a
    # button; the advanced settings reach the input file; the computer's resources are advised
    from modules.sextant import advice as adv
    from azimuth.core import Atom, Calculation, Molecule

    saved = window.preferences.value('sextant_program')
    try:
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('orca'))
        menu = window.method_picker.open_menu()
        families = [a for a in menu.actions() if a.menu() is not None]
        assert families and all(a.menu().actions() for a in families)  # every family opens its methods
        hybrid = next(a.menu() for a in families if 'гибрид' in a.text() and 'двойн' not in a.text())
        next(a for a in hybrid.actions() if a.text() == 'PBE0').trigger()
        assert window.method.currentData() == 'PBE0' and window.method_picker.text() == 'PBE0'
        menu.close()
        window.basis.setCurrentIndex(window.basis.findData('def2-TZVP'))
        assert window.basis_picker.text() == 'def2-TZVP'
        window.method.setEnabled(False)
        assert not window.method_picker.isEnabled()
        window.method.setEnabled(True)

        nh4 = Molecule('nh4', (Atom('N', 0, 0, 0), Atom('H', 0.63, 0.63, 0.63), Atom('H', -0.63, -0.63, 0.63),
                               Atom('H', -0.63, 0.63, -0.63), Atom('H', 0.63, -0.63, -0.63)))
        window.load_molecule(nh4)
        window.input_tool.refresh_input()
        assert (window.charge.value(), window.spin.value()) == (1, 1) and window.state_note.isHidden()
        window.charge.setValue(0)
        window.spin.setValue(2)
        assert not window.state_note.isHidden() and 'заряд 1' in window.state_note.text()
        window.load_molecule(read_xyz(EXAMPLES['Вода · H₂O']))
        window.input_tool.refresh_input()
        assert (window.charge.value(), window.spin.value()) == (0, 1)  # another composition: the structure again

        window.task.setCurrentIndex(window.task.findText('Оптимизация + частоты'))
        found = window.current_advice()
        assert (found.method, found.basis) == ('B3LYP', 'def2-SVP')
        assert 'B3LYP' in window.method_picker.toolTip() and 'def2-SVP' in window.basis_picker.toolTip()
        menu = window.method_picker.open_menu()
        first = menu.actions()[0]
        assert not first.icon().isNull() and 'B3LYP' in first.text()  # the gold star is its icon
        first.trigger()  # the method and its dispersion
        menu.close()
        menu = window.basis_picker.open_menu()
        menu.actions()[0].trigger()
        menu.close()
        calc = window.calculation()
        assert (calc.method, calc.basis, calc.dispersion) == ('B3LYP', 'def2-SVP', 'D3BJ')
        dialog = window.show_options()
        # sections on the left, one page on the right, the window of one size whatever is shown; the processes
        # and the memory are in the form, not in the dialog
        names = [name for name, page in dialog.groups]
        assert names[0] == 'Электронное состояние' and 'Релятивистские поправки' in names
        # the settings of optimization, frequencies and TD-DFT are under the task in the form, not here
        assert 'Возбуждённые состояния (TD-DFT)' not in names and 'Оптимизация и частоты' not in names
        assert not dialog.isAncestorOf(window.cores) and not dialog.isAncestorOf(window.ts)
        size = dialog.size()
        assert dialog.open_group('SCF и интегрирование') is not None and dialog.current_section() == 'SCF и интегрирование'
        app.processEvents()
        assert window.grid.isVisibleTo(dialog) and dialog.size() == size
        dialog.open_group('Релятивистские поправки')
        assert window.relativistic.isVisibleTo(dialog) and not window.grid.isVisibleTo(dialog) and dialog.size() == size
        window.relativistic.setCurrentIndex(window.relativistic.findData('DKH'))
        assert ' DKH' in window.preview.toPlainText().splitlines()[1] and 'DKH2' in window.options_summary.text()
        # the fields of the dialog show their values in the middle; a switch takes the whole width
        assert window.max_cycles.alignment() & Qt.AlignmentFlag.AlignHCenter
        assert window.scf_level.width() <= dialog.pages.width()
        window.relativistic.setCurrentIndex(0)
        dialog.close()

        window.ts.setChecked(True)
        window.opt_conv.setCurrentIndex(window.opt_conv.findData('tight'))
        window.max_cycles.setValue(77)
        window.orbitals.setChecked(True)
        text = window.preview.toPlainText()
        assert 'OptTS' in text and 'TightOpt' in text and 'MaxIter 77' in text and 'Print[P_MOs] 1' in text
        assert 'изменено настроек: 4' in window.options_summary.text() and not hasattr(window, 'extra')
        window.apply_calculation_options(Calculation())
        assert window.advanced_count() == 0 and 'OptTS' not in window.preview.toPlainText()

        monkeypatch.setattr(adv, 'machine', lambda: adv.Machine(16, 8, 16384))
        assert window.apply_machine() == (7, 1400) and window.cores.value() == 7 and window.memory.value() == 1400
        assert '8 ядер' in window.cores.toolTip() and '1400 МБ' in window.memory.toolTip()
    finally:
        window.program.setCurrentIndex(0)
        if saved is None:
            window.preferences.remove('sextant_program')
        else:
            window.preferences.setValue('sextant_program', saved)


def test_sextant_molecule_card(window, app):
    # Sextant shows the molecule to be calculated (small, turned by the mouse), its formula and a rough time;
    # the input file can take the whole column
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    show_model(window, app)
    window.navigate(1)
    app.processEvents()
    assert window.calc_thumb.molecule is not None and window.calc_thumb.molecule.atoms
    assert window.calc_formula.text() and window.time_estimate.text().startswith('Примерное время')
    # «К молекуле в Компасе» next to «Что считаем»; charge and multiplicity in «Дополнительные настройки…»
    assert window.calc_card.isAncestorOf(window.to_compass_button)
    assert window.options_dialog.isAncestorOf(window.charge) and window.options_dialog.isAncestorOf(window.spin)
    assert 'заряд ' not in window.options_summary.text() and 'Заряд: 0' in window.state_info.text()
    # the tabs above all the sections are those of the projects; Sextant has no row of its own
    assert not hasattr(window, 'sextant_tab_row') and not window.project_tabs.isHidden()
    yaw = window.calc_thumb.yaw
    QTest.mousePress(window.calc_thumb, Qt.MouseButton.LeftButton, pos=QPoint(40, 40))
    QTest.mouseMove(window.calc_thumb, QPoint(90, 50))
    QTest.mouseRelease(window.calc_thumb, Qt.MouseButton.LeftButton, pos=QPoint(90, 50))
    assert window.calc_thumb.yaw != yaw
    assert window.calc_quill.isHidden() and not window.calc_thumb.isHidden()
    window.new_document()  # no atoms — Quill with the magnifier next to «Атомов пока нет»
    window.update_calc_card()
    assert window.calc_formula.text() == 'Атомов пока нет'
    assert not window.calc_quill.isHidden() and window.calc_thumb.isHidden()
    window.expand_input_button.click()
    assert window.calc_card.isHidden()
    window.expand_input_button.click()
    assert not window.calc_card.isHidden()
    window.navigate(0)


def test_descriptor_window_fits_a_constant(window, app, tmp_path):
    # the data items of an SDF set go with its structures; the window fits a descriptor against a constant
    from modules.sextant import batch
    from modules.sextant.descriptor_view import DescriptorWindow
    from tests.sextant.test_descriptors import SDF, crown

    show_model(window, app)
    window.confirm_replace = lambda: True
    window.opening_tool.hydrogens_on_open = lambda: False
    sdf = tmp_path / 'set.sdf'
    sdf.write_text(SDF.replace('  1  0  0', '  1  0  0'), encoding='utf-8')
    window.opening_tool.open_path(str(sdf))
    document = window.document()
    molecule = window.batch_tool.structure_rows()[1][0]
    assert window.batch_tool.structure_record(document, molecule)[0]['logK_Cs_z=1.0_T=25_I=0.1'] == '1,25'
    items = [batch.BatchItem(f'L{k}', crown(2.9 + 0.1 * k), 1, 1, state='done', energy=-100.0 - 0.01 * k,
                             props={'logK': str(1.0 + 0.5 * k)}) for k in range(4)]
    queue = batch.Batch('orca', window.calculation(), items, tmp_path / 'queue')
    queue.folder.mkdir()
    dialog = DescriptorWindow(window, queue)
    try:
        assert dialog.y_box.currentData() == 'logK'
        result = dialog.choose('E, Eh', 'logK')
        assert result.n == 4 and result.r2 == pytest.approx(1.0)
        written = dialog.save()
        assert {p.name for p in written} == {'descriptors_table.csv', 'descriptors_fit.csv'}
        assert dialog.save_picture(tmp_path / 'fit.png').is_file()
    finally:
        dialog.close()


def test_combo_rows_have_their_height_and_a_picker_closes_on_a_second_press(window, app, monkeypatch):
    # the items of «Программа» and «Растворитель» do not overlap; a second press of the method button closes its menu
    from azimuth.ui import ROW_HEIGHT

    window.navigate(1)
    app.processEvents()
    from PySide6.QtCore import Qt

    for combo in (window.program, window.task, window.solvent):
        window.style_combo(combo)
        view = combo.view()
        rows = [k for k in range(combo.count())  # a separator is a thin line of 9 px (the chains of «Задача»)
                if combo.model().index(k, 0).data(Qt.ItemDataRole.AccessibleDescriptionRole) != 'separator']
        assert all(view.sizeHintForRow(k) >= ROW_HEIGHT for k in rows)
        assert all(view.sizeHintForRow(k) >= view.fontMetrics().height() + 12 for k in rows)
    picker = window.method_picker
    monkeypatch.setattr(picker, 'underMouse', lambda: True)
    menu = picker.open_menu()
    assert menu is not None
    menu.hide()  # the press on the button closed it …
    assert picker.open_menu() is None  # … and the same press reaching the button does not open it again
    again = picker.open_menu()  # a press of its own opens it
    assert again is not None
    again.hide()


def test_the_installation_is_shown_not_the_idle_card(window, app, tmp_path, monkeypatch):
    # the window of the calculation shows the installation — its title — while it runs and after it, not the line of an
    # empty window
    import sys

    from modules.sextant import install_tools

    monkeypatch.setattr(install_tools, 'default_root', lambda: tmp_path)
    fake = tmp_path / 'fake_install.py'
    fake.write_text('print("[tools] done")\n', encoding='utf-8')
    window.navigate(1)
    app.processEvents()
    import modules.sextant.install_actions as ia

    real_job = ia.runner.Job

    class Quick(real_job):
        def __init__(self, spec):
            spec = ia.runner.JobSpec(spec.kind, spec.folder, (sys.executable, str(fake)), spec.output, spec.env, spec.stdout)
            super().__init__(spec)

    monkeypatch.setattr(ia.runner, 'Job', Quick)
    job = window.install_tool.start_install(('xtb',))
    assert job is not None
    assert 'Расчёта ещё не было' not in window.job_window.status.text()
    assert window.job_window.heading.text() == 'Установка программ для расчёта'
    import time

    deadline = time.monotonic() + 10
    while window.install_job is not None and time.monotonic() < deadline:
        time.sleep(0.05)
        window.install_tool.poll_install()
    window.show_job_window()  # opened again after it: still the installation
    assert 'Расчёта ещё не было' not in window.job_window.status.text()
    # «Вывод программы» after it shows its log (it answered «Вывода ещё нет» after a failed one, Windows 2026-11-24)
    assert window.install_tool.last is job
    shown = window.run_tool.open_output()
    assert shown is not None and any(str(p).endswith('install.log') for p in shown.paths)
    shown.timer.stop()
    shown.close()


def test_a_row_of_buttons_goes_on_to_the_next_row(app):
    # the five buttons of the crystal page after a CP2K run were one row
    # wider than the card, and the column of the settings was pressed narrow — azimuth.ui.flow_layout wraps them
    from PySide6.QtWidgets import QPushButton, QWidget

    from azimuth.ui import flow_layout

    holder = QWidget()
    flow = flow_layout(8)
    holder.setLayout(flow)
    buttons = [QPushButton('Кнопка с длинной надписью номер %d' % k) for k in range(5)]
    for b in buttons:
        flow.addWidget(b)
    widest = max(b.sizeHint().width() for b in buttons)
    one_row = buttons[0].sizeHint().height()
    assert flow.minimumSize().width() < 2 * widest  # no longer the sum of the five
    assert flow.heightForWidth(10 * widest) == one_row
    assert flow.heightForWidth(widest + 10) == 5 * one_row + 4 * 8
    buttons[4].hide()  # a hidden button takes no place
    assert flow.heightForWidth(widest + 10) == 4 * one_row + 3 * 8


def test_a_separator_of_a_list_is_a_thin_line(app):
    from PySide6.QtWidgets import QComboBox, QStyleOptionViewItem

    from azimuth.ui import thin_separators

    combo = QComboBox()
    combo.addItem('ORCA', 'orca')
    combo.insertSeparator(1)
    combo.addItem('Quantum ESPRESSO', 'qe')
    delegate = thin_separators(combo)
    assert thin_separators(combo) is delegate  # once
    model = combo.model()
    option = QStyleOptionViewItem()
    assert delegate.sizeHint(option, model.index(1, 0)).height() == 9
    assert delegate.sizeHint(option, model.index(0, 0)).height() > 9


def test_one_blue_button_and_the_gold_of_the_next_step(window, app):
    # one blue main action on a card or a window, «Закрыть» white, a switch that is on light blue, the gold frame of the
    # next step
    import azimuth.app as styles
    from modules.sextant.job_window import gold_star

    card = window.job_window
    card.show_results(compass=True, spectrum=True)
    assert card.spectrum_button.objectName() == 'primary' and card.spectrum_button.property('next')
    assert card.compass_button.objectName() == '' and not card.compass_button.property('next')
    card.show_results(compass=True, spectrum=False)
    assert card.compass_button.objectName() == 'primary' and card.compass_button.property('next')
    assert 'QPushButton#primary[next="true"] {border: 2px solid #e2bf78;}' in styles.STYLE  # lighter still
    assert 'QPushButton:checked, QPushButton[on="true"] {background: #e4ecf8;' in styles.STYLE
    assert not gold_star().isNull()


def test_the_buttons_of_the_result_are_named_by_the_section_shown(window, app):
    card = window.job_window
    card.show_results(compass=True, spectrum=True)
    words = {}
    for index in (0, 1, 2):
        window.stack.setCurrentIndex(index)
        words[index] = (card.compass_button.text(), card.spectrum_button.text())
    assert words[0] == ('Открыть', 'Открыть в Спектре')
    assert words[1] == ('Открыть в Компасе', 'Открыть в Спектре')
    assert words[2] == ('Открыть в Компасе', 'Открыть')
    window.stack.setCurrentIndex(1)


def test_the_setup_fits_its_column_for_every_task(window, app):
    # «Постановка задачи»: a list as wide as its longest item («Цепочка: Оптимизация + частоты → энергия в большем
    # базисе», 460 px) made the card 648 px and the edge of the column cut every field on the right — on a window of
    # 1133 points, as on the screen of the owner. Since 0.249.33 the column is a panel of a splitter whose width the
    # user sets: never narrower than its fields need
    window.resize(1133, 730)
    window.show()
    window.navigate(1)
    scroll = window.setup_scroll
    column = scroll.parentWidget()
    assert window.calc_split.objectName() == 'sideSplit' and window.calc_split.widget(0) is column
    for k in range(window.task.count()):
        window.task.setCurrentIndex(k)
        app.processEvents()
        need = scroll.widget().minimumSizeHint().width()
        assert column.minimumWidth() >= need - 1, (window.task.itemText(k), need)
        assert scroll.widget().width() >= need, window.task.itemText(k)  # nothing cut on the right
    __import__('azimuth.i18n', fromlist=['set_combo_key']).set_combo_key(window.task, 'Энергия')  # «Своя» is first (0.368.0)
    app.processEvents()
    # the card of the setup is as white as the card of the molecule: the style of its scroll area made it see through
    # to the grey of the window (0.222.4)
    setup, molecule = scroll.widget(), window.calc_card
    a = setup.grab().toImage().pixelColor(setup.width() // 2, 10)
    b = molecule.grab().toImage().pixelColor(molecule.width() // 2, 10)
    assert (a.red(), a.green(), a.blue()) == (b.red(), b.green(), b.blue())


def test_the_setup_fits_the_window_of_a_laptop_for_every_task(window, app):
    # the owner, 0.222.0: «убери прокрутку постановки задачи. Все должно влезать» — no scroll bar, and with the
    # fields of the card by default every task of every program fits the window of 1133 × 730 points
    from PySide6.QtCore import Qt

    from modules.sextant.setup_rows import DEFAULT_OUTSIDE

    window.resize(1133, 730)
    window.show()
    window.navigate(1)
    window.setup_rows.reset()
    scroll = window.setup_scroll
    assert scroll.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert window.setup_rows.outside() == set(DEFAULT_OUTSIDE)
    for p in range(window.program.count()):
        window.program.setCurrentIndex(p)
        for k in range(window.task.count()):
            if not window.task.itemText(k):
                continue  # the line before the chains
            window.task.setCurrentIndex(k)
            app.processEvents()
            need = scroll.widget().minimumSizeHint().height()
            assert need <= scroll.height(), (window.program.currentText(), window.task.itemText(k), need, scroll.height())
            assert window.height() <= 730 + 1, (window.program.currentText(), window.task.itemText(k), window.height())
    window.program.setCurrentIndex(0)


def test_the_fields_of_the_setup_move_between_the_card_and_the_dialog(window, app):
    from azimuth.i18n import set_combo_key
    from modules.sextant import setup_rows as sr

    rows = window.setup_rows
    rows.reset()
    window.navigate(1)
    window.program.setCurrentIndex(window.program.findData('orca'))
    set_combo_key(window.task, 'Оптимизация + частоты')
    app.processEvents()
    card, inside = window.main_form, window.options_dialog.forms[-1]
    assert rows.form_of(window.calc_title) is inside and rows.form_of(window.calc_hessian) is inside  # rarer: inside
    assert rows.form_of(window.dispersion) is inside
    assert rows.form_of(window.solvent_widget) is card and rows.form_of(window.ts) is card
    assert rows.form_of(window.program) is card and rows.form_of(window.method_picker) is card
    assert window.options_dialog.groups[-1][0] == 'Задача'
    # outside again, in its place in the card: after the basis, before the resources
    rows.toggle('dispersion', True)
    assert rows.form_of(window.dispersion) is card
    order = [card.itemAt(r, card.ItemRole.FieldRole).widget() for r in range(card.rowCount())
             if card.itemAt(r, card.ItemRole.FieldRole) is not None]
    assert order.index(window.basis_picker) < order.index(window.dispersion) < order.index(window.resources_widget)
    assert window.preferences.value(sr.KEY) is not None and 'dispersion' in rows.saved()
    # a program without the field hides it wherever it stands, and shows it again
    rows.toggle('dispersion', False)
    window.program.setCurrentIndex(window.program.findData('xtb'))
    assert not rows.visible(window.dispersion) and window.dispersion.isHidden()
    window.program.setCurrentIndex(window.program.findData('orca'))
    assert rows.visible(window.dispersion) and not window.dispersion.isHidden()
    # the rows of the task: inside, the heading of the task follows what is left in the card
    set_combo_key(window.task, 'Оптимизация + частоты')
    rows.toggle('ts', False)
    assert rows.form_of(window.ts) is inside
    shown = window.update_task_box()
    assert 'ts' in shown and not window.ts.isHidden()
    assert window.task_box.isHidden()  # no row of the task in the card: no heading
    rows.toggle('opt_conv', True)
    assert not window.task_box.isHidden()
    # «Поля…»: an item per field of this task (0.353.0: the others are not listed), checked when it stands outside
    menu = rows.menu()
    items = [a for a in menu.actions() if a.isCheckable()]
    used = [k for _, keys in sr.GROUPS for k in keys if rows.used(k)]
    assert [a.data() for a in items] == used and 'ts' in used and 'states' not in used  # in sections (0.324.0)
    assert {a.data() for a in items if a.isChecked()} == rows.outside() & set(used)
    sections = [a.text() for a in menu.actions() if a.isSeparator() and a.text()]
    assert sections == [title for title, keys in sr.GROUPS if any(k in used for k in keys)]
    assert 'Возбуждённые состояния' not in sections and not any('не для этой задачи' in a.text() for a in items)
    # «Своя»: every field, those its main task and extras do not use greyed in words, still chosen
    set_combo_key(window.task, 'Своя')
    app.processEvents()
    again = rows.menu()  # kept: a menu without a parent goes with its last reference
    every = [a for a in again.actions() if a.isCheckable()]
    assert sorted(a.data() for a in every) == sorted(sr.MOVABLE)
    unused = [a for a in every if not rows.used(a.data())]
    assert unused and all(a.text().endswith(' — не для этой задачи') for a in unused)
    set_combo_key(window.task, 'Оптимизация + частоты')
    # the same choice from the section «Задача» of «Дополнительные настройки…»
    from PySide6.QtWidgets import QPushButton

    dialog_buttons = [b for b in window.options_dialog.findChildren(QPushButton)
                      if b.text() == 'Поля в постановке задачи…']
    assert len(dialog_buttons) == 1
    rows.reset()
    assert rows.outside() == set(sr.DEFAULT_OUTSIDE) and rows.form_of(window.ts) is card


def test_what_is_outside_the_beta_is_marked(window, app):
    # AGENTS.md §0: a program whose inputs no real run checked says «не проверено» in the list, with the reason in the
    # tip; GAMESS left that list in 0.374.2 (run on the owner's Mac); Gaussian is not in the list at all (0.358.0)
    from PySide6.QtCore import Qt

    from modules.sextant import inputs

    assert window.program.findData('gaussian') < 0 and 'gaussian' not in inputs.UNVERIFIED
    for key in inputs.UNVERIFIED:
        k = window.program.findData(key)
        assert window.program.itemText(k).endswith('· не проверено')
        assert window.program.itemData(k, Qt.ItemDataRole.ToolTipRole) == inputs.UNVERIFIED[key]
    for key in ('orca', 'xtb', 'mopac', 'psi4', 'nwchem', 'gamess'):
        k = window.program.findData(key)
        assert 'не проверено' not in window.program.itemText(k) and key not in inputs.UNVERIFIED


def test_a_new_window_starts_with_d3bj(window, app):
    # the defaults of teaching (docs/plans/BETA_PLAN.md): B3LYP/def2-SVP with D3(BJ) — «! B3LYP D3BJ def2-SVP …»;
    # a method without parameters for it switches it off, and the choice comes back with B3LYP
    from azimuth.core import DEFAULT_DISPERSION

    assert DEFAULT_DISPERSION == 'D3BJ' and window.dispersion.currentData() == 'D3BJ'
    calc = window.calculation()
    assert (calc.method, calc.basis, calc.dispersion) == ('B3LYP', 'def2-SVP', 'D3BJ')
    window.method.setCurrentIndex(window.method.findData('HF'))
    app.processEvents()
    assert window.calculation().dispersion == ''
    window.method.setCurrentIndex(window.method.findData('B3LYP'))
    app.processEvents()
    assert window.calculation().dispersion == 'D3BJ'


def test_the_card_of_the_molecule_is_no_taller_than_its_rows(window, app):
    # «под методом и задачей много пустого места — его могла бы занять более высокая панель входного файла»: on a
    # large window the card took the height of its size hint, which counts the wrapped lines as if it were narrow. The
    # oracle: the height its layout needs at the width it has; the input file gets the rest
    window.show()
    window.navigate(1)
    for size in ((1728, 1050), (1440, 900)):
        window.resize(*size)
        QTest.qWait(200)
        card = window.calc_card
        need = max(card.layout().heightForWidth(card.width()), card.minimumSizeHint().height())
        assert card.height() <= need and card.maximumHeight() == need
        assert card.sizeHint().height() > need  # what the layout would have given it
        # the input file is the taller of the two (the card is taller where no program is found: its lines of
        # installation — the machines of GitHub)
        assert window.preview_card.height() > card.height()


def test_the_card_says_why_it_offers_to_move_along_the_imaginary_mode(window, tmp_path):
    # EYE_CHECK §2 (2026-11-29): acetone (−74 cm⁻¹) and toluene (−28) in xtb — the card of the calculation showed the
    # button «Сдвинуть по мнимой моде…» alone; now the problem is said above it (a saddle, or a small imaginary
    # frequency of a nearly free rotor)
    import re
    from types import SimpleNamespace

    from azimuth.core import Calculation

    text = (Path(__file__).parents[1] / 'data' / 'orca601' / 'h2o_optfreq.out').read_text(encoding='utf-8')
    found = re.search(r'^\s*6:\s*(\d+\.\d+)\s*cm\*\*-1', text, re.M)
    output = tmp_path / 'h2o.out'
    for value, said in (('-' + found.group(1), 'седле'), ('-12.00', 'практически минимум')):
        output.write_text(text[:found.start(1)] + value + text[found.end(1):], encoding='utf-8')
        job = SimpleNamespace(spec=SimpleNamespace(kind='orca', output=output), _calc=Calculation(task='Оптимизация + частоты'),
                              _edited=False)
        remedies = window.doctor_tool.offer(job, output.read_text(encoding='utf-8'), 'finished')
        problem = window.job_window.problem
        assert remedies and said in problem.text() and not problem.isHidden()
        assert window.job_window.remedy_button.text() == 'Сдвинуть по мнимой моде и оптимизировать заново'


def test_a_narrow_card_of_a_calculation_has_the_small_quill(window, app):
    # EYE_CHECK §3 (2026-11-29): with the list of the molecules of a project open the card was 470 px wide and Quill of
    # 220 px cut the stages and the button «Продолжить с последней геометрии» under it
    from modules.sextant import job_window as jw

    card = window.job_window
    card.dock(window.job_slot)  # the card of Sextant (the window of the tests is not shown)
    assert card.docked
    from PySide6.QtGui import QResizeEvent

    for width, picture in ((470, jw.PICTURE), (800, jw.DOCKED_PICTURE)):
        card.resize(width, 500)
        card.resizeEvent(QResizeEvent(card.size(), card.size()))  # a hidden widget gets it only when shown
        assert card.picture_size == picture, width


def test_the_custom_task_builds_its_input(window, app):
    """«Своя» (0.353.0): the main task and the extras in one ORCA input; TD-DFT and the stability with an energy only."""
    from azimuth.i18n import combo_key, set_combo_key
    from modules.sextant import inputs

    window.navigate(1)
    window.program.setCurrentIndex(window.program.findData('orca'))
    set_combo_key(window.task, 'Своя')
    app.processEvents()
    assert combo_key(window.task) == 'Своя' and window.setup_rows.visible(window.custom_task)
    custom = window.custom_task
    custom.set_values('opt', 'freq,nmr,polar')
    custom.changed.emit()
    calc = window.calculation()
    assert (calc.custom_main, calc.custom_extras) == ('opt', 'freq,nmr,polar')
    shown = window.update_task_box()
    assert 'opt_conv' in shown and 'temperature' in shown and 'couplings' in shown and 'states' not in shown
    from azimuth.core import orca_input, read_xyz

    water = read_xyz('3\nw\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0\n')
    line = next(l for l in orca_input(water, calc).splitlines() if l.startswith('!'))
    assert ' Opt Freq NMR ' in line + ' ' and '%elprop' in orca_input(water, calc)
    # TD-DFT and the stability: off and disabled unless the main task is the energy
    assert not custom.boxes['tddft'].isEnabled()
    custom.main.setCurrentIndex(custom.main.findData('energy'))
    custom.boxes['tddft'].setChecked(True)
    assert 'states' in window.update_task_box()
    custom.main.setCurrentIndex(custom.main.findData('ts'))
    assert not custom.boxes['tddft'].isChecked() and window.calculation().is_ts
    # the other programs do not offer it; another task hides its row
    assert 'Своя' not in inputs.tasks_for('psi4') and 'Своя' in inputs.tasks_for('orca')
    set_combo_key(window.task, 'Оптимизация + частоты')
    app.processEvents()
    assert not window.setup_rows.visible(window.custom_task)


def test_the_own_task_is_first_under_a_line(window):
    # 0.368.0, the owner: «Пусть задача Своя будет всегда сверху и отделена линией тонкой»
    from azimuth.i18n import KEY_ROLE

    window.program.setCurrentIndex(window.program.findData('orca'))
    assert window.task.itemData(0, KEY_ROLE) == 'Своя'
    assert window.task.itemData(1, __import__('PySide6.QtCore', fromlist=['Qt']).Qt.ItemDataRole.AccessibleDescriptionRole) == 'separator'
    assert window.task.itemData(2, KEY_ROLE) != 'Своя'
