# Азимут — квантовая химия: теория и расчёт

Полный список модулей с описаниями — docs/MODULES_INDEX.md (составляется `tools/modules_index.py`, 0.91.45).

## §1 Назначение
Четыре рабочих раздела и общий хаб. Атлас — теория, Компас — структура и
3D-анализ, Секстант — подготовка расчёта, Спектр — результаты и графики.

## §2 Архитектура
hub/window.py — оболочка: собственная боковая панель и одна область, в которой
показывается панель Атласа или общее окно Studio (Компас, Секстант, Спектр).
Части оболочки (с 2026-10-22): hub/texts.py — тексты панели и общие размеры,
hub/branding.py — значки и словесный знак, hub/about.py — «О программе» и журнал,
hub/header.py — шапка раздела, hub/home.py — главная (с 0.91.18 Квил закрывает шкалы только контуром — QuillPicture), hub/chrome.py — шкалы и затемнение.
С 0.55.0: hub/dock_icon.py — значок Azimuth.app по теме программы (NSWorkspace через ctypes; только macOS,
не в тестах); с 0.59.0 hub/job_indicator.py — песочные часы идущего расчёта в левой панели (клик — окно расчёта; с 0.62.0 — над языками и только пока окно расчёта скрыто); с 0.62.0 hub/theme_wipe.py — смена темы кругом от кнопки темы; azimuth/qt_language.py — тексты самого Qt (кнопки «Да», «Нет», «Сохранить», «Отмена»…,
контекстные меню полей) на языке программы: qtbase_<язык>.qm из PySide6 и своя таблица кнопок.
modules/atlas содержит Атлас v2 (atlas_v2/), его локальный сервер и панель;
modules/compass — редактор, геометрию, фрагменты и его страницу (с 0.39.0 view_actions.py — стандартные виды, с 0.256.0 chemistry/nanotube.py и actions/nanotube_actions.py — нанотрубки по (n, m), с 0.257.0 chemistry/descriptors.py и rdkit_descriptors.py — дескрипторы RDKit, с 0.259.0 chemistry/mmff.py и rdkit_mmff.py — MMFF94 RDKit, с 0.260.0 chemistry/formats_md.py — траектории GROMACS и LAMMPS, с 0.261.0 chemistry/md_analysis.py и actions/md_window.py — RDF и MSD, с 0.269.0 chemistry/bond_lengths.py — длины связей против средних CSD по таблицам Allen et al. 1987 (с 0.270.0 и связи металлов с частыми лигандами по Orpen et al. 1989) («Инструменты → Длины связей по CSD…», structure_measures.show_bond_lengths), chemistry/equation_of_state.py (0.229.0) — уравнение состояния Бирча — Мурнагана по ряду объёмов; chemistry/band_gap.py (0.229.0) — прямая и непрямая щель и её края на пути зон. chemistry/convergence.py (0.230.0) — ряды сходимости по обрезанию и k-сетке: значения, таблица, с какого значения сошлось.
редактор Z-матрицы, SVG/PDF, перетаскивание файлов; surface.py — поверхности (hkl) и запись CIF;
с 0.40.0 surfaces.py и surface_actions.py — изоповерхности орбиталей и плотности и карта ESP на модели;
с 0.41.0 reaction_path.py и path_actions.py — путь между структурами, задача NEB-CI для ORCA;
с 0.42.0 conformers.py и conformer_actions.py — поиск конформеров, энергии xtb);
modules/sextant — страницу параметров, экспорт задания и запуск ORCA, Gaussian, Psi4 или xtb (runner.py: поиск
программы, папка расчёта, процесс в своей группе, ход расчёта; с 0.36.0; inputs.py — входные файлы
Gaussian, Psi4 и xtb, растворитель, дисперсия, TD-DFT и ЯМР; с 0.37.0; install_tools.py — Open MPI, xtb,
CREST в .tools/calc, с 0.44.0; job_window.py — окно идущего расчёта и «Дополнительные настройки…», с 0.45.0; с 0.62.0 там же OutputWindow — файл вывода, за которым окно следит, и значки программ; input_check.py — проверка входного файла, исправленного вручную, перед запуском; с 0.63.0 remote.py и server_dialog.py — профиль сервера для расчётов, «Где считать»; vpn.py — OpenVPN Connect включается программой; keychain.py — пароль сервера в памяти сеанса и в Связке ключей macOS; с 0.91.14 задачи каждой программы и настройки под задачей — inputs.PROGRAM_TASKS, TASK_OPTIONS, tasks_for, task_options, форма — workspace.build_task_box; с 0.91.20 скан ППЭ с релаксацией — core.SCAN_TASK, coordinate_value, scan_plan, список координат — workspace.update_scan_list; с 0.91.21 старт с орбиталей (MORead) — Calculation.guess, runner.start_orbitals / copy_start_orbitals, workspace.GuessPicker; снимки Секстанта и Спектра — tools/workspace_gallery.py);
modules/spectrum/readers/output_orbitals.py — орбитали, напечатанные в выводах GAMESS (US) / Firefly, NWChem и Q-Chem: базис и коэффициенты, проверка ортонормированности, заряды ECP (0.64.1; вызывается из orbital_files.read_orbitals);
modules/spectrum/analysis/orbital_symmetry.py — неприводимые представления орбиталей ORCA с UseSym, которые ORCA не подписала (0.272.0): characters (знаки ψ(R r)/ψ(r) при операциях группы вдоль осей), complete (сверка с метками ORCA и нумерация по виду); с 0.273.0 from_geometry (точечная группа Компаса, оси по Малликену, вырожденные представления), assign_classes, label (что показывает окно орбиталей); с 0.274.0 table — таблица группы из Справочника или из движка симметрии (комплексные пары сведены в вещественные); с 0.275.0 Linear — σ, π, δ … линейных молекул (с 0.277.0 — таблица, как Table, и составные метки); с 0.276.0 составная метка набора случайно вырожденных орбиталей разных видов (5e₁+5e₃); с 0.278.0 group_of — группа молекулы до 1000 атомов (больше 150 — свой быстрый поиск _large, те же группа и матрицы, что у Компаса); с 0.279.0 approximate — метки «≈» по проекциям на группу в пределах 0,3 Å; gto.basis_at — значения всех базисных функций в точках.
azimuth/character_tables.py — таблицы характеров точечных групп (0.267.0; с 0.280.0 — 41 группа: комплексные пары merged/shown, LINEAR): GROUPS, LINEAR, ORDER, order, vector (x, y, z), axial (Rx, Ry, Rz), reduce (разложение представления), text; вкладка «Таблицы характеров» Справочника — handbook_window._characters.
azimuth/group_frequencies.py — характеристические частоты ИК функциональных групп и сдвиги ЯМР ¹H и ¹³C (0.268.0; по таблицам справочника Ланге — с 0.268.1): IR, NMR, SOLVENTS (остаточные сигналы, Fulmer 2010), matching (строки, в чей диапазон попадает число); вкладки «Частоты групп (ИК)» и «Сдвиги ЯМР» Справочника — handbook_window._ir, _nmr.
azimuth/atom_labels.py — атомы с символами («H1», «C3–C8») в полях номеров атомов (0.91.41): label, parse, text.
azimuth/crash_report.py — журнал ошибок и отчёт для автора (0.91.44): record, make_report, install (sys.excepthook, threading.excepthook, сообщения Qt, faulthandler → crash.log), ask_after_crash, save_report_dialog.
azimuth/updates.py — новая версия на GitHub (0.225.0): latest (последний выпуск, тот же, что раздаёт сайт), parse, newer, should_offer, check_later (в фоне при запуске, говорит только о новой версии), check_now («Справка → Проверить обновления…»), offer («Скачать» — раздел «Скачать» сайта, «Что нового», «Позже», «Не напоминать об этой версии»).
azimuth/settings_dialog.py — «Файл → Настройки…» и шестерёнка левой панели (0.91.35): одно окно настроек всей программы (язык и тема, водороды у файлов без H, разделитель и десятичный знак таблиц CSV — field_tables.style_parts / style_code, папка расчётов, сетка и программа Multiwfn); меняется сразу, ключи настроек прежние.
modules/spectrum/wavefunction/multiwfn_cda.py — CDA Дапприха — Френкинга (0.91.40): plan (три расчёта очереди: комплекс — фрагмент 1 первым, фрагменты), run_cda (Multiwfn 16 → 2 → файлы фрагментов → -1 → q), parse_cda (d, b, d − b, r по орбиталям, ECDA); modules/spectrum/views/cda_view.py — окно CDA; Секстант: задача CDA_TASK, start_cda / cda_complete; Компас: show_cda, cda_orbital.
azimuth/tasks.py — фоновые задачи (0.64.4): работа без виджетов в рабочем потоке, ответ — в поток окна через сигнал, устаревший ответ (новый запрос того же ключа, отмена) отбрасывается; Spectrum.open_output_path читает так выводы больше 2 МБ; run_waiting (0.64.5) — орбитали, плотность, −∇²ρ, Δρ, критические точки и срез считаются в рабочем потоке, окно рисуется, окно хода с «Отменой»;
azimuth/projects.py, azimuth/project_actions.py, azimuth/project_navigation.py (с частями project_widgets, project_crystals, project_rows, project_moves, project_saving), azimuth/runtime/ — проекты и расчёты (0.100–0.108): папка проекта с project.sqlite, ProjectSession, попытки, отправка без дублей, очередь одним заданием SLURM, анализ отдельно от расчёта, подстановка оптимизированной геометрии; контракты — docs/architecture/RUNTIME_CONTRACTS.md, для пользователя — docs/features/PROJECTS.md.
azimuth/quill.py — картинки Квил из assets/quill/: окно расчёта по окончании, диалоги «Сохранить изменения перед выходом?», «Заменить структуру?», «Расчёт ещё не закончен…», проверка входного файла, Спектр без результата; question() — QMessageBox.question с Квил вместо значка системы, а подменённый в тестах вызывается как есть (0.63.1); С 0.64.6 — ещё ошибка и остановка расчёта, установка программ, «программа не найдена» (Секстант), пустое поле Компаса, журнал изменений, заставка Атласа при ошибке; Квил закрывает бледные шкалы раздела: подписи со свойством quill, MoleculeView.ornament_cover для пустого поля, AtlasView.ornament_cover (место картинок на странице — window.qcQuillRects) — hub/chrome.py Ornament.opaque_region.
modules/atlas/atlas_v2/quas_atlas/web/assets/js/qcapi.js — с Атласа 0.16.0 (Азимут 0.64.6) ещё пауза анимаций скрытой темы (сообщение оболочки {qcActive}, document.hidden; часы страницы стоят) и подписи осей графиков (жирные, горизонтальная — под серединой оси).
modules/sextant/advice.py — заряд и мультиплетность по молекуле, ядра и память компьютера, рекомендация метода (0.48.0);
modules/compass/view/vtk_view.py — VTK рисует атомы и связи прямо в окне (дочерний QOpenGLWidget VTK под прозрачным слоем с подписями и прочим; 0.53.0);
modules/compass/view/opengl_setup.py — до QApplication: окна программы составляются через OpenGL, если выбрана графика VTK (вызывают hub/launch.py, azimuth/app.py, gui_launcher.py; 0.53.0);
modules/compass/view/vtk_model.py — атомы и связи модели, нарисованные VTK вместо встроенного `raster.py` («Вид → Трёхмерная графика VTK (проба)», тот же контракт render; 0.51.0);
modules/compass/panels/documents.py — вкладки Компаса: несколько структур и результатов, куда открывается результат (0.46.0);
modules/compass/panels/density_drawer.py — орбитали и электронная плотность результата: с 0.63.2 вкладки «Орбитали» (орбитали, ρ, ESP, поверхности) и «QTAIM» (точки, срез) панели результата слева (trajectory_drawer.py; до 0.63.2 — панель справа от модели); инструменты density_view.py (DensityTools, DensityPanel); окно орбиталей Спектра передаёт им работу (0.62.0); trajectory_drawer.py с 0.63.2 — панель результата из четырёх вкладок: «Оптимизация», «Частоты» (колебание движется на модели, trajectory_actions.apply_drawer_page / show_mode_frame / load_result_modes), «Орбитали», «QTAIM»; с 0.91.17 в её заголовке — «Перейти в Спектр» (spectrumRequested → spectrum/workspace.open_spectrum_for, вкладка по SPECTRUM_TABS);
хаб: «Компас · Молекула» (compass) и «Компас · Кристалл» (crystal) — одна страница Studio 0 в двух режимах
(set_compass_mode; hub/registry.py разрешает crystal только на странице 0);
modules/spectrum — парсеры, колебания, траектории, CUBE и страницу результатов; kinetics.py и kinetics_view.py — кинетика механизма по диаграмме (с 0.265.0); reaction.py и reaction_view.py — энергетическая диаграмма реакции из нескольких результатов (0.56.0); density.py и density_view.py — анализ электронной плотности: ∇²ρ, Δρ, критические точки и пути связей QTAIM, срез (0.58.0); номера точек по видам (n1, b1, r1, c1) — density_view.point_labels, подписи на модели — compass/viewer.draw_aim (0.91.17); orca_spectra.py — с 0.90.0 и вращательные силы (ORCA; Gaussian — gaussian._rotatory) и кривая ЭКД cd_curve, вид ЭКД — spectra_view.UVPlot.set_mode; mopac.py — результаты MOPAC: `.out` и `.aux` (0.91.0; входы MOPAC — modules/sextant/inputs.mopac_input, 0.91.5; таблица THERMO — mopac.thermo_table, 0.91.6); mopac_orbitals.py — орбитали MOPAC из `.aux`: слэтеровские функции как гауссовы из sto_fits.py (подгонка — tools/fit_sto.py), сверка с перекрываниями MOPAC (0.91.6); delocalization.py и delocalization_view.py — индексы делокализации и ароматичность циклов (HOMA, FLU, PDI, MCI; Multiwfn, 0.91.25); dos.py и dos_view.py — плотность состояний DOS / PDOS / OPDOS по Малликену, вкладка Спектра (0.91.24); nto.py — натуральные переходные орбитали ORCA: пары из вывода, файл .nto как орбитали (0.91.22); raman.py — активности и интенсивности Рамана (0.90.1; разбор ORCA — vibration_data._raman_rows, вид — vibrations.VibrationPanel.set_kind); analysis/equilibrium.py (0.226.0) — равновесие двух форм: K(T), доли и множители K (суммы по состояниям, σ, зеркальные формы); окно — в views/tools_view.py. analysis/hindered_rotor.py (0.227.0) — заторможенный ротатор по скану двугранного угла: уровни, сумма по состояниям, поправка ΔG.
вкладки UV-Vis и ЯМР — spectra_view.py (чтение и расчёт — orca_spectra.py); «Термохимия» — thermo_view.py
(расчёт RRHO / квази-RRHO — thermo.py), «Сходимость» — convergence_view.py (данные — convergence.py), с 0.38.0.
Орбитали без CUBE — orbitals_view.py (окно), orbital_files.py (Molden, Gaussian .fchk, вывод ORCA),
orbitals.py (выбор нормировки, поля на сетке, запись CUBE), gto.py (гауссовы функции и перекрывания).
Результаты разных программ — outputs.py (распознавание); gaussian.py, xtb.py, psi4.py, с 0.64.0 nwchem.py,
qchem.py и gamess.py (GAMESS (US) и Firefly) и orca.py дают один и тот же orca.Output (поле program).
azimuth содержит общее ядро данных, оформление, хранение проектов и сеанс.
Совместимые импорты старых имён сохраняют существующие тесты и клиентов.
Хаб не копирует молекулу при смене раздела: формы работают с общим сеансом.

## §3 Сценарии
Хаб: `.venv/bin/python main.py`.
Отдельные рабочие окна: `python -m modules.compass`, `python -m modules.sextant`,
`python -m modules.spectrum`, `python -m modules.atlas` из корня программы.
На Windows используйте `.venv\Scripts\python.exe`.
Атлас отдельно открывается без адаптера хаба. Нативные модули имеют отдельные
точки запуска, но требуют общего ядра и окружения «Азимута»: это не четыре
самодостаточных установочных пакета. Перенос данных между разными процессами —
через XYZ/проект/файл результата; живой общий сеанс предоставляется хабом.

## §4 Контракт хаба
hub/modules.json (проверяет hub/registry.py): порядок разделов в панели; у каждого
id ∈ {atlas, compass, crystal, sextant, spectrum} без повторов, непустые title/en/zh/icon,
page — номер страницы Studio 0…2 без повторов, у Атласа null, у crystal — 0 (общая с compass, 0.46.0); файл
assets/navigation/<icon>.svg обязателен. Нарушение — ValueError при запуске.
Атлас (0.160.0) — на сайте: пункт «Атлас» открывает его в браузере (azimuth/site.py,
docs/features/ATLAS.md); 0.161.0: modules/atlas/panel.py и др. удалены. Ctrl+1…5 (на Mac Cmd)
переключают разделы; последний раздел и язык запоминаются. Панель — узкая полоса значков (NARROW),
названия — во всплывающих подсказках; под значком программы — «Назад» / «Вперёд» по истории разделов и тем
Атласа (StandardKey.Back / Forward); во всех разделах — бледные шкалы азимута справа вверху и секстанта слева внизу (Ornament; с 0.245.0 — гироскоп азимута, свет, тени панелей, изолинии главной и стекло панелей: hub/backdrop.py, PanelGlass); выдвижение панели временно выключено (PANEL_EXPANDABLE в
hub/window.py; включённое — панель поверх страницы, щелчок по странице убирает её). Значок программы
в левом верхнем углу открывает главную страницу (HOME): знак «Азимут» с девизом, приветствие Квила, что такое
программа, четыре блока разделов со ссылками, «Продолжить» (последняя тема Атласа, молекула Компаса,
результат Спектра — только названия; ключ hub_atlas_page и Studio.recent); советы Квил с 0.35.0 — на главной
Атласа (web/assets/js/tips.js: по одному на тему, [page, ru, en, zh]); запуск — с главной (или последнего раздела). Во
встроенном Атласе Квил, приветствие и девиз скрыты (setControl('greeting', false)); «О программе» —
окно хаба: девиз, версии программы, Атласа, Компаса, Секстанта и Спектра одной строкой в шапке
(`__version__` модулей; 0.55.0), что такое программа и её разделы, автор и связь, как сослаться на Атлас,
«Руководство» (docs/manual/<язык>.md; с 0.55.0 — вкладка на каждый раздел «## …») и «Журнал изменений»
(записки Квил docs/journal/<язык>.md; с 0.55.0 — вкладки «Программа», «Атлас», «Компас», «Секстант», «Спектр»:
записи раздела стоят под «### <раздел>» внутри версии, общие — сразу под «## <версия>»; к «Атласу»
добавляется его технический журнал без строк «Правки внесла»; технический CHANGELOG.md остаётся в папке программы).
Над Компасом, Секстантом и Спектром — шапка хаба: значок раздела, знак «Азимут», черта, название раздела.
Язык (RU / EN / 中文) выбирается в панели: он меняет подписи панели, язык Атласа и разделов
Компас, Секстант, Спектр (azimuth/i18n.py: tr() для текстов, locale/en.json и zh.json; смена на ходу —
retranslate по виджетам; значения-ключи списков — combo_key / set_combo_key).
Дерево тем курса — собственное меню Атласа и видно только в нём.

## §5 Реализация
Переключение: снимок текущего раздела плавно гаснет поверх нового (180 мс).
workspace.py в каждом нативном модуле владеет методами своей страницы;
у Компаса часть методов вынесена в примеси (mixins), которые наследует CompassWorkspace:
layout.py (построение страницы), constraint_actions.py (0.108.16: ConstraintTool — часть окна со своим портом, не примесь; правила — modules/compass/constraints.py), pictures.py, selection_actions.py,
symmetry_actions.py, trajectory_actions.py, naming_actions.py (кнопка IUPAC: iupac.py, pubchem.py),
property_actions.py (свойства из расчёта на модели: result_overlay.py; чтение — modules/spectrum/readers/orca_properties.py);
overlay_actions.py (наложение другой структуры для сравнения, атомы в любом порядке: overlay.py — сопоставление
венгерским методом и выравнивание Кабша; docs/features/GEOMETRY_COMPARISON.md); fragment_actions.py (свои фрагменты:
user_fragments.py — вырезание группы в систему координат встроенных фрагментов, файл JSON; хранятся в настройках
программы, группа «Мои фрагменты» меню «Фрагмент», экспорт и импорт); torsion_actions.py (окно «Вращение вокруг
связи»: двугранный угол, поворот на угол, протяжка мышью, перебор конформеров в панель шагов или XYZ; геометрия —
torsion.py); scheme_actions.py («Вид → Схема отображения»: готовые и свои схемы — модель, связи, подписи,
проекция, оси, размер атомов, цвета элементов (палитры «Азимут», Jmol, оттенки серого и свои цвета), фон,
сетка; данные и проверка — schemes.py); crystal_actions.py (файлы CIF: окно «Кристалл», ячейка и блок ячеек,
рёбра ячейки на модели; чтение CIF, симметрия и построение — crystal.py; с 0.110–0.117: разбор операций,
группа, Z, целые молекулы, элементы симметрии, коэффициент упаковки, полиэдры — crystal_symmetry.py; контакты и
сеть водородных связей — crystal_contacts.py, графы-наборы — crystal_graphsets.py, кольца и π–π-стопки — crystal_rings.py, диапазон и окраска по симметрии — crystal_packing.py; срез между плоскостями (hkl) — crystal_slice.py; точечные дефекты в суперячейке — crystal_defects.py и defects_window.py; адсорбция на пластине — crystal_adsorption.py и adsorption_window.py; контакт пары элементов — crystal_motifs.py и motif_window.py; эллипсоиды смещений — crystal_adp.py; с 0.118.0: группа по символу
или номеру — space_groups.py, порошковая дифрактограмма — powder.py и окно powder_window.py; таблицы — chemistry/data,
генератор tools/make_crystal_tables.py);
trajectory_actions.py и trajectory_drawer.py показывают и точки сканов ППЭ и путь IRC (чтение — modules/spectrum/readers/orca_scan.py);
виджеты — widgets.py;
Studio собирает их и общие операции. Общие модели Molecule/Calculation пока
сохраняются в azimuth/core.py. Научные формулы при переносе не изменялись.

## §6 Ограничения
Модули независимо запускаются и редактируются по папкам, но разделяют ядро,
ресурсы, зависимости и интерфейс сеанса. Изоляция установки/плагинный API —
отдельная будущая задача. Старые ключи QSettings сохранены ради настроек пользователя.
Исходный Атлас и его архивы автора перемещаются вместе, содержимое не меняется.

## §7 Проверки
Регрессионные тесты прежних функций; tests/hub/test_hub_registry.py, tests/hub/test_hub.py,
tests/atlas/test_atlas_*.py; gui_launcher.py --check; настоящее окно
с четырьмя маршрутами, отсутствием тем курса вне Атласа, возвратом к геометрии
и переходом кнопкой из Компаса к Секстанту. Итоги фиксируются в CHANGELOG.md.

## §8′ Устойчивость
Неподдерживаемый маршрут не управляет редактором. При переключении сохраняются
проект и undo, скрытая анимация останавливается. Перед выходом действует общий
диалог сохранения. Резервные версии — в Backups рядом с папкой программы; остаются три последние.

## Обновление 0.14.2

Актуальная точка входа — `modules/atlas/QuAS_Атлас_сайт/index.html`
(Атлас 0.80); путь определён в `modules/atlas/paths.py`. Относительные
ссылки тем и иллюстраций разрешаются внутри папки сайта. Старый единый HTML
сохранён как материал автора, но приложение его не загружает. При резервном
копировании вместе с кодом сохраняется вся рабочая папка сайта.

## Обновление 0.17.0

Атлас v2 (расчёты на Python, локальный сервер) заменил сайт 0.80. Хаб больше не
встраивается в HTML Атласа: у него своя панель, а Атлас стал таким же разделом,
как остальные. Прежние hub/desktop.js и мост состояния удалены; см. docs/features/ATLAS.md.
modules/sextant/molecule_card.py — маленькая модель структуры в Секстанте (MoleculeThumb, поворот мышью), 0.64.6; modules/sextant/estimate.py — примерное время расчёта (базисные функции, метод, задача, процессы), 0.64.6.
docs/ARCHITECTURE.md — схема программы, контракты между частями, договорённости и пакеты работ для деления между разработчиками (0.64.7).
modules/compass/view/quill_hint.py — Квил с облачком-подсказкой в пустом поле Компаса (карандаш и папка — кнопки), 0.64.7.
docs/art/QUAIL_ATLAS_ART.md — задание на картинки Квил для новых тем Атласа (0.64.7).
docs/features/MULTIWFN.md — план анализа волновой функции в Multiwfn (0.70; ещё не начато).
