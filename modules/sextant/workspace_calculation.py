"""The form of Sextant and the calculation (moved from modules/sextant/workspace.py, 0.316.1 — the split of large
files): calculation() reads the fields into azimuth.core.Calculation, apply_calculation(calc, program,
state_formula) and apply_calculation_options(calc) put a calculation (of a history, a chain, a project) back into the
fields. Methods of SextantWorkspace (self is the window).
"""

from azimuth.core import Calculation
from azimuth.i18n import combo_key, set_combo_key


def calculation(self):
    return Calculation(
        self.method.currentData() or self.method.currentText(),
        self.basis.currentData() or self.basis.currentText(),
        combo_key(self.task),
        self.charge.value(),
        self.spin.value(),
        self.cores.value(),
        self.memory.value(),
        self.solvent.currentData() or '',
        (self.dispersion.currentData() or '') if self.dispersion.isEnabled() else '',
        # «Дополнительные настройки»
        scf=self.scf_level.currentData() or 'tight',
        grid=self.grid.currentData() or '',
        no_ri=self.no_ri.isChecked(),
        rijcosx=self.rijcosx.isChecked() and self.program_kind() == 'orca',
        ts=self.ts.isChecked(),
        opt_conv=self.opt_conv.currentData() or 'normal',
        max_cycles=self.max_cycles.value(),
        calc_hessian=self.calc_hessian.isChecked(),
        population=self.population.currentData() or 'mulliken',
        orbitals=self.orbitals.isChecked(),
        states=self.states.value(),
        temperature=self.temperature.value(),
        pressure=self.pressure.value(),
        md_time=self.md_time.value(),
        md_step=self.md_step.value(),
        extra=self._extra,  # from a project of an older version; not edited here any more
        title=self.calc_title.text().strip() if hasattr(self, 'calc_title') else '',
        relativistic=self.relativistic.currentData() or '',
        slow_conv=self.slow_conv.currentData() or '',
        auto_aux=self.auto_aux.isChecked() and self.program_kind() == 'orca',
        use_symmetry=self.use_symmetry.isChecked() and self.program_kind() == 'orca',
        num_freq=self.num_freq.isChecked(),
        raman=self.raman.isChecked() and self.program_kind() == 'orca',
        couplings=self.couplings.isChecked() and self.program_kind() == 'orca',
        tddft_mode=self.tddft_mode.currentData() or '',
        triplets=self.triplets.isChecked(),
        root=min(self.root.value(), self.states.value()),
        # SMD only where the program has it (ORCA); the stability analysis of an energy
        solvent_model=(self.solvent_model.currentData() or 'cpcm') if self.program_kind() == 'orca'
        else 'cpcm',
        stability=self.stability.isChecked() and self.program_kind() == 'orca',
        polar=self.polar.isChecked() and self.program_kind() == 'orca',
        hyperfine=self.hyperfine.isChecked() and self.program_kind() == 'orca',
        cas_electrons=self.cas_electrons.value(),
        cas_orbitals=self.cas_orbitals.value(),
        broken_sym=self.broken_sym.text().strip().replace(' ', '') if self.program_kind() == 'orca' else '',
        scan_index=max(0, self.scan_index.currentData() if self.scan_index.currentData() is not None else 0),
        scan_end=self.scan_end.value(),
        scan_steps=self.scan_steps.value(),
        scan2_index=self.scan2_index.currentData() if self.scan2_index.currentData() is not None else -1,
        scan2_end=self.scan2_end.value(),
        scan2_steps=self.scan2_steps.value(),
        guess=self.guess.path() if self.program_kind() == 'orca' else '',
        scf_guess=(self.scf_guess.currentData() or '') if self.program_kind() == 'orca' else '',
        nto=self.nto.isChecked() and self.program_kind() == 'orca',
        cda_atoms=self.cda_atoms.text().strip(),
        element_basis=self.element_basis.text().strip(),
        isotopes=getattr(self, '_isotopes', ''),  # «Изотопы выделенных атомов…» of Compass
        cda_charge=self.cda_charge.value(),
        cda_mult1=self.cda_mult1.value(),
        cda_mult2=self.cda_mult2.value(),
        qm_atoms=self.qm_atoms.text().strip() if self.program_kind() == 'orca' else '',
        qm2_method=self.qm2_method.currentData() or 'XTB',
        qm_charge=self.qm_charge.value(),
        qm_mult=self.qm_mult.value(),
        custom_main=self.custom_task.values()[0] if hasattr(self, 'custom_task') else 'opt',
        custom_extras=self.custom_task.values()[1] if hasattr(self, 'custom_task') else 'freq',
    )


def apply_calculation(self, calc, program=None, state_formula=None):
    """Put the settings of a tab (or a project) into the form without marking anything as changed; the
    input file is built once at the end."""
    widgets = (self.program, self.method, self.basis, self.task, self.charge, self.spin, self.cores, self.memory,
               self.solvent, self.dispersion, self.scf_level, self.grid, self.no_ri, self.rijcosx, self.ts, self.opt_conv,
               self.max_cycles, self.calc_hessian, self.population, self.orbitals, self.states, self.temperature,
               self.pressure, self.calc_title, self.relativistic, self.slow_conv, self.auto_aux, self.use_symmetry,
               self.num_freq,
               self.tddft_mode, self.triplets, self.root, self.raman, self.couplings,
               self.solvent_model, self.stability, self.scan_index, self.scan_end, self.scan_steps, self.nto,
               self.scan2_index, self.scan2_end, self.scan2_steps, self.scf_guess, self.polar, self.hyperfine,
               self.cas_electrons, self.cas_orbitals, self.broken_sym, self.md_time, self.md_step,
               self.qm_charge, self.qm_mult, self.qm2_method)
    blocked = [w.blockSignals(True) for w in widgets]
    switched = False
    try:
        if program and self.program.findData(program) >= 0 and program != self.program_kind():
            self.program.setCurrentIndex(self.program.findData(program))
            self.apply_program()
            switched = True
        for widget, value in [(self.method, calc.method), (self.basis, calc.basis)]:
            index = widget.findData(value)
            if index >= 0:
                widget.setCurrentIndex(index)
        set_combo_key(self.task, calc.task)
        for widget, value in [(self.solvent, calc.solvent), (self.dispersion, calc.dispersion)]:
            widget.setCurrentIndex(max(0, widget.findData(value)))
        for widget, value in [(self.charge, calc.charge), (self.spin, calc.multiplicity), (self.cores, calc.cores),
                              (self.memory, calc.memory_mb)]:
            widget.setValue(value)
        self.apply_calculation_options(calc)
        self.calc_title.setText(getattr(calc, 'title', ''))
        if state_formula is not None:
            self._state_formula = state_formula
    finally:
        for w, was in zip(widgets, blocked):
            w.blockSignals(was)
    self.input_edited = False  # another tab or project — its own file
    for picker in (getattr(self, 'method_picker', None), getattr(self, 'basis_picker', None)):
        if picker is not None:
            picker.sync()
    self.update_dispersion()
    self.update_options_summary()
    # what the signals blocked above would have done: the mark of the program in the card and the rows and the note
    # of the task — another molecule of a project chosen showed the mark of MOPAC over xtb and the note of
    # «Частоты и термохимия» over «Оптимизация + частоты» (EYE_CHECK §2, 2026-11-29)
    if switched and hasattr(self, 'run_tool') and hasattr(self, 'program_badge'):
        self.run_tool.refresh_program_path()
    if hasattr(self, 'task_note') and hasattr(self, 'update_task_box'):
        self.update_task_box()
    self.input_tool.refresh_input()

def apply_calculation_options(self, calc):
    """Put the advanced settings of a project into the dialog."""
    for combo, value in ((self.scf_level, calc.scf), (self.grid, calc.grid), (self.opt_conv, calc.opt_conv),
                         (self.population, calc.population), (self.relativistic, calc.relativistic),
                         (self.slow_conv, calc.slow_conv), (self.tddft_mode, calc.tddft_mode),
                         (self.scf_guess, getattr(calc, 'scf_guess', ''))):
        combo.setCurrentIndex(max(0, combo.findData(value)))
    for box, value in ((self.no_ri, calc.no_ri), (self.ts, calc.ts), (self.calc_hessian, calc.calc_hessian),
                       (self.orbitals, calc.orbitals), (self.rijcosx, calc.rijcosx), (self.auto_aux, calc.auto_aux),
                       (self.use_symmetry, getattr(calc, 'use_symmetry', False)),
                       (self.num_freq, calc.num_freq), (self.triplets, calc.triplets),
                       (self.raman, getattr(calc, 'raman', False)),
                       (self.couplings, getattr(calc, 'couplings', False)),
                       (self.stability, getattr(calc, 'stability', False)),
                       (self.polar, getattr(calc, 'polar', False)),
                       (self.hyperfine, getattr(calc, 'hyperfine', False)),
                       (self.nto, getattr(calc, 'nto', False))):
        box.setChecked(value)
    self.solvent_model.setCurrentIndex(max(0, self.solvent_model.findData(getattr(calc, 'solvent_model', 'cpcm'))))
    self.root.setValue(calc.root)
    self.cas_electrons.setValue(getattr(calc, 'cas_electrons', 2))
    self.cas_orbitals.setValue(getattr(calc, 'cas_orbitals', 2))
    self.broken_sym.setText(getattr(calc, 'broken_sym', ''))
    self.max_cycles.setValue(calc.max_cycles)
    self.states.setValue(calc.states)
    self.temperature.setValue(calc.temperature)
    self.pressure.setValue(calc.pressure)
    self.md_time.setValue(getattr(calc, 'md_time', 5.0))
    self.md_step.setValue(getattr(calc, 'md_step', 1.0))
    self.scan_end.setValue(getattr(calc, 'scan_end', 0.0))
    self.scan_steps.setValue(getattr(calc, 'scan_steps', 10))
    self._scan_wanted = getattr(calc, 'scan_index', 0)  # chosen again when the list is filled (update_scan_list)
    self.scan2_end.setValue(getattr(calc, 'scan2_end', 0.0))
    self.scan2_steps.setValue(getattr(calc, 'scan2_steps', 5))
    self._scan2_wanted = getattr(calc, 'scan2_index', -1)
    self.guess.set_path(getattr(calc, 'guess', ''), quiet=True)
    self.cda_atoms.setText(getattr(calc, 'cda_atoms', ''))
    self.element_basis.setText(getattr(calc, 'element_basis', ''))
    self.cda_charge.setValue(getattr(calc, 'cda_charge', 0))
    self.cda_mult1.setValue(getattr(calc, 'cda_mult1', 1))
    self.cda_mult2.setValue(getattr(calc, 'cda_mult2', 1))
    self.qm_atoms.setText(getattr(calc, 'qm_atoms', ''))
    self.qm2_method.setCurrentIndex(max(0, self.qm2_method.findData(getattr(calc, 'qm2_method', 'XTB'))))
    self.qm_charge.setValue(getattr(calc, 'qm_charge', 0))
    self.qm_mult.setValue(getattr(calc, 'qm_mult', 1))
    if hasattr(self, 'custom_task'):  # «Своя» (0.353.0)
        self.custom_task.set_values(getattr(calc, 'custom_main', 'opt'), getattr(calc, 'custom_extras', 'freq'))
    self._extra = calc.extra  # the next refresh_input writes it (a project of an older version)
    self._isotopes = getattr(calc, 'isotopes', '')
