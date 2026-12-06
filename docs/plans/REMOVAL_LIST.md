# Что убрать из «Азимута»

Составлено 2026-12-06 по состоянию 0.347.0. Основание: функции, в которых программа сама
ведёт расчёт в чужой для неё области (докинг, классическая динамика, анализ белков) или подменяет расчёт эмпирической
оценкой. Критерий: то, что читает, показывает, измеряет и рисует, остаётся; то, что считает физику или запускает чужой
расчёт, остаётся только если сверено и будет сопровождаться.

Перечень собран по истории коммитов и поиску импортов. Сами модули не запускались; перед удалением каждого блока
проверьте места подключения поиском по имени модуля.

## 0. Перед началом

1. Поставить тег на текущее состояние (например `before-trim-0.347`) и отправить его в оба репозитория. Любой блок
   можно будет вернуть из тега.
2. Удалять новыми коммитами, а не `git revert`: после этих версий было 0.344.0 (перестройка меню Компаса, 57 файлов),
   откат старых коммитов даст конфликты.
3. Один блок = один коммит. После каждого: тесты затронутой области и запуск окна.
4. Порядок: докинг → белки → GROMACS → ЯМР по инкрементам → ДНК и РНК. Докинг первым, потому что
   `docking.py` импортирует `protein_align` и `nmr_predict`.

## А. Убрать (решено)

### А1. Докинг AutoDock Vina (0.340.0), около 630 строк

- Удалить: `modules/compass/actions/docking_window.py`, `modules/compass/chemistry/docking.py`,
  `modules/compass/chemistry/vina_dock.py`.
- Тесты: `tests/compass/test_docking.py`, `tests/gui/test_docking_window.py`.
- Править: `modules/compass/workspace.py` (свойство `docking_tool`), пункт меню Компаса,
  `modules/sextant/install_tools.py` (`VINA_PACKAGES`, `vina_prefix`, `vina_python`, `install_vina`) и строка в окне
  «Установить программы».

### А2. Анализ белков (0.333.0, 0.337.0, 0.338.0), около 1550 строк

- Удалить: `modules/compass/chemistry/md_protein.py`, `modules/compass/actions/protein_md_window.py`,
  `modules/compass/chemistry/protein_align.py`, `modules/compass/actions/protein_align_actions.py`,
  `modules/compass/chemistry/protein_surface.py`, `modules/compass/actions/protein_surface_actions.py`,
  `modules/compass/chemistry/data/blosum62.json`.
- Тесты: `tests/compass/test_md_protein.py`, `test_protein_align.py`, `test_protein_surface.py`.
- Править: `modules/compass/actions/calculation_tools.py` (вызов `ProteinMdWindow`),
  `modules/compass/actions/structure_actions.py` (подключение `protein_align_actions`),
  `modules/compass/actions/protein_actions.py` (подключение `protein_surface_actions`).
- Меню «Белок» (0.344.0): после удаления в нём останется только то, что было до 5 декабря (ленты, открытие PDB).
  Если пунктов мало, вернуть их в прежнее меню и убрать «Белок» как отдельное.
- `THIRD_PARTY.md`: строка о BLOSUM62.

### А3. GROMACS: запуск и результаты (0.319.0–0.322.0, часть 0.324.0), около 1090 строк

- Удалить: `modules/compass/actions/gromacs_window.py`, `modules/sextant/gromacs_inputs.py`,
  `modules/sextant/gromacs_results.py`, `modules/spectrum/readers/gromacs.py`, `modules/spectrum/views/md_view.py`.
- Тесты: `tests/gui/test_gromacs_window.py`, `tests/sextant/test_gromacs_inputs.py`,
  `tests/sextant/test_gromacs_results.py`, `tests/spectrum/test_gromacs_reader.py`.
- Данные тестов: `tests/data/gromacs/md_energy.xvg`, `crambin_rmsd.xvg` (остальное в этой папке нужно чтению
  траекторий, которое остаётся).
- Править: `modules/compass/workspace.py` (свойство `gromacs_tool`), `modules/spectrum/readers/outputs.py`
  (регистрация читателя), `modules/spectrum/results_page.py` (вкладка «МД»), пункт меню,
  `modules/sextant/install_tools.py` (`GROMACS_PACKAGES`, `GROMACS_EXTRAS`, `ACPYPE_PACKAGES`, `gromacs_prefix`,
  `gromacs_program`, `acpype_prefix`, `acpype_program`, `install_gromacs`, `install_acpype`).
- Из 0.324.0 убрать только кнопки окна GROMACS; разделы «Поля…» Секстанта оставить.
- Руководство: раздел «Молекулярная динамика (GROMACS)» (`docs/manual/ru.md`, строка 625) и его переводы.
- На диске владельца: `.tools/gromacs` (449 МБ) и `.tools/acpype` (1,3 ГБ) можно удалить вручную.
- Динамика xtb и ORCA (0.253.0) остаётся.

### А4. ЯМР по аддитивным инкрементам (0.339.0), около 610 строк

- Удалить: `modules/compass/chemistry/nmr_predict.py`, `tests/spectrum/test_nmr_predict.py`,
  `tests/data/nmr/fulmer.json` (используется только этим модулем).
- Править: `modules/compass/actions/structure_measures.py`, `modules/spectrum/views/spectra_view.py`.
- Расчётный ЯМР (экранирование, опора TMS, мультиплеты) и таблица сдвигов в Справочнике остаются.

### А5. Построитель ДНК и РНК (0.302.0), около 360 строк

- Удалить: `modules/compass/chemistry/nucleic.py`, `modules/compass/chemistry/nucleic_templates.json`,
  `modules/compass/actions/nucleic_actions.py`, `tools/nucleic_templates.py`.
- Тесты: `tests/compass/test_nucleic.py`.
- Данные тестов: удалить только `tests/data/nucleic/1SDR.pdb`. Файлы `1BNA.pdb` и `1BNA.cif` оставить: на них
  опираются `tests/sextant/test_advice.py`, `tests/compass/test_formats_md.py`, `tests/compass/test_mmcif.py` и
  `tests/gui/test_mmcif_open.py`.
- Править: `modules/compass/workspace.py` (строка 182, «Построить нуклеиновую кислоту…») и пункт меню «Построить».
- Решение владельца от 2026-12-06.

## Б. Не задеть при удалении

Соседние вещи, которые легко принять за часть удаляемых блоков. Они остаются.

- Двумерный редактор формул, чтение CDXML и схемы реакций: `actions/sketch_window.py`, `chemistry/layout2d.py`,
  `actions/scheme_reaction.py`.
- Чтение траекторий и их анализ: `formats_md.py`, `formats_dcd.py`, `formats_xdr.py`, `md_analysis.py`,
  `md_window.py` и файлы `tests/data/gromacs/md.gro`, `md.mdp`, `md.xtc`, `md.trr`, `topol.top`, `NOTICE.md`.
- Динамика xtb и ORCA (0.253.0).
- Расчётный ЯМР и таблица сдвигов в Справочнике.
- Ленты белка, открытие PDB и mmCIF, язык выделения `chemistry/selection.py`: на него опираются
  `project_actions.py`, `formats.py`, `coordinate_actions.py`, `menu_actions.py`, `workspace.py`.
- Видео MP4 (`view/mp4.py`, вызывается из `actions/pictures.py`): ffmpeg ставился вместе с GROMACS. После удаления
  А3 модуль должен искать ffmpeg в PATH и понятно говорить, если его нет.
- Механизм «⋯» для длинных меню и `tests/hub/test_header_overflow.py`.

## В. Общая уборка после удаления блоков

- Переводы: убрать осиротевшие ключи из `azimuth/locale/en.json` и `zh.json`.
- Руководство: `docs/manual/ru.md`, `en.md`, `zh.md`, пересобрать PDF; листы проектов `docs/projects/ru.md` проверить на ссылки.
- `README.md`: строки 10 и 14 упоминают GROMACS, Vina и докинг (двумерный редактор и схемы реакций остаются, их не трогать).
- Сайт: `site/texts.json` этих функций не упоминает, править не нужно.
- `docs/plans/ROADMAP.md`: убрать раздел от 2026-12-05 «чего нет по сравнению с другими редакторами и программами просмотра».
- `docs/MODULES.md`, пересобрать `docs/MODULES_INDEX.md` (`tools/modules_index.py`), пересчитать `assets-manifest.json`.
- `THIRD_PARTY.md`, `PROVENANCE.md`: убрать записи об удалённых данных и программах.
- Значки удалённых пунктов в `azimuth/button_icons.py`.
- `CHANGELOG.md`: одна запись «Убрано» со списком, чтобы пользователь понял, куда делись пункты меню.
- Журнал `docs/journal/` не трогать: это история.

## Г. Как убедиться, что ничего не сломано

1. `tools/test.py full` на Mac и Windows.
2. `tests/core/test_architecture_boundaries.py` и `tests/core/test_modules_index.py`.
3. `python3 tools/untranslated.py` возвращает 0.
4. Поиск по именам удалённых модулей в `azimuth`, `hub`, `modules`, `tools` ничего не находит.
5. Глазами: все меню Компаса открываются, ни один пункт не ведёт в пустоту; открыть старый проект, где был результат
   GROMACS или докинга, и убедиться, что программа не падает, а говорит, что такой результат больше не читается.
6. Повторить сквозной путь из `EYE_CHECK.md` для ORCA и xtb и записать новую версию в `MAIN_PATH.md`.

## Итог по объёму

- Группа А: около 4250 строк модулей и 12 файлов тестов.
- С диска уходит около 1,7 ГБ установленных программ.
