"""HubMenus: the menus of the header of the hub — the menus of each section (Compass, Sextant, Spectrum) built
from the actions of Studio, and the label of the theme button; «Проект» of Compass, «Сервер» of Sextant and
«Справка» of every section. A mixin of HubWindow (hub/window.py)."""

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMenu

from azimuth.i18n import mark, source_of, tr
from azimuth.ui import smooth
from hub.branding import glyph_icon
from hub.texts import TEXT
from hub import menus_sections as _sections


class HubMenus:
    """Mixin of HubWindow (hub/window.py)."""

    # -- menus of the sections ------------------------------------------------------
    def _studio_actions(self):
        found, menus = [], [m for m in self.studio.menuBar().findChildren(QMenu)]
        for menu in menus:
            found.extend(a for a in menu.actions() if not a.isSeparator() and a.menu() is None)
        return found

    def studio_action(self, source):
        """The Studio menu action created with the Russian text source."""
        for each in self._studio_actions():
            if source_of(each, each.text()) == source:  # kept on it: a translation may be of two sources
                return each
        raise KeyError(source)

    def _studio_menu(self, source):
        for menu in self.studio.menuBar().findChildren(QMenu):
            if source_of(menu.menuAction(), menu.title()) == source:
                return menu
        raise KeyError(source)

    def _section_menus(self, ident):
        """Fresh menus for Compass, Sextant or Spectrum; each shows only what the section can do."""
        for menu in self._header_menus:
            menu.deleteLater()
        self._header_menus = []
        studio = self.studio

        def menu(title, *parts):
            box = smooth(QMenu(tr(title), self))
            mark(box.menuAction(), title)  # the source of its title (custom_bar keys; i18n.source_of)
            box.setToolTipsVisible(True)
            for part in parts:
                if part is None:
                    box.addSeparator()
                elif isinstance(part, QMenu):
                    box.addMenu(part)
                elif isinstance(part, QAction):
                    box.addAction(part)
                else:
                    box.addAction(self.studio_action(part))
            self._header_menus.append(box)
            return box

        def own(title, callback, checkable=False):
            item = mark(QAction(tr(title), self._header_menus[-1] if self._header_menus else self), title)
            # «triggered» passes the checked state (False): only a checkable item gets it, others are called with no
            # arguments (otherwise verify_installation would read it as show=False)
            if checkable:
                item.triggered.connect(callback)
            else:
                item.triggered.connect(lambda checked=False, run=callback: run())
            item.setCheckable(checkable)
            return item

        def print3d_window():  # the window of a model for 3D printing, imported when asked
            from modules.compass.actions import print3d_window as module

            return module

        quit_ = studio.exit_action

        def help_menu():
            # «Справка» in every section: «О программе», the manual, the journal and the folder of the logs
            from hub.about import ChangelogDialog, open_manual

            def manual():
                self.manual_dialog = open_manual(self, self.language)

            def journal():
                self.journal_dialog = ChangelogDialog(self, self.language)
                self.journal_dialog.open()

            def handbook(tab):  # units, solvents, scaling factors, measured data (azimuth/handbook.py)
                from azimuth.handbook_window import open_handbook

                molecule = getattr(studio, 'molecule', None)
                formula = molecule.formula if molecule is not None and molecule.atoms else ''
                open_handbook(self, tab, formula=formula)

            def elements_table():  # the periodic table and the table of isotopes
                from azimuth.element_window import ElementsDialog

                self.elements_dialog = ElementsDialog(self)
                self.elements_dialog.show()

            box = menu(
                'Справка',
                own('Руководство', manual),
                own('Что нового', journal),
                own('Таблица Менделеева', elements_table),
                own('Горячие клавиши…', lambda: self.show_shortcuts()),
                menu('Справочник',
                     own('Единицы и константы', lambda: handbook('units')),
                     own('Растворители', lambda: handbook('solvents')),
                     own('Множители частот', lambda: handbook('factors')),
                     own('Опытные данные', lambda: handbook('experiment')),
                     own('Ошибки расчётов', lambda: handbook('errors'))),
                None,
                own('Проверить обновления…', lambda: self.check_updates()),
                own('Проверить установку…', lambda: self.verify_installation()),  # a lambda: «triggered» must not reach
                # «show»
                own('Папка журналов программы', self.open_log_folder),
                'Отчёт об ошибке…',
                None,
                own('О программе', self.show_about),
            )
            self._help_search(box)
            return box

        def picture_menu(gif='GIF: вращение молекулы'):
            """«Сохранить рисунок» of Compass, shared by the molecule and the crystal pages."""
            from azimuth import defaults

            box = menu('Сохранить рисунок',
                       own('Снимок PNG', lambda: studio.picture_tool.save_screenshot(1)),
                       large := own('Снимок высокого разрешения',  # ×N of «Настройки → Снимки»
                                    lambda: studio.picture_tool.save_screenshot(defaults.get('picture_scale'))),
                       own('Рисунок SVG (векторный)', lambda: studio.view_tool.save_document('.svg')),
                       own('Рисунок PDF (векторный)', lambda: studio.view_tool.save_document('.pdf')),
                       menu('Модель картинкой (как на экране)',
                            own('Рисунок SVG', lambda: studio.view_tool.save_document('.svg', vector=False)),
                            own('Рисунок PDF', lambda: studio.view_tool.save_document('.pdf', vector=False))),
                       own('Сцена POV-Ray…', lambda: studio.view_tool.save_povray()),  # a picture for the cover
                       own(gif, studio.picture_tool.save_rotation_gif))
            clear = own('Прозрачный фон', studio.picture_tool.set_transparent_pictures, checkable=True)
            box.addSeparator()
            box.addAction(clear)
            box.addSeparator()
            box.addAction(own('Открыть папку картинок', studio.picture_tool.open_pictures_folder))  # 0.309.0

            def shown():
                clear.blockSignals(True)
                clear.setChecked(studio.viewer.transparent)
                clear.blockSignals(False)
                large.setText(tr('Снимок высокого разрешения') + f' (×{defaults.get("picture_scale")})')

            box.aboutToShow.connect(shown)
            return box

        def compare_menu():
            """«Сравнение структур»: the structure from a file and its settings, then «Сравнить с вкладкой»."""
            box = studio.compare_menu
            tabs = studio.chem_menus['compare_tabs']

            def shown():  # after the menu is filled (overlay_actions.fill_compare_menu clears it)
                if tabs not in [a.menu() for a in box.actions()]:
                    box.addSeparator()
                    box.addMenu(tabs)

            if not box.property('hubTabs'):
                box.setProperty('hubTabs', True)
                box.aboutToShow.connect(shown)
            return box

        if ident == 'compass':
            return _sections.compass_menus(self, studio, menu, own, help_menu, picture_menu, compare_menu, quit_, print3d_window)
        if ident == 'crystal':
            return _sections.crystal_menus(self, studio, menu, own, help_menu, picture_menu, compare_menu, quit_, print3d_window)
        if ident == 'sextant':
            return _sections.sextant_menus(self, studio, menu, own, help_menu, picture_menu, compare_menu, quit_, print3d_window)
        if ident == 'spectrum':
            return _sections.spectrum_menus(self, studio, menu, own, help_menu, picture_menu, compare_menu, quit_, print3d_window)
        return []

    def _unit_converter(self):
        from azimuth.handbook_window import open_handbook

        return open_handbook(self, 'units')

    def _measured_data(self):
        """The databases of measured data with the formula of the result shown in Spectrum (of the molecule of
        Compass when no result is open)."""
        from azimuth.handbook_window import open_handbook

        studio = self.studio
        formula = getattr(studio.vibrations, 'source_formula', '') or ''
        if not formula and getattr(studio, 'molecule', None) is not None and studio.molecule.atoms:
            formula = studio.molecule.formula
        return open_handbook(self, 'experiment', formula=formula)

    # -- «Проект» of Compass, «Сервер» of Sextant, «Справка» ------------------------------------------------------
    def _project_menu(self, menu, own):
        """«Проект» of Compass: what the panel of the molecules of a project and its menu do, in one place; the items
        that need an open project are off without one."""
        studio = self.studio
        add = own('Добавить молекулы…', studio.add_project_files_dialog)
        def list_panel(checked):
            # the item is a toggle of its own: the button of the panel is set first — toggle_project_molecules reads it
            # (0.365.0: the item did nothing, the owner 2026-12-07 «нажатие на список молекул проектов ничего не дает»)
            studio.project_menu_button.setChecked(bool(checked))
            studio.toggle_project_molecules()

        panel = own('Список молекул проекта', list_panel, checkable=True)
        single = own('Одиночный режим', lambda: studio.set_project_batch_mode(False), checkable=True)
        batch = own('Пакетный режим', lambda: studio.set_project_batch_mode(True), checkable=True)
        modes = QActionGroup(self)
        for item in (single, batch):
            modes.addAction(item)
        remove = own('Удалить из проекта…', lambda: studio.remove_project_molecules())
        back = own('Вернуть удалённые', lambda: studio.restore_project_molecules())
        history = own('История и файлы проекта…', studio.show_research_project)
        # the reaction of the project — the roles are given in the menu of the list (right click)
        gibbs = own('ΔG реакции…', lambda: studio.project_reaction())
        typed = own('Реакция из уравнения…', lambda: studio.project_reaction_input())  # the equation (0.351.0)
        constant = own('Константа равновесия…', lambda: studio.project_equilibrium())  # lg K (0.350.0)
        box = menu(
            'Проект',
            # creating and opening projects is in «Файл»; here only the molecules of the project
            panel,
            add,
            remove,
            back,
            None,
            single,
            batch,
            None,
            gibbs,
            typed,
            constant,
            history,
            # «Сохранить» and «Сохранить как» are in «Файл» only
        )

        def shown():
            opened = studio.research_path() is not None
            for item in (add, remove, single, batch, history, gibbs, constant):  # typed: a project is made when none
                item.setEnabled(opened)
            kept = getattr(studio, '_project_removed', None)
            back.setEnabled(opened and kept is not None and kept[0] == studio.research_path())
            for item, value in ((panel, studio.project_menu_button.isChecked()),
                                (batch, opened and studio.project_batch_mode()),
                                (single, opened and not studio.project_batch_mode())):
                item.blockSignals(True)
                item.setChecked(bool(value))
                item.blockSignals(False)

        box.aboutToShow.connect(shown)
        return box

    def _crystal_project_menu(self, menu, own):
        """«Проект» of «Компас · Кристалл» (0.374.6, the owner: «Мне кажется, что проект должен быть и в молекула и в
        кристалл»): what a project of crystals does — its list, a crystal added (a CIF opened while a crystal project
        is shown joins it, ProjectCrystals.crystal_project_to_add), the single and the batch mode of the calculations
        (crystal_batch), its history; no reaction (a thing of molecules)."""
        studio = self.studio

        def list_panel(checked):
            studio.project_menu_button.setChecked(bool(checked))
            studio.toggle_project_molecules()

        panel = own('Список кристаллов проекта', list_panel, checkable=True)
        add = own('Добавить кристалл из CIF…', studio.crystal_tool.open_cif)
        single = own('Одиночный режим', lambda: studio.set_project_batch_mode(False), checkable=True)
        batch = own('Пакетный режим', lambda: studio.set_project_batch_mode(True), checkable=True)
        modes = QActionGroup(self)
        for item in (single, batch):
            modes.addAction(item)
        history = own('История и файлы проекта…', studio.show_research_project)
        remove = own('Удалить из проекта…', lambda: studio.remove_project_crystals())  # 0.375.1, the files kept
        back = own('Вернуть удалённые', lambda: studio.restore_project_crystals())
        box = menu('Проект', panel, add, remove, back, None, single, batch, None, history)

        def shown():
            opened = studio.research_path() is not None
            for item in (single, batch, history, remove):
                item.setEnabled(opened)
            kept = getattr(studio, '_project_removed', None)
            back.setEnabled(opened and kept is not None and kept[0] == studio.research_path())
            for item, value in ((panel, studio.project_menu_button.isChecked()),
                                (batch, opened and studio.project_batch_mode()),
                                (single, opened and not studio.project_batch_mode())):
                item.blockSignals(True)
                item.setChecked(bool(value))
                item.blockSignals(False)

        box.aboutToShow.connect(shown)
        return box

    def _help_search(self, box):
        """The field of the search at the top of «Справка» (0.365.0, the owner: «давай все же поиск вернем в Справку»;
        it was there till 0.244.0): a word typed — the items found (hub/menu_search.find) listed under the field in the
        menu itself, as the Help menu of macOS; one chosen — shown where it is (menu_search.reveal); Enter — the first.
        The only search since 0.368.0 (the magnifier of the side panel removed); Ctrl+? opens it (hub/window.py)."""
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QLineEdit, QWidgetAction

        from hub import menu_search

        field = QLineEdit()
        field.setPlaceholderText(tr(menu_search.HINT))
        field.setClearButtonEnabled(True)
        field.setMinimumWidth(280)
        # 0.374.2 (the owner: «значок лупы сбоку и какой-нибудь текст, когда поле пустое»): the magnifier before the
        # text and the hint in the grey of the secondary text — the default placeholder was lost on the menu's colour
        from PySide6.QtGui import QColor, QPalette

        from azimuth.icons import icon

        field.addAction(icon('search'), QLineEdit.ActionPosition.LeadingPosition)
        palette = field.palette()
        palette.setColor(QPalette.ColorRole.PlaceholderText, QColor('#8a8f98'))
        field.setPalette(palette)
        field.setObjectName('helpSearch')
        holder = QWidgetAction(box)
        holder.setDefaultWidget(field)
        holder.setText(tr(menu_search.FIELD))
        mark(holder, menu_search.FIELD)
        first = box.actions()[0] if box.actions() else None
        box.insertAction(first, holder)
        line = box.insertSeparator(first)
        box.search_field, box.search_found = field, []

        def show(entry):
            box.close()
            QTimer.singleShot(80, lambda: menu_search.reveal(self.header, entry))

        def fill(text):
            for action in [a for a in box.actions() if a.property('menuSearchResult')]:
                box.removeAction(action)
                action.deleteLater()
            text = text.strip()
            found = menu_search.find(menu_search.entries(self.header, getattr(self, 'studio', None)), text) if text else []
            box.search_found = found
            for entry in found:
                action = QAction(' ▸ '.join(tuple(entry.path) + (entry.title,)), box)
                action.setProperty('menuSearchResult', True)
                picture = menu_search.picture_of(entry)
                if picture is not None:
                    action.setIcon(picture)
                action.setEnabled(entry.enabled if hasattr(entry, 'enabled') else True)
                action.triggered.connect(lambda checked=False, e=entry: show(e))
                box.insertAction(line, action)

        def first_found():
            if box.search_found:
                show(box.search_found[0])

        field.textChanged.connect(fill)
        field.returnPressed.connect(first_found)
        box.aboutToShow.connect(lambda: QTimer.singleShot(0, field.setFocus))
        return field

    def shortcut_rows(self, section=None):
        """(menu path, command, keys) of every item with keys of the menus of the section shown and of the window
        (Studio) — the table of «Справка → Горячие клавиши…», made of the menus themselves, so it never differs from
        them. The keys in the notation of the system (⌘ on a Mac). section — another section (0.365.0, the owner: «выбор
        раздела … для которого смотреть горячие клавиши»): its menus are made for a moment, read and deleted; those of
        the section shown stay as they are."""
        if section is not None and section != getattr(self, 'current', None):
            shown, self._header_menus = self._header_menus, []
            try:
                self._section_menus(section)
                return self._rows_of(self._header_menus)
            finally:
                made, self._header_menus = self._header_menus, shown
                for menu in made:
                    menu.deleteLater()
        return self._rows_of(self._header_menus)

    def _rows_of(self, header_menus):
        from PySide6.QtGui import QKeySequence

        rows, seen = [], set()

        def walk(menu, path):
            for action in menu.actions():
                if action.isSeparator():
                    continue
                title = action.text().replace('&', '')
                if action.menu() is not None:
                    walk(action.menu(), path + [title])
                    continue
                keys = [k.toString(QKeySequence.SequenceFormat.NativeText) for k in action.shortcuts() if not k.isEmpty()]
                if keys and (title, keys[0]) not in seen:
                    seen.add((title, keys[0]))
                    rows.append((' → '.join(path), title, ', '.join(keys)))

        for menu in list(header_menus):
            try:
                if menu.parent() is not None and isinstance(menu.parent(), QMenu):
                    continue  # a submenu: walked from its menu
                walk(menu, [menu.title().replace('&', '')])
            except RuntimeError:  # a menu of the header already deleted
                continue
        for action in self.studio.menuBar().actions():
            if action.menu() is not None:
                walk(action.menu(), [tr('Окно') + ': ' + action.menu().title().replace('&', '')])
        return rows

    def show_shortcuts(self, show=True):
        """«Справка → Горячие клавиши…»: the keys of the section shown and of the window in one table (sorted and
        filtered by its headers as every table)."""
        from PySide6.QtWidgets import QDialog, QHeaderView, QTableWidget, QTableWidgetItem, QVBoxLayout

        from azimuth.ui import button, label

        from PySide6.QtWidgets import QComboBox, QHBoxLayout

        box = QDialog(self)
        box.setWindowTitle(tr('Горячие клавиши'))
        layout = QVBoxLayout(box)
        note = label(tr('Клавиши выбранного раздела и общие клавиши окна. В редакторе входного файла — свои '
                        'клавиши: F1 в редакторе. Щелчок по заголовку сортирует, правая кнопка — фильтр.'), 'subtitle')
        note.setWordWrap(True)
        layout.addWidget(note)
        # the section whose keys are shown (0.365.0): the one open now first chosen
        line = QHBoxLayout()
        line.addWidget(label(tr('Раздел:')))
        section = QComboBox()
        for ident in ('compass', 'crystal', 'sextant', 'spectrum'):
            item = getattr(self, 'sections', {}).get(ident)
            section.addItem(tr(item['title']) if item else ident, ident)
        current = section.findData(getattr(self, 'current', None))
        section.setCurrentIndex(max(0, current))
        line.addWidget(section)
        line.addStretch(1)
        layout.addLayout(line)
        table = QTableWidget(0, 3)
        table.setHorizontalHeaderLabels([tr('Меню'), tr('Команда'), tr('Клавиши')])

        def fill():
            rows = self.shortcut_rows(section.currentData())
            table.setSortingEnabled(False)
            table.setRowCount(len(rows))
            for r, row in enumerate(rows):
                for c, text in enumerate(row):
                    table.setItem(r, c, QTableWidgetItem(text))

        fill()
        section.currentIndexChanged.connect(lambda *_: fill())
        box.section = section
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(table, 1)
        layout.addWidget(button(tr('Закрыть'), box.accept))
        box.resize(720, 560)
        box.table = table
        self.shortcuts_dialog = box
        if show:
            box.show()
        return box

    def _examples_menu(self, menu):
        """«Файл → Примеры» of «Компас · Молекула» (0.249.36): the molecules of the program by their groups (the menu
        «Примеры молекул» of Studio, without «Мои молекулы» — they are a submenu of «Файл» of their own), then the
        example files and the teaching optimization of ORCA."""
        box = menu('Примеры')
        source = self._studio_menu('Примеры молекул')
        mine = getattr(self.studio, 'user_molecules_menu', None)
        actions = [a for a in source.actions() if mine is None or a.menu() is not mine]
        while actions and actions[-1].isSeparator():  # the line that stood before «Мои молекулы»
            actions.pop()
        box.addActions(actions)
        box.addSeparator()
        for title in ('Открыть пример…', 'Учебная оптимизация ORCA'):
            box.addAction(self.studio_action(title))
        return box

    def _spectrum_export_menu(self, menu, own):
        """«Файл → Экспорт» of Spectrum (modules/spectrum/tab_export.py): the plot and the table of the tab shown, all
        the tables of the result into a folder; a tab without a plot or a table says so."""
        from modules.spectrum import tab_export

        studio = self.studio

        def plot():
            found = tab_export.plot_of(studio.result_tabs.currentWidget())
            if found is None:
                studio.notify(tr('На этой вкладке нет графика.'), 6000)
                return None
            return tab_export.save_plot(studio, found)

        def table():
            tabs = studio.result_tabs
            found = tab_export.table_of(tabs.currentWidget())
            if found is None:
                studio.notify(tr('На этой вкладке нет таблицы со строками.'), 6000)
                return None
            return tab_export.save_table(studio, found, name=tab_export.slug(tabs.tabText(tabs.currentIndex())))

        def every():
            written = tab_export.save_all(studio, studio.result_tabs)
            if written:
                studio.notify(tr('Сохранено таблиц: {} — в папке {}.').format(len(written), written[0].parent), 9000)
            return written

        return menu('Экспорт',
                    own('График вкладки (PNG, SVG)…', plot),
                    own('Таблица вкладки (CSV)…', table),
                    None,
                    own('Все таблицы результата в папку…', every))

    def _delete_atoms_action(self, own):
        """«Удалить выбранные атомы» with its key Delete shown as a key (it was «(Delete)» in the text); the key
        itself is the model's (WidgetShortcut: a field of text keeps its Delete)."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QKeySequence

        item = own('Удалить выбранные атомы', self.studio.remove_atom)
        item.setShortcut(QKeySequence(QKeySequence.StandardKey.Delete))
        item.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        return item

    def _sextant_view_menu(self, menu, own):
        """«Вид» of Sextant — the input file and the window of the calculation, the result of the last one in
        Compass or Spectrum (the buttons of that window, enabled when they are there)."""
        studio = self.studio
        expand = own('Развернуть входной файл', lambda: studio.expand_input_button.click(), checkable=True)
        compass = own('Результат в Компасе', lambda: studio.run_tool.go_to_result('compass'))
        spectrum = own('Результат в Спектре', lambda: studio.run_tool.go_to_result('spectrum'))
        # the two modes of the calculation: a card in the place of the input file, or a window of its own
        separate = own('Расчёт в отдельном окне', lambda checked: studio.set_job_window_mode(bool(checked)),
                       checkable=True)
        box = menu(
            'Вид',
            own('Входной файл', studio.show_input_card),
            expand,
            own('Окно расчёта', studio.show_job_window),
            separate,
            own('История расчётов…', studio.run_tool.show_history),  # from «Расчёт» (0.249.38): what was calculated
            None,
            compass,
            spectrum,
        )

        def shown():
            expand.blockSignals(True)
            expand.setChecked(studio.expand_input_button.isChecked())
            expand.blockSignals(False)
            separate.blockSignals(True)
            separate.setChecked(studio.job_window_mode() == 'window')
            separate.blockSignals(False)
            window = studio.job_window
            compass.setEnabled(not window.compass_button.isHidden() and window.compass_button.isEnabled())
            spectrum.setEnabled(not window.spectrum_button.isHidden() and window.spectrum_button.isEnabled())

        box.aboutToShow.connect(shown)
        return box

    def _server_menu(self, menu, own, others=None):
        """«Сервер» of Sextant: where to calculate and the server — the buttons of the row of the program, shown only
        while «Сервер» is chosen, are found here always; others — the submenu of the calculations on the server moved
        aside for the next one (made by sextant_menus)."""
        studio = self.studio
        here = own('Считать на этом компьютере', lambda: studio.where_buttons['local'].click(), checkable=True)
        there = own('Считать на сервере', lambda: studio.where_buttons['server'].click(), checkable=True)
        places = QActionGroup(self)
        for item in (here, there):
            places.addAction(item)
        box = menu(
            'Сервер',
            here,
            there,
            None,
            own('Профиль сервера…', studio.run_tool.edit_server),
            own('Проверить подключение к серверу', studio.run_tool.check_server),
            None,
            *((others,) if others is not None else ()),
            own('Файлы на сервере', studio.run_tool.open_server_files),
            own('Очередь кластера…', lambda: studio.server_watch_tool.open_cluster_queue()),  # squeue, scancel
        )

        def shown():
            for item, key in ((here, 'local'), (there, 'server')):
                item.blockSignals(True)
                item.setChecked(studio.where == key)
                item.blockSignals(False)

        box.aboutToShow.connect(shown)
        return box

    def open_log_folder(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        from azimuth import crash_report

        folder = crash_report.log_dir()
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        return folder

    def check_updates(self):
        """«Справка → Проверить обновления…»: the latest release of GitHub, the answer in any case (azimuth/updates.py)."""
        from azimuth import updates

        return updates.check_now(self, getattr(self, 'language', 'ru'))

    def verify_installation(self, show=True):
        """«Справка → Проверить установку…»: verify_install.py of the program folder in a process of its own (the
        libraries, the bundled files, the symmetry engine, a VTK surface), its lines in a window.
        Returns (passed, text)."""
        import subprocess
        import sys
        from pathlib import Path

        from PySide6.QtWidgets import QMessageBox

        from azimuth.tasks import run_waiting

        script = Path(__file__).resolve().parents[1] / 'verify_install.py'
        if getattr(sys, 'frozen', False) or not script.is_file():
            passed, text = False, tr('В этой сборке программы проверка установки не входит: она делается при установке.')
        else:
            def work(step):
                return subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=900,
                                      encoding='utf-8', errors='replace', cwd=str(script.parent))

            try:
                # waited on the pill of the section (the Studio tells; the hub has no pill of its own)
                done = run_waiting(getattr(self, 'studio', None) or self, tr('Проверка установки…'), work, alone=False)
                passed, text = done.returncode == 0, (done.stdout + done.stderr).strip()
            except (OSError, subprocess.SubprocessError) as exc:
                passed, text = False, str(exc)
        if show:
            # the checks are listed once, in the language of the program (no «Show details…» of Qt), with Quill;
            # a window, not a sheet
            from PySide6.QtCore import Qt

            from azimuth import quill

            lines, done, total = verify_lines(text)
            head = tr('Установка в порядке') if passed else tr('Проверка нашла неполадки')
            box = QMessageBox(self)
            quill.headline(box, tr('Проверка установки'), '\n'.join(lines))
            box.setText(f'<b>{head}</b>')
            box.setStandardButtons(QMessageBox.StandardButton.Ok)
            quill.set_icon(box, 'install-done' if passed else 'error',
                           QMessageBox.Icon.Information if passed else QMessageBox.Icon.Warning)
            box.setWindowModality(Qt.WindowModality.ApplicationModal)
            box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            box.show()
            box.raise_()
            box.activateWindow()
            self.verify_box = box
            studio = getattr(self, 'studio', None)
            if studio is not None:
                studio.notify(head + (tr(': пройдено {} из {}').format(done, total) if total else '') + '.', 8000)
        return passed, text

    def _label_theme_button(self):
        if not hasattr(self, 'theme_button'):
            return
        text = TEXT[getattr(self, 'language', 'ru')]
        title = text['light'] if self.dark else text['dark']
        self.theme_button.setIcon(glyph_icon('sun' if self.dark else 'moon'))
        self.theme_button.setText('' if getattr(self, 'collapsed', False) else title)
        self.theme_button.setToolTip(title)


# the lines of verify_install.py («[OK] Name: detail», «n/m checks passed») in the language of the program
_VERIFY_NAMES = {'Python': 'Python', 'Dependencies': 'Зависимости', 'Assets': 'Файлы программы',
                 'Symmetry': 'Симметрия', 'Surface': 'Поверхности'}
_VERIFY_DETAILS = (
    (r'pinned versions and runtime imports', 'версии библиотек и их загрузка'),
    (r'(\d+) bundled files verified', 'проверено файлов: {}'),
    (r'point group of water: (\S+)', 'точечная группа воды: {}'),
    (r'VTK contour generation \(no window\)', 'построение изоповерхности VTK'),
)


def verify_lines(text):
    """([lines in the language of the program], passed, total) of the output of verify_install.py: «✓ Name — detail»
    (a known detail translated, an unknown one — a failure, a version — as written), the count of the last line."""
    import re

    lines, done, total = [], 0, 0
    for raw in (text or '').splitlines():
        raw = raw.strip()
        found = re.match(r'\[(OK|FAIL)\]\s*([^:]+):\s*(.*)$', raw)
        if found:
            ok, name, detail = found.group(1) == 'OK', found.group(2).strip(), found.group(3).strip()
            for pattern, words in _VERIFY_DETAILS:
                hit = re.fullmatch(pattern, detail)
                if hit:
                    detail = tr(words).format(*hit.groups())
                    break
            lines.append(('✓ ' if ok else '✗ ') + tr(_VERIFY_NAMES.get(name, name)) + ' — ' + detail)
            continue
        count = re.match(r'(\d+)/(\d+) checks passed', raw)
        if count:
            done, total = int(count.group(1)), int(count.group(2))
        elif raw:
            lines.append(raw)
    return lines, done, total
