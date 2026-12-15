"""What the output of a running or finished calculation says (moved from modules/sextant/runner.py, 0.315.1 — the split
of large files): the optimization cycles and the last energy (progress), the stages passed (MILESTONES, milestones,
OutputProgress — counted as the output grows), the problems recognised in it with their explanations (PROBLEMS,
diagnose, problem_keys, crest_window_broken) and the mark of a normal end of each program (finished_normally). The
names stay importable from runner (runner.progress, runner.PROBLEMS…).
"""

import os
from pathlib import Path
import re

from modules.sextant.inputs import KINDS, crest_arguments, input_files, validate_xtb, xcontrol, xtb_arguments, xtb_preview  # noqa: F401
from azimuth.i18n import tr


def progress(kind, text, folder=None):
    """(optimization cycles so far, last energy in hartree or None)."""
    if kind == 'orca':
        cycles = len(re.findall(r'GEOMETRY OPTIMIZATION CYCLE', text))
        energies = re.findall(r'FINAL SINGLE POINT ENERGY\s+(-?\d+\.\d+)', text)
        if not cycles and 'DE(CIS)' in text:
            # after TD-DFT ORCA 6 prints as the FINAL SINGLE POINT ENERGY the total energy of the root followed, «E(tot)»
            # (tests/data/orca601/h2o_tddft.out: −76.0408 of root 1; the ground state −76.3210): for a spectrum the
            # energy of the molecule is that of the SCF. An optimization of an excited state goes on minimizing E(tot)
            # and keeps it.
            energies = re.findall(r'^Total Energy\s+:\s+(-?\d+\.\d+) Eh', text, re.M) or energies
    elif kind == 'gaussian':
        cycles = len(re.findall(r'Step number\s+\d+', text))
        energies = re.findall(r'SCF Done:\s+E\(\S+\)\s+=\s+(-?\d+\.\d+)', text)
    elif kind == 'psi4':
        # an optimization step ends with the header of OPTKING; the energies of the displaced geometries of the
        # frequencies (FINDIF, 13 for water) are not cycles (tests/data/psi4/water_optfreq_psi4-1.11.out: 3 steps,
        # 16 energies)
        energies = re.findall(r'@\S+ Final Energy:\s+(-?\d+\.\d+)', text)
        cycles = len(re.findall(r'OPTKING \d+(?:\.\d+)*: for geometry optimizations', text))
    elif kind == 'mopac':  # «CYCLE: 3 … HEAT: -57.79960» — a heat of formation, not a hartree energy: None
        return len(re.findall(r'^\s*CYCLE:\s+\d+', text, re.M)), None
    elif kind == 'gamess':  # GAMESS 2017 (tests/data/gamess)
        cycles = len(re.findall(r'BEGINNING GEOMETRY SEARCH POINT NSERCH=', text))
        energies = re.findall(r'FINAL \S+ ENERGY IS\s+(-?\d+\.\d+)', text)
    elif kind == 'nwchem':  # NWChem 7.0 (tests/data/nwchem)
        cycles = len(re.findall(r'^\s+Step\s+\d+\s*$', text, re.M))
        energies = re.findall(r'Total (?:DFT|SCF) energy =\s+(-?\d+\.\d+)', text)
    elif kind == 'dftbplus':  # DFTB+ (0.360.0): the steps of an optimization; the displaced points of the frequencies
        # are renamed by the script of Sextant («Displaced point», modules/sextant/dftb_inputs.py)
        cycles = len(re.findall(r'^\*\*\*\s+Geometry step:', text, re.M))
        energies = re.findall(r'^Total Energy:\s+(-?\d+\.\d+) H', text, re.M)
    elif kind in ('pyscf', 'sparrow', 'veloxchem', 'gpaw', 'siesta', 'aimnet2'):  # the records of the scripts of Sextant (pyscf, sparrow, veloxchem)
        cycles = len(re.findall(r'^@@AZIMUTH \{"kind": "step"', text, re.M))
        energies = re.findall(r'^@@AZIMUTH \{"kind": "(?:step|energy)".*?"energy": (-?\d+\.\d+(?:[eE][-+]?\d+)?)', text, re.M)
    else:
        log = ''
        if folder is not None:
            try:
                log = (Path(folder) / 'xtbopt.log').read_text(encoding='utf-8', errors='replace')
            except OSError:
                log = ''
        energies = re.findall(r'energy:\s*(-?\d+\.\d+)', log)
        cycles = len(energies)
        if not energies:
            energies = re.findall(r'TOTAL ENERGY\s+(-?\d+\.\d+)', text)
    return cycles, (float(energies[-1]) if energies else None)


# the stages of a calculation shown in its window as they are passed: key -> (text, markers by program).
# A stage is passed when one of its markers first appears in the output (ASSUMPTION: the lines of ORCA 5/6,
# Gaussian 16, Psi4 1.7 and xtb 6 as printed by default).
MILESTONES = (
    # more of the way — the input read and the basis built, the first guess, the gradient, the Hessian
    ('setup', 'Входной файл прочитан, базис построен', {
        'gamess': ('ATOMIC BASIS SET',), 'nwchem': ('Basis "ao basis"',),  # tests/data
        'mopac': ('CARTESIAN COORDINATES',),  # MOPAC 23.2.5
        'orca': ('BASIS SET INFORMATION',), 'gaussian': ('Standard basis:', 'General basis read from cards'),
        'psi4': ('Basis Set: ',), 'xtb': ('Calculation Setup',)}),
    ('guess', 'Начальное приближение готово', {
        'orca': ('INITIAL GUESS', 'Initial guess'), 'gaussian': ('Initial guess',),
        'psi4': ('Generating guess',), 'xtb': ('SCC iterations',)}),
    ('scf', 'Самосогласованное поле сошлось', {
        'gamess': ('DENSITY CONVERGED',), 'nwchem': ('Total DFT energy =', 'Total SCF energy ='),
        # MOPAC 23.2.5 prints «SCF FIELD WAS ACHIEVED» only at the end of an optimization, after «GEOMETRY OPTIMISED»;
        # its first «CYCLE:» is the SCF of the first geometry done
        'mopac': ('SCF FIELD WAS ACHIEVED', ' CYCLE:'),
        'orca': ('SCF CONVERGED AFTER',), 'gaussian': ('SCF Done:',),
        'psi4': ('Energy and wave function converged',), 'xtb': ('convergence criteria satisfied after',)}),
    ('opt', 'Геометрия оптимизирована', {
        'gamess': ('EQUILIBRIUM GEOMETRY LOCATED',), 'nwchem': ('Optimization converged',),
        'mopac': ('GEOMETRY OPTIMISED',),  # MOPAC 23.2.5
        'orca': ('THE OPTIMIZATION HAS CONVERGED',), 'gaussian': ('Optimization completed.', 'Stationary point found.'),
        # Psi4 1.11 (OPTKING 3) prints «Final optimized geometry and variables» into the output, «Optimization is
        # complete!» to the screen (tests/data/psi4/water_optfreq_psi4-1.11.out)
        'psi4': ('Optimization is complete!', 'Final optimized geometry and variables'),
        'xtb': ('GEOMETRY OPTIMIZATION CONVERGED',)}),
    ('gradient', 'Градиент посчитан (силы на атомах)', {
        'orca': ('CARTESIAN GRADIENT',), 'gaussian': ('Forces (Hartrees/Bohr)',), 'psi4': ('-Total Gradient:',)}),
    ('hessian', 'Гессиан посчитан', {
        'orca': ('ORCA SCF HESSIAN', 'NUMERICAL HESSIAN'), 'gaussian': ('Force constants in Cartesian coordinates',),
        'psi4': ('Computing Second Derivatives',), 'xtb': ('Numerical Hessian',)}),
    ('neb', 'Путь реакции найден', {'orca': ('THE NEB OPTIMIZATION HAS CONVERGED', 'NEB-CI HAS CONVERGED')}),
    # ORCA 6.0.1 prints it after each direction (tests/data/orca601/irc_hcn)
    ('irc', 'Путь IRC дошёл до минимума', {'orca': ('THE IRC HAS CONVERGED',)}),
    ('freq', 'Частоты колебаний посчитаны', {
        'gamess': ('FREQUENCIES IN CM**-1',), 'nwchem': ('Vibrational analysis',),
        'mopac': ('DESCRIPTION OF VIBRATIONS',),  # MOPAC 23.2.5
        'orca': ('VIBRATIONAL FREQUENCIES',), 'gaussian': ('Harmonic frequencies',),
        'psi4': ('Harmonic Vibrational Analysis',), 'xtb': ('vibrational frequencies',)}),
    ('thermo', 'Термохимия посчитана', {
        'gamess': ('THERMOCHEMISTRY AT T=',),
        'nwchem': ('Zero-Point correction to Energy',),  # NWChem 7.3.0 (tests/data/nwchem/water_optfreq…)
        'mopac': ('CALCULATED THERMODYNAMIC PROPERTIES',),  # MOPAC 23.2.5
        'orca': ('THERMOCHEMISTRY AT',), 'gaussian': ('- Thermochemistry -',),
        'psi4': ('Thermochemistry Components',), 'xtb': ('THERMODYNAMIC',)}),
    ('excited', 'Возбуждённые состояния найдены', {
        'gamess': ('SUMMARY OF TDDFT RESULTS',), 'nwchem': ('Root   1',),
        'orca': ('TD-DFT/TDA EXCITED STATES', 'TD-DFT EXCITED STATES', 'CIS-EXCITED STATES'),
        'gaussian': ('Excitation energies and oscillator strengths',), 'psi4': ('Excitation Energy',)}),
    ('nmr', 'Экранирование ЯМР посчитано', {
        'orca': ('CHEMICAL SHIELDING SUMMARY',), 'gaussian': ('SCF GIAO Magnetic shielding tensor',)}),
    ('charges', 'Заряды на атомах посчитаны', {
        'orca': ('MULLIKEN ATOMIC CHARGES',), 'gaussian': ('Mulliken charges',), 'psi4': ('Mulliken Charges',)}),
)


# what went wrong — a marker in the output (by program) -> what it is and what it may come from. ASSUMPTION:
# the messages of ORCA 5/6, Gaussian 16, Psi4 1.7, xtb 6 as they print them; the first ones found are shown.
CREST_ZERO_WINDOW = 'sorting energy window (EWIN)   :    0.0000 '  # CREST 3.0.2 on macOS


def crest_window_broken(text):
    """CREGEN of this CREST sorted with an energy window of 0 (crest-lab/crest#431)."""
    return CREST_ZERO_WINDOW in (text or '')


PROBLEMS = (
    # ORCA 6.1.1 on a student's Windows 11 (2026-12-03): «Unable to open file CH4_B3LYP_def2-SVP.SHARK.KPRSCR.tmp in
    # TMatrix<T>::Store», orca_startup_mpi.exe 0xc0000409 — the folder of the calculation in «Документы», where
    # «Контролируемый доступ к папкам» of Defender lets no unknown program write; first, so that the MPI failure that
    # follows is not taken for the cause
    ({'orca': ('Unable to open file',)},
     'ORCA не может записать свои файлы в папку расчёта.',
     'Программе расчёта запрещено писать в эту папку. На Windows так бывает в «Документах» и на «Рабочем столе», '
     'когда включён «Контролируемый доступ к папкам» Защитника. Выключите его («Безопасность Windows → Защита от '
     'вирусов и угроз → Защита от программ-шантажистов») или выберите в «Настройках» папки проектов и расчётов вне '
     '«Документов», например C:\\Azimuth\\Projects и C:\\Azimuth\\Calculations. Ещё причина — нет места на диске.'),
    # ORCA 6.1.1 (Windows run of 2026-11-02) stops an excited-state optimization with B3LYP at once (code 55):
    # «Third functional derivative of a B88 exchange-containing functional requested ... not available natively ...
    # use the LibXC version». ORCA 6.0.1 ran the same input. With «! LibXC(B3LYP)» ORCA 6.1.1 converged in 7 cycles to
    # E(tot) −114.218020 hartree (ORCA 6.0.1, native B3LYP: −114.218015) — the same functional (LibXC ID 475, VWN5).
    ({'orca': ('Third functional derivative', 'not available natively with ORCA')},
     'ORCA не считает оптимизацию возбуждённого состояния с этим функционалом.',
     'Градиент TD-DFT с B3LYP и другими функционалами на обмене B88 ORCA 6.1 считает только через библиотеку LibXC. '
     'В открытом входном файле замените B3LYP на LibXC(B3LYP) — это тот же B3LYP (с VWN5, как в ORCA), — или выберите PBE0.'),
    # CREST 3.0.2 of conda-forge on macOS keeps the energy window of CREGEN at 0 whatever --ewin says
    # (crest-lab/crest#431; tests/data/crest): one conformer is left after any search. CREST 2.12 sorts right.
    ({'crest': (CREST_ZERO_WINDOW,)},
     'CREST отбросил все конформеры, кроме самого низкого.',
     'Это ошибка CREST 3.0.2 на macOS (crest-lab/crest#431): окно энергий сортировки CREGEN всегда 0, флаг --ewin не '
     'действует. Переустановите CREST: «Расчёт → Установить программы для расчёта…» ставит на Mac CREST 2.12.'),
    # ORCA 6.0.1, NEB-CI of HCN → HNC from the two linear structures (2026-11-22): the initial path is interpolated
    # with IDPP, which cannot take the hydrogen through the carbon — «idpp failed to converge», code 64, in 2 s. With
    # the hydrogen moved 0.12 Å off the axis in both ends the same task runs (barrier 47 kcal/mol)
    ({'orca': ('idpp failed to converge', 'idpp initial path was unable to converge')},
     'ORCA не построил начальный путь реакции (NEB).',
     'Путь между начальной и конечной структурой строится интерполяцией, и она не сошлась: структуры слишком далеки '
     'друг от друга или атом по прямой проходит сквозь другой атом (как H в HCN → HNC, если обе молекулы строго '
     'линейны). Сдвиньте этот атом в обеих структурах в ту сторону, где он пойдёт, или возьмите конечную структуру '
     'ближе к начальной.'),
    # ORCA 6.0.1, «! XTB2» with neither otool_xtb next to ORCA nor XTBEXE: «otool_xtb not available. Trying xtb instead
    # ... failed!», code 52 (tests/data/orca601/xtb_neb_hcn). Sextant sets XTBEXE itself (xtb_for_orca); this is for an
    # input run elsewhere or a server without xtb
    ({'orca': ('Please set the XTBEXE environment variable',)},
     'ORCA не нашла программу xtb для метода GFN2-xTB.',
     'Метод «XTB2» считает программа xtb, а ORCA только управляет расчётом. На этом компьютере поставьте xtb через '
     '«Расчёт → Установить программы для расчёта…»; на сервере xtb должна быть в PATH или задана переменной XTBEXE.'),
    ({'mopac': ('GEOMETRY IN ERROR',)},  # MOPAC 23.2.5: «ATOMS 3 AND 2 ARE SEPARATED BY 0.1487 ANGSTROMS»
     'MOPAC не стал считать: два атома слишком близко друг к другу.',
     'Расстояние между какими-то двумя атомами меньше 0,8 Å (в конце вывода MOPAC названы их номера и расстояние) — '
     'обычно это наложившиеся при построении атомы. Раздвиньте или удалите лишний атом в Компасе; «Выровнять '
     'геометрию» исправляет такие структуры.'),
    # MOPAC 23.2.5, «Частоты и термохимия» (FORCE) of water built from SMILES, not optimized: the gradient norm 16 is
    # over its limit of 10 — no frequencies, and still «JOB ENDED NORMALLY», code 0 (the matrix, 2026-11-23)
    ({'mopac': ('GRADIENT IS TOO LARGE TO ALLOW THE FORCE MATRIX',)},
     'MOPAC не стал считать частоты: геометрия не оптимизирована.',
     'Частоты считаются в минимуме энергии (или в переходном состоянии), а здесь градиент слишком велик — MOPAC сам '
     'не оптимизирует. Выберите задачу «Оптимизация + частоты» или сначала оптимизацию, а частоты — на её '
     'геометрии.'),
    # Gaussian 16 stops at once when two atoms are closer than 0.5 Å: «Small interatomic distances encountered» and
    # then «Error termination via Lnk1e in l202.exe» (that is also the marker of an input error, so this comes first)
    ({'gaussian': ('Small interatomic distances encountered',)},
     'Два атома слишком близко друг к другу.',
     'Обычно атомы наложились при построении. Раздвиньте или удалите лишний атом в Компасе; «Выровнять геометрию» '
     'исправляет такие структуры.'),
    ({'orca': ('SCF NOT CONVERGED', 'The SCF is NOT converged', 'SCF not fully converged'),
      'gaussian': ('Convergence failure -- run terminated',), 'psi4': ('SCFConvergenceError', 'Could not converge SCF'),
      'xtb': ('Self consistent charge iterator did not converge', 'SCC is not converged'),
      'nwchem': ('Calculation failed to converge',)},  # NWChem 7.3.0 («dft energy failed» follows), 2026-11-22
     'Самосогласованное поле (SCF) не сошлось.',
     'Трудная электронная структура (переходные металлы, радикалы, близкие по энергии орбитали) или неудачная '
     'геометрия. Включите «Трудная сходимость» в «Дополнительных настройках», проверьте заряд и мультиплетность, '
     'начните с геометрии получше (Компас → «Выровнять геометрию»).'),
    ({'orca': ('The optimization did not converge', 'OPTIMIZATION DID NOT CONVERGE',
               'The optimization has not yet converged'),  # ORCA 6.0.1 (MaxIter reached, it ends normally)
      'gaussian': ('Number of steps exceeded', 'Optimization stopped'), 'psi4': ('OptimizationConvergenceError',),
      'xtb': ('FAILED TO CONVERGE GEOMETRY OPTIMIZATION',),
      'nwchem': ('Failed to converge in maximum number of steps',)},  # NWChem 7.3.0, driver maxiter reached
     'Оптимизация геометрии не сошлась за отведённые циклы.',
     'Увеличьте «Предел циклов» или начните снова с последней геометрии (шаги — в Компасе, «Взять эту геометрию»); '
     'для мягких молекул помогает точный гессиан в начале.'),
    # ORCA 6.0.1 on an excited-state optimization with TPSSh (the user's run): it stops before the
    # SCF — no excited-state gradients for meta-GGA functionals given as a keyword
    ({'orca': ('Meta-GGA functionals can only be used in combination with the excited-state gradient',)},
     'ORCA не считает градиенты возбуждённых состояний с мета-GGA функционалом.',
     'TPSS, TPSSh, r2SCAN и M06-2X не годятся для «Оптимизации возбуждённого состояния» в ORCA — возьмите CAM-B3LYP, '
     'PBE0 или B3LYP.'),
    ({'orca': ('Not enough memory', 'Please increase MaxCore', 'not enough memory'),
      'gaussian': ('galloc: could not allocate memory', 'Out-of-memory', 'could not allocate memory'),
      'psi4': ('MemoryError', 'not enough memory', 'set_memory(): Requested'),  # the last: less than 250 MiB asked
      'xtb': ('memory allocation failed',),
      'nwchem': ('insufficient resources',)},  # NWChem 7.3.0: «mp2_grad:insufficient resources» (benzene, 100 MB)
     'Не хватило памяти.',
     'Увеличьте «Память / процесс» (ORCA: %maxcore) или уменьшите число процессов; для большого базиса нужна память.'),
    ({'orca': ('UNRECOGNIZED OR DUPLICATED KEYWORD', 'INPUT ERROR', 'Unknown identifier'),
      'gaussian': ('Error termination via Lnk1e in', 'QPErr --- A syntax error'), 'psi4': ('SyntaxError',),
      'xtb': ('Invalid input', 'input error')},
     'Ошибка во входном файле.',
     'Неизвестное ключевое слово или неверная строка — обычно после правки файла руками. «Собрать файл заново по '
     'настройкам» вернёт собранный Секстантом.'),
    ({'orca': ('There are no basis functions', 'BASIS SET NOT AVAILABLE', 'has no basis functions', 'no basis set'),
      'gaussian': ('Atomic number out of range for',), 'psi4': ('BasisSetNotFound',)},
     'Базиса нет для одного из элементов.',
     'Выбранный базис не определён для какого-то атома (например, Попла — для тяжёлых элементов). Возьмите def2-SVP, '
     'def2-TZVP или релятивистский базис.'),
    ({'orca': ('multiplicity', 'Multiplicity'), 'gaussian': ('The combination of multiplicity',),
      'psi4': ('Inconsistent or unspecified chg/mult', 'charge and multiplicity')},
     'Заряд и мультиплетность не подходят к молекуле.',
     'Чётное число электронов — нечётная мультиплетность (1, 3…), нечётное — чётная (2, 4…). Проверьте их в '
     '«Дополнительных настройках → Электронное состояние».'),
    ({'orca': ('mpirun', 'ORTE', 'MPI_ABORT', 'PMIX', 'MPI_Init', 'OPAL ERROR', 'MPI_ERRORS_ARE_FATAL'),
      'gaussian': (), 'psi4': ()},
     'Сбой параллельного запуска (MPI).',
     'ORCA с несколькими процессами запускается через Open MPI, и часть процессов не запустилась (в выводе — «An '
     'error occurred in MPI_Init», «OPAL ERROR»). Чаще всего помогает меньше процессов (на сервере — не больше 16) '
     'или другая версия Open MPI в строках окружения сервера; на одном процессе MPI не нужен.'),
    ({'orca': ('No space left on device',), 'gaussian': ('Erroneous write', 'No space left on device'),
      'psi4': ('No space left on device',), 'xtb': ('No space left on device',)},
     'Закончилось место на диске.',
     'Временные файлы расчёта заняли диск: освободите место в папке расчётов или выберите другую папку.'),
)


KILLED = 'Программу остановила система.'  # the key of the problem told by the exit code alone


def diagnose(kind, text, code=None):
    """[(what, why)] — the problems recognised in the output (at most two), or the code when nothing is."""
    return [(tr(what), tr(why)) for what, why in problem_keys(kind, text, code)]


def problem_keys(kind, text, code=None):
    """As diagnose, with the texts not translated — what is the key of the problem (its text in PROBLEMS, or
    KILLED): the doctor of a calculation (modules/sextant/doctor.py) knows a remedy by it."""
    def tr(value):  # the keys, not their translations (diagnose translates)
        return value

    found = []
    tail = text[-400_000:] if text else ''
    for markers, what, why in PROBLEMS:
        if kind == 'orca' and what.startswith('Заряд'):
            # «multiplicity» is printed in every ORCA output: only a line that says it is wrong (before, any
            # «Error» elsewhere in the tail, as in an unconverged optimization of ORCA 6.0.1, made it a false alarm)
            if re.search(r'(?im)^.*(error|impossible).*multiplicity|^.*multiplicity.*(impossible|error)', tail):
                found.append((tr(what), tr(why)))
            if len(found) == 2:
                break
            continue
        if kind == 'orca' and what.startswith('Оптимизация геометрии'):
            # ORCA 6 prints «The optimization has not yet converged» after every cycle but the last, so since
            # 0.89.20 every converged optimization was said to be unconverged; now only without HURRAY after that line
            last = max((tail.rfind(m) for m in markers['orca']), default=-1)
            done = max(tail.rfind('THE OPTIMIZATION HAS CONVERGED'), tail.rfind('HURRAY'))
            # the line of every unfinished cycle says nothing when
            # the run broke in the middle (MPI, memory…) — the cycles ran out only when ORCA said so or ended normally
            said = any(m in tail for m in ('The optimization did not converge', 'OPTIMIZATION DID NOT CONVERGE'))
            if said or (last >= 0 and done < last and 'ORCA TERMINATED NORMALLY' in tail):
                found.append((tr(what), tr(why)))
            if len(found) == 2:
                break
            continue
        if kind == 'orca' and what.startswith('Сбой параллельного') and found:
            # a parallel ORCA that stops for any reason ends with «mpirun detected that one or more processes exited»
            # and «Calling Command: mpirun …»: after an SCF that did not converge the output was also said to have an
            # MPI failure, with «Повторить на одном процессе» (ORCA 6.0.1, 2026-11-22). MPI is the problem only when
            # nothing else is
            continue
        if any(m in tail for m in markers.get(kind, ())):
            found.append((tr(what), tr(why)))
        if len(found) == 2:
            break
    if not found and code is not None and (code in (137, 9) or (code < 0 and code != -15)):
        found.append((KILLED,
                      tr('Чаще всего — нехватка памяти (процесс убит) или завершение сеанса; уменьшите память или процессы.')))
    return found


def milestones(kind, text):
    """The stages passed so far, in the order they appear in the output: [(key, text)]."""
    found = []
    for key, name, markers in MILESTONES:
        places = [text.find(m) for m in markers.get(kind, ())]
        places = [p for p in places if p >= 0]
        if places:
            found.append((min(places), key, name))
    return [(key, name) for _, key, name in sorted(found)]


class OutputProgress:
    """The progress of a running calculation read as its output grows — only the lines added since the last
    look (the window read the last 4 MB of the output every second; a long ORCA optimization or a frequency run
    is tens of MB, and the cycles were counted only in those 4 MB). The cycles, the last energy and the stages
    (progress, milestones) are summed over whole lines; a line still being written waits for its end. An output
    that became shorter (written again) is read again from its start."""

    BLOCK = 8_000_000  # the most read in one look

    def __init__(self, spec):
        self.spec = spec
        self.reset()

    def reset(self):
        self.offset, self.cycles, self.energy, self.stages, self.seen = 0, 0, None, [], False
        self._identity = None

    def update(self):
        """(cycles, energy, stages [(key, text)]) after reading what was added."""
        path = self.spec.output
        try:
            stat = os.stat(path)
        except OSError:
            return self.cycles, self.energy, self.stages
        if stat.st_size < self.offset or (self._identity is not None and stat.st_ino != self._identity):
            self.reset()
        self._identity = stat.st_ino
        if stat.st_size > self.offset:
            try:
                with open(path, 'rb') as f:
                    f.seek(self.offset)
                    data = f.read(self.BLOCK)
            except OSError:
                data = b''
            end = data.rfind(b'\n') + 1  # whole lines only (a UTF-8 character never contains a newline byte)
            if end == 0 and len(data) >= self.BLOCK:
                end = len(data)  # one line longer than a block
            if end:
                self.offset += end
                self.seen = True
                self._add(data[:end].decode('utf-8', errors='replace'))
        if self.spec.kind not in _CHUNKED:  # xtb: the cycles and the energies are in its own log
            cycles, energy = progress(self.spec.kind, '', self.spec.folder)
            if cycles:
                self.cycles, self.energy = cycles, energy
        return self.cycles, self.energy, self.stages

    def _add(self, text):
        cycles, energy = progress(self.spec.kind, text) if self.spec.kind in _CHUNKED else (0, progress(
            self.spec.kind, text)[1])
        self.cycles += cycles
        if energy is not None:
            self.energy = energy
        known = {key for key, _ in self.stages}
        self.stages += [(key, name) for key, name in milestones(self.spec.kind, text) if key not in known]


_CHUNKED = ('orca', 'gaussian', 'psi4', 'mopac', 'gamess', 'nwchem', 'pyscf', 'dftbplus', 'sparrow', 'veloxchem', 'gpaw', 'siesta', 'aimnet2')  # their cycles and energies are counted in the output itself


def finished_normally(kind, text, code):
    if code != 0:
        return False
    if kind == 'orca':
        return 'ORCA TERMINATED NORMALLY' in text
    if kind == 'gaussian':
        return 'Normal termination of Gaussian' in text and 'Error termination' not in text
    if kind == 'psi4':
        return 'Psi4 exiting successfully' in text
    if kind == 'crest':
        return 'CREST terminated normally' in text
    if kind == 'mopac':  # MOPAC 23.2.5 (tests/data/mopac)
        # two atoms too close: MOPAC computes nothing and still ends with «JOB ENDED NORMALLY», code 0 — the
        # calculation was shown as done, without an energy (water with H···H 0.15 Å, 2026-11-22)
        return 'JOB ENDED NORMALLY' in text and 'GEOMETRY IN ERROR' not in text and 'GRADIENT IS TOO LARGE TO ALLOW THE FORCE MATRIX' not in text
    if kind == 'gamess':  # the marks of the reader (modules/spectrum/readers/gamess.py)
        return bool(re.search(r'EXECUTION OF (?:GAMESS|FIREFLY) TERMINATED NORMALLY', text))
    if kind == 'nwchem':  # modules/spectrum/readers/nwchem.py
        return bool(re.search(r'^\s*Total times\s+cpu:', text, re.M))
    if kind in ('pyscf', 'dftbplus', 'sparrow', 'veloxchem', 'gpaw', 'siesta', 'aimnet2', 'mace'):  # the last record of the script of Sextant
        return '@@AZIMUTH {"kind": "done"}' in text
    if kind == 'qe':  # every run of pw.x and dos.x ends «JOB DONE.»; an error is a block of «%»
        return 'JOB DONE.' in text and '%%%%%%%%%%' not in text
    if kind == 'cp2k':
        return 'PROGRAM ENDED AT' in text and '[ABORT]' not in text
    return 'normal termination' in text or 'finished run' in text
