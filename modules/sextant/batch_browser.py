"""Saved queues of calculations («Очереди расчётов»): reopen the whole queue after a restart, including completed ones.

Window (0.249.34, the owner: «согласен», «Пусть очередь вместо пакета»): the queues on the left — the name, the program,
the date, done ✓ and failed ✗, «идёт»; on the right the summary, the filter by state and the table (sorted and filtered
by its headers as every table, azimuth/table_tools.py) with ΔE, kcal/mol from the lowest energy; under it two groups of
buttons — for the rows selected and for the whole queue; the widths of the two sides are kept (side_split).
Contract: folders(root, extras) discovers batch.json at the root and one level below, plus explicitly
remembered folders. Browsing only reads files; it never resumes, submits, rewrites states or connects to a server.
BatchBrowser shows every item in original order, including failures. Resume is an explicit action, separate from
opening results. QTAIM uses the selected package's folder, not the last calculation. Completed geometries can be
opened as a structure set without sorting unrelated molecules by energy or adding hydrogens. Charge and spin
are retained for a subsequent queue while these same structures remain in the document.
Tests: test_batch_browser.py uses 44 records (40 done, 4 failed), an independent filesystem snapshot, and forbidden
server callbacks to check the user's restart scenario. Real server and Multiwfn execution are outside these tests.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QListWidget, QListWidgetItem,
    QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from azimuth.i18n import tr
from azimuth.ui import button, card, flow_layout, label, side_split
from modules.sextant import batch, history


def folders(root, extras=()):
    """Existing package folders, newest modified first; shallow discovery, no network or writes."""
    root = Path(root)
    candidates = [root, *(Path(p) for p in extras if p)]
    if root.is_dir():
        candidates.extend(p.parent for p in root.glob('*/' + batch.FILE))
    found = {}
    for folder in candidates:
        if folder.name == batch.FILE:
            folder = folder.parent
        try:
            path = folder.resolve()
            manifest = path / batch.FILE
            if manifest.is_file():
                found[path] = manifest.stat().st_mtime_ns
        except OSError:
            continue
    return sorted(found, key=lambda p: (found[p], str(p)), reverse=True)


def qtaim_note(queue):
    """Explain availability in this implementation; do not imply all MOPAC exports are impossible."""
    if queue.kind == 'mopac':
        return tr('Эта очередь рассчитана в MOPAC. QTAIM очереди в Азимуте не поддерживает её файлы. '
                  'Откройте готовые структуры в Компасе и подготовьте расчёт, например в ORCA, '
                  'с файлом волновой функции. Затем откройте новую очередь здесь.')
    if queue.purpose in ('fukui', 'cda'):
        return tr('Для очередей Фукуи и CDA общий QTAIM не предусмотрен.')
    return tr('QTAIM обрабатывает завершённые расчёты всей выбранной очереди через Multiwfn. '
              'Нужны файлы Molden или fchk; таблицы сохраняются в «Анализ» папки очереди.')


def restore_completed_results(queue):
    """Recover missing parsed geometry from existing outputs in memory, without changing states or files.

    A queue can have state done but no parsed geometry. Only those incomplete records are reread;
    the existing parser validates geometry. Failed jobs retain their state and are never promoted.
    """
    for item in queue.items:
        if item.state != 'done' or item.geometry is not None or not item.output:
            continue
        try:
            text = Path(item.output).read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        energy, geometry, gibbs, heat = batch.result_of(queue.kind, text, item.output)
        if geometry is not None:
            item.geometry = geometry
            if item.energy is None:
                item.energy = energy
            if item.gibbs is None:
                item.gibbs = gibbs
            if item.heat is None:
                item.heat = heat
        else:
            from modules.spectrum.readers.outputs import read_any

            try:
                read_any(text)
            except (OSError, ValueError, KeyError, IndexError) as exc:
                item.note = str(exc)


KCAL_PER_HARTREE = 627.5094740631
STATE_FILTERS = (('all', 'Все'), ('done', 'Готово'), ('problem', 'С ошибкой'), ('open', 'Идут и ждут'))
STATE_COLOURS = {'done': '#2e8b57', 'failed': '#c0392b', 'stopped': '#c0392b', 'uncertain': '#b8893f',
                 'running': '#2a62b8', 'sent': '#2a62b8', 'searching': '#2a62b8', 'waiting': '#7a8596'}
COLUMNS = ('Структура', 'Состояние', 'Заряд', 'Мультиплетность', 'Результат', 'ΔE, ккал/моль', 'Примечание')
NOTE = 6  # the column of the note


def relative_energies(queue):
    """ΔE of every row from the lowest of the queue, kcal/mol: of the total energies (Eh), or of ΔHf of MOPAC; None
    where there is no value."""
    energies = [item.energy if item.state == 'done' else None for item in queue.items]
    if any(e is not None for e in energies):
        low = min(e for e in energies if e is not None)
        return [None if e is None else (e - low) * KCAL_PER_HARTREE for e in energies]
    heats = [item.heat if item.state == 'done' else None for item in queue.items]
    if any(h is not None for h in heats):
        low = min(h for h in heats if h is not None)
        return [None if h is None else h - low for h in heats]
    return [None] * len(queue.items)


class QueueList(QListWidget):
    """The queues found: the folder of each in the data of its line; the API of the combo box the window had
    (findData, currentData, setCurrentIndex, currentIndexChanged)."""

    def findData(self, data):
        return next((k for k in range(self.count()) if self.item(k).data(Qt.ItemDataRole.UserRole) == data), -1)

    def currentData(self):
        item = self.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def setCurrentIndex(self, index):
        self.setCurrentRow(index)

    def currentIndex(self):
        return self.currentRow()

    @property
    def currentIndexChanged(self):
        return self.currentRowChanged


def queue_line(path):
    """The two lines of a queue in the list: its name; the program, the date, ✓ done, ✗ failed, «идёт»."""
    try:
        queue = batch.Batch.load(path)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return path.name, tr('не прочитана')
    counts = queue.counts()
    when = (queue.created or '').replace('T', ' ')[:16]
    parts = [queue.kind.upper(), when, f'{counts.get("done", 0)} ✓']
    failed = counts.get('failed', 0) + counts.get('stopped', 0)
    if failed:
        parts.append(f'{failed} ✗')
    if not queue.done():
        parts.append(tr('идёт'))
    return path.name, ' · '.join(p for p in parts if p)


class BatchBrowser(QDialog):
    def __init__(self, owner, folder=None):
        super().__init__(owner)
        self.owner, self.queue = owner, None
        self.setWindowTitle(tr('Очереди расчётов'))
        layout = QVBoxLayout(self)
        # left: the queues
        left, left_box = card(tr('Очереди'))
        left_box.setContentsMargins(12, 10, 12, 12)
        self.packages = QueueList()
        self.packages.setMinimumWidth(220)
        left_box.addWidget(self.packages, 1)
        row = QHBoxLayout()
        row.addWidget(button(tr('Открыть папку очереди…'), self.choose_folder))
        row.addWidget(button(tr('Обновить'), self.refresh))
        left_box.addLayout(row)
        # right: the summary, the filter, the table, the note of the analysis, the buttons
        right, box = card('')
        box.setContentsMargins(14, 12, 14, 12)
        self.summary = label('', 'subtitle')
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setWordWrap(True)
        box.addWidget(self.summary)
        filters = QHBoxLayout()
        filters.addWidget(label(tr('Показать:'), 'subtitle'))
        self.state_filter = QComboBox()
        for key, title in STATE_FILTERS:
            self.state_filter.addItem(tr(title), key)
        self.state_filter.setToolTip(tr('Строки очереди по состоянию; столбцы сортируются щелчком по заголовку, '
                                        'фильтр по столбцу — правой кнопкой по заголовку'))
        self.state_filter.currentIndexChanged.connect(lambda *_: self.filter_rows())
        filters.addWidget(self.state_filter)
        filters.addStretch(1)
        box.addLayout(filters)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([tr(c) for c in COLUMNS])
        self.table.horizontalHeaderItem(5).setToolTip(tr('Разность с самой низкой энергией очереди (у MOPAC — теплот '
                                                         'образования ΔHf), ккал/моль'))
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        for column in (0, NOTE):
            self.table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        box.addWidget(self.table, 1)
        self.analysis_note = label('', 'subtitle')
        self.analysis_note.setWordWrap(True)
        box.addWidget(self.analysis_note)
        # the rows selected | the whole queue
        self.result_button = button(tr('Открыть результат'), self.open_result)
        self.inspect_button = button(tr('Диагностика'), self.inspect_selected)
        self.input_button = button(tr('Исходная структура в Компас'), self.open_input_structure)
        self.retry_button = button(tr('Подготовить повтор выбранных…'), self.prepare_selected)
        # a row whose sending is not known — the server asked, nothing sent again
        self.check_button = button(tr('Проверить на сервере'), self.check_selected)
        self.problems_button = button(tr('Выбрать проблемные'), self.select_problems)
        self.resume_button = button(tr('Продолжить очередь'), self.resume)
        self.structures_button = button(tr('Готовые структуры в Компас'), self.open_structures)
        self.qtaim_button = button(tr('QTAIM для всей очереди'), self.analyse)
        self.descriptors_button = button(tr('Дескрипторы и logK…'), self.descriptors)
        self.folder_button = button(tr('Папка'), self.open_folder)
        rows_group = flow_layout(6)
        rows_group.addWidget(label(tr('Выбранные:'), 'subtitle'))
        for widget in (self.result_button, self.inspect_button, self.input_button, self.retry_button,
                       self.check_button, self.problems_button):
            rows_group.addWidget(widget)
        box.addLayout(rows_group)
        queue_group = flow_layout(6)
        queue_group.addWidget(label(tr('Очередь:'), 'subtitle'))
        for widget in (self.resume_button, self.structures_button, self.qtaim_button, self.descriptors_button,
                       self.folder_button):
            queue_group.addWidget(widget)
        box.addLayout(queue_group)
        layout.addWidget(side_split('sextant.queues', left, right, (1, 3)), 1)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(button(tr('Закрыть'), self.accept))
        layout.addLayout(bottom)
        self.packages.currentIndexChanged.connect(self.load_selected)
        self.table.itemSelectionChanged.connect(self.update_buttons)
        self.table.cellDoubleClicked.connect(lambda *_: self.open_result())
        self.resize(1180, 680)
        self.refresh(folder)

    def refresh(self, folder=None):
        selected = str(folder) if folder else self.packages.currentData()
        extras = [selected, self.owner.preferences.value(batch.OPEN_KEY, '')]
        extras.extend(str(Path(r['folder']).parent) for r in history.load(self.owner.preferences) if r.get('folder'))
        self.packages.blockSignals(True)
        self.packages.clear()
        for path in folders(self.owner.run_tool.jobs_root(), extras):
            name, details = queue_line(path)
            item = QListWidgetItem(f'{name}\n{details}')
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setToolTip(str(path))
            self.packages.addItem(item)
        index = self.packages.findData(str(Path(selected).resolve())) if selected else -1
        self.packages.setCurrentIndex(index if index >= 0 else (0 if self.packages.count() else -1))
        self.packages.blockSignals(False)
        self.load_selected()

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, tr('Папка очереди (с batch.json)'), str(self.owner.run_tool.jobs_root()))
        if folder:
            if not (Path(folder) / batch.FILE).is_file():
                self.owner.notify(tr('В выбранной папке нет batch.json. Выберите общую папку очереди.'), 8000)
                return
            self.refresh(folder)

    def load_selected(self, *_):
        self.queue = None
        self.table.setRowCount(0)
        self.analysis_note.clear()
        folder = self.packages.currentData()
        self.summary.setText(tr('Сохранённых очередей нет. Можно выбрать папку очереди вручную.'))
        if folder:
            try:
                active = [getattr(self.owner, 'batch', None)]
                if hasattr(self.owner, 'batch_tool'):
                    active.extend(self.owner.batch_tool._batch_runs().values())
                self.queue = next((q for q in active if q is not None and Path(q.folder).resolve() == Path(folder)), None)
                if self.queue is None:
                    self.queue = batch.Batch.load(folder)
                    restore_completed_results(self.queue)
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                self.summary.setText(tr('Очередь не прочитана: ') + str(exc))
        if self.queue is not None:
            queue = self.queue
            counts = queue.counts()
            self.summary.setText(f'{queue.kind.upper()} · {len(queue.items)} · '
                                 + tr(f'готово: {counts["done"]}, с ошибкой: {counts["failed"]}')
                                 + ' · ' + tr(f'геометрий для переноса: {sum(i.state == "done" and i.geometry is not None for i in queue.items)}')
                                 + '\n' + folder)
            self.table.setRowCount(len(queue.items))
            relative = relative_energies(queue)
            for r, item in enumerate(queue.items):
                energy = (f'{item.energy:.8f} Eh' if item.energy is not None else
                          f'ΔHf = {item.heat:.3f} ' + tr('ккал/моль') if item.heat is not None else '')
                note = item.note
                if item.state == 'uncertain':
                    note = tr('Ответ сервера на отправку потерян: расчёт мог попасть в очередь. Повтор не готовится, '
                              'пока сервер не проверен («Проверить на сервере»).') + (' ' + item.note if item.note else '')
                elif item.state == 'failed' and not note:
                    note = tr('Причина ошибки не сохранена. Откройте вывод расчёта.')
                elif item.state == 'done' and item.geometry is None:
                    note = tr('Геометрия результата не прочитана; в набор готовых структур не включена.') + (
                        ' ' + item.note if item.note else '')
                delta = '' if relative[r] is None else f'{relative[r]:.2f}'
                values = (item.name, '● ' + tr(batch.STATE_NAMES.get(item.state, item.state)), str(item.charge),
                          str(item.multiplicity), energy, delta, note)
                for c, text in enumerate(values):
                    cell = QTableWidgetItem(text)
                    cell.setToolTip(text)
                    if c == 1:
                        cell.setForeground(QColor(STATE_COLOURS.get(item.state, '#7a8596')))
                    self.table.setItem(r, c, cell)
            self.analysis_note.setText(qtaim_note(queue))
            self.filter_rows()
            if queue.items:
                self.table.selectRow(0)
        self.update_buttons()

    def state_shown(self, item):
        key = self.state_filter.currentData()
        if key == 'done':
            return item.state == 'done'
        if key == 'problem':
            return item.state in ('failed', 'stopped', 'uncertain') or (item.state == 'done' and item.geometry is None)
        if key == 'open':
            return item.state in ('waiting', 'running', 'sent', 'searching')
        return True

    def filter_rows(self):
        """The filter by state; the filters of the headers then hide rows of their own (azimuth/table_tools.py)."""
        if self.queue is None:
            return 0
        shown = 0
        for r, item in enumerate(self.queue.items):
            visible = self.state_shown(item)
            self.table.setRowHidden(r, not visible)
            shown += visible
        tools = getattr(self.table, '_table_tools', None)
        if tools is not None:
            tools.hidden.clear()
            tools.apply()
        return shown

    def chosen(self):
        row = self.table.currentRow()
        return self.queue.items[row] if self.queue is not None and 0 <= row < len(self.queue.items) else None

    def selected_indices(self):
        return sorted({cell.row() for cell in self.table.selectedIndexes()}) if self.queue is not None else []

    def select_problems(self):
        from PySide6.QtCore import QItemSelectionModel

        self.table.clearSelection()
        if self.queue is None:
            return
        select = QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows
        for k, item in enumerate(self.queue.items):
            if item.state in ('failed', 'stopped') or (item.state == 'done' and item.geometry is None):
                self.table.selectionModel().select(self.table.model().index(k, 0), select)

    def open_input_structure(self):
        indices = self.selected_indices()
        if self.queue is None or len(indices) != 1:
            return None
        result = self.owner.batch_tool.batch_input_to_compass(self.queue, indices[0])
        self.accept()
        return result

    def prepare_selected(self):
        from modules.sextant.batch_retry import retry_dialog

        indices = self.selected_indices()
        if not indices or any(self.queue.items[k].state in batch.NOT_REPEATABLE for k in indices):
            return None
        dialog = retry_dialog(self.owner, self.queue, indices)
        self.owner._batch_retry_dialog = dialog
        dialog.show()
        return dialog

    def inspect_selected(self):
        from PySide6.QtWidgets import QPlainTextEdit
        from modules.sextant.batch_retry import inspect_item

        indices = self.selected_indices()
        if self.queue is None or len(indices) != 1:
            return None
        item = self.queue.items[indices[0]]
        _, diagnostic = inspect_item(item)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr('Диагностика') + ' · ' + item.name)
        layout = QVBoxLayout(dialog)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        parts = [item.name, tr('Формула: ') + item.molecule.formula,
                 tr(f'Заряд: {item.charge}; мультиплетность: {item.multiplicity}'), item.note, diagnostic]
        files = [Path(item.output)] if item.output else []
        if item.folder and Path(item.folder).is_dir():
            files.extend(sorted(Path(item.folder).glob('*.stdout')))
            files.extend(sorted(Path(item.folder).glob('slurm*.out')))
        for path in files:
            if not path.is_file():
                continue
            try:
                with path.open('rb') as file:
                    file.seek(max(0, path.stat().st_size - 65536))
                    tail = file.read(65536).decode('utf-8', errors='replace')
                parts += ['\n' + str(path), tail or tr('(пустой файл)')]
            except OSError as exc:
                parts.append(str(exc))
        text.setPlainText('\n\n'.join(parts))
        layout.addWidget(text)
        layout.addWidget(button(tr('Закрыть'), dialog.accept))
        dialog.resize(900, 600)
        self._inspection = dialog
        dialog.show()
        return dialog

    def update_buttons(self):
        item, queue = self.chosen(), self.queue
        indices = self.selected_indices()
        single = len(indices) == 1
        if single:
            item = queue.items[indices[0]]
        self.result_button.setEnabled(single and item is not None and bool(item.output) and Path(item.output).is_file())
        self.folder_button.setEnabled(queue is not None)
        self.structures_button.setEnabled(queue is not None and any(i.state == 'done' and i.geometry is not None
                                                                    for i in queue.items))
        self.resume_button.setEnabled(queue is not None and not queue.done() and not self.owner.run_tool.job_running(queue.place))
        self.qtaim_button.setEnabled(self.owner.batch_tool.batch_qtaim_ready(queue))
        self.qtaim_button.setToolTip(self.analysis_note.text())
        self.problems_button.setEnabled(queue is not None)
        self.input_button.setEnabled(single)
        self.inspect_button.setEnabled(single)
        self.retry_button.setEnabled(bool(indices) and all(queue.items[k].state not in batch.NOT_REPEATABLE
                                                           for k in indices))
        self.check_button.setEnabled(single and item is not None and item.state == 'uncertain'
                                     and not self.owner.run_tool.job_running(queue.place))
        self.descriptors_button.setEnabled(queue is not None and any(i.state == 'done' for i in queue.items))
        self.resume_button.setText(tr('Запустить очередь') if queue is not None and queue.items
                                   and all(i.state == 'waiting' for i in queue.items) else tr('Продолжить очередь'))

    def open_result(self):
        indices = self.selected_indices()
        item = self.queue.items[indices[0]] if len(indices) == 1 else None
        if item is not None and item.output and Path(item.output).is_file():
            return self.owner.run_tool.open_history_result({'output': item.output})

    def open_folder(self):
        if self.queue is not None:
            return self.owner.run_tool.open_history_folder({'folder': str(self.queue.folder)})

    def open_structures(self):
        if self.queue is not None:
            result = self.owner.batch_tool.batch_structures_to_compass(self.queue)
            if result:
                self.accept()
            return result

    def check_selected(self):
        indices = self.selected_indices()
        if self.queue is None or len(indices) != 1 or not self.check_button.isEnabled():
            return None
        result = self.owner.batch_tool.check_uncertain_item(str(self.queue.folder), indices[0])
        if result is not None:
            self.accept()
        return result

    def resume(self):
        if self.queue is not None and self.resume_button.isEnabled():
            result = self.owner.batch_tool.resume_batch(str(self.queue.folder))
            if result is not None:
                self.accept()
            return result

    def analyse(self):
        if self.queue is not None and self.qtaim_button.isEnabled():
            return self.owner.batch_tool.batch_qtaim(folder=str(self.queue.folder))

    def descriptors(self):
        """Descriptors and logK of the whole queue (as «Расчёт → Очередь расчётов → Дескрипторы и logK очереди…»,
        without choosing the folder again)."""
        if self.queue is not None and self.descriptors_button.isEnabled():
            return self.owner.batch_tool.batch_descriptors(folder=str(self.queue.folder))
        return None
