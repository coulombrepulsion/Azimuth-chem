"""What the parts of the crystal window share: the units, the headers of the steps, the notes of the programs, the
names of the tasks and the lines of the phonons.

Split off modules/compass/actions/qe_window.py (0.222.29).
"""

from azimuth.i18n import tr


RY_EV = 13.605693122994  # eV per Ry (CODATA 2018)
HEADER = '# ---- {} ({}) ----'  # a step in the shown file
NOTES = {  # under the settings, by the program
    'qe': 'Периодический расчёт ячейки кристалла плоскими волнами (pw.x, псевдопотенциалы SSSP efficiency для PBE или '
          'PBEsol, обрезки — из их таблицы). Считается одна ячейка файла, не блок на экране.',
    'cp2k': 'CP2K: гауссовы базисы MOLOPT и плоские волны для плотности (GPW) с псевдопотенциалами GTH или GFN1-xTB, '
            'расчёт в Γ-точке — для ячеек от ~10 Å (молекулярные кристаллы); маленькую ячейку считайте в суперячейке.',
    'gpaw': 'GPAW: PAW и плоские волны (функционалы PBE и LDA), k-точки по шагу сетки; энергия, давление, оптимизация '
            'атомов и ячейки.',
    'siesta': 'SIESTA: псевдопотенциалы PseudoDojo и численные атомные орбитали DZP (PBE), k-точки по шагу сетки; '
              'энергия, давление, оптимизация атомов и ячейки.'}
# the programs of a crystal (0.368.0: GPAW, 0.369.0: SIESTA): the name shown and the output of a run
PROGRAM_NAMES = {'qe': 'Quantum ESPRESSO', 'cp2k': 'CP2K', 'gpaw': 'GPAW', 'siesta': 'SIESTA'}
OUTPUTS = {'qe': 'pw.out', 'cp2k': 'cp2k.out', 'gpaw': 'gpaw.out', 'siesta': 'siesta.out'}
# the programs run as a Python script that prints the records of readers/gpaw_crystal: (module, function of the script)
SCRIPTED = {'gpaw': ('modules.sextant.gpaw_crystal', 'gpaw_script'),
            'siesta': ('modules.sextant.siesta_crystal', 'siesta_crystal_script')}


def scripted(kind):
    """The module of a scripted program of a crystal (TASKS, INPUT, OUTPUT, the script), or None."""
    import importlib

    return importlib.import_module(SCRIPTED[kind][0]) if kind in SCRIPTED else None


def script_of(kind, crystal, task, options, spacing, qpoints=None):
    """The script; qpoints — the path of the phonon branches in fractions of the reciprocal cell computed."""
    module = scripted(kind)
    extra = {} if qpoints is None else {'qpoints': qpoints}
    return getattr(module, SCRIPTED[kind][1])(crystal, task, options, spacing, **extra)


def script_program(kind, root):
    """The Python that runs the script of a scripted program (that of its own prefix), or None."""
    from modules.sextant import install_tools

    return {'gpaw': install_tools.gpaw_program, 'siesta': install_tools.siesta_program}[kind](root)


def task_title(title, kind='qe'):
    """«Оптимизация с ячейкой (vc-relax)» — the name of a task and the word of the program for it (what the
    papers and the manuals call it: calculation of pw.x, RUN_TYPE of CP2K)."""
    from modules.sextant import cp2k_inputs, qe_inputs

    words = ({k: v for k, v in cp2k_inputs.TASKS.items()} if kind == 'cp2k' else dict(scripted(kind).TASKS) if kind in SCRIPTED else
             {**qe_inputs.TASKS, qe_inputs.BANDS_TASK: 'bands', qe_inputs.DOS_TASK: 'dos', qe_inputs.EOS_TASK: 'E(V)', qe_inputs.ELASTIC_TASK: 'E(ε)', qe_inputs.CUTOFF_TASK: 'ecutwfc', qe_inputs.KGRID_TASK: 'K_POINTS', qe_inputs.VACUUM_TASK: 'CELL_PARAMETERS', qe_inputs.HUBBARD_TASK: 'HUBBARD', qe_inputs.MAGNETIC_TASK: 'nspin',
              qe_inputs.PHONON_TASK: 'ph.x', qe_inputs.DISPERSION_TASK: 'ph.x, matdyn.x', qe_inputs.BADER_TASK: 'pp.x', qe_inputs.OPTICS_TASK: 'epsilon.x'})
    word = words.get(title)
    return f'{tr(title)} ({word})' if word else tr(title)


IMAGINARY_CM = -10.0  # cm⁻¹: a mode below is imaginary — the acoustic ones are 0 after the sum rule of dynmat.x


def phonon_lines(found):
    """The lines of the summary of «Частоты (точка Γ)» of pw.x, ph.x and dynmat.x: the optical modes, the imaginary
    ones (a structure not in its minimum), the IR-active ones, ε∞ (the mean of the diagonal)."""
    optical = [m.frequency for m in found.modes if abs(m.frequency) > -IMAGINARY_CM]
    imaginary = [f for f in optical if f < 0]
    lines = []
    real = [f for f in optical if f > 0]
    if real:
        lines.append(tr('Частоты в точке Γ: {} оптических мод, от {} до {} см⁻¹').format(
            len(real), f'{min(real):.1f}', f'{max(real):.1f}'))
    if imaginary:
        lines.append(tr('Мнимых мод: {} (до {} см⁻¹) — структура не в минимуме, сначала оптимизируйте её').format(
            len(imaginary), f'{min(imaginary):.1f}'))
    active = [m for m in found.modes if (m.intensity or 0) > 1.0]
    if active:
        lines.append(tr('ИК-активных мод: {}; самая сильная — {} см⁻¹, {} км/моль').format(
            len(active), f'{max(active, key=lambda m: m.intensity).frequency:.1f}',
            f'{max(m.intensity for m in active):.1f}'))
    if found.epsilon is not None:
        lines.append(tr('ε∞ (высокочастотная диэлектрическая проницаемость): {}').format(
            f'{sum(found.epsilon[k][k] for k in range(3)) / 3:.3f}'))
    lines.append(tr('Моды на модели: «Компас · Кристалл → Расчёт → Частоты (точка Γ)».'))
    return lines
