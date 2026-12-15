# The outputs of MACE jobs written by Azimuth (modules/sextant/mace_crystal.py)

Run on the owner's Mac, 2026-12-15: mace-torch 0.3.17, the model MACE-MP-0 «small»
(2023-12-10-mace-128-L0_energy_epoch-249.model), float64, primitive silicon (a = 5.431 Å of the conventional cell).

- `si_eos.out` — «Уравнение состояния (ряд объёмов)», seven volumes 95–110 %: V₀ = 20.3996 Å³ per atom
  (a₀ = 5.4648 Å), B₀ = 72.03 GPa, B₀′ = 4.17 — the same numbers as the steps of practicum 16 of the course done as
  its notebook does them (ASE, `bulk('Si', 'diamond')`, `curve_fit` of Birch–Murnaghan).
- `si_phonons.out` — «Фононные ветви и плотность состояний» at a₀ of that fit, the supercell 3 × 3 × 3 (54 atoms),
  displacement 0.01 Å: the optical mode at Γ 11.4646 THz; L, X, W, K the same to 10⁻⁴ THz as Phonopy of the notebook.
- `si_vc_relax.out` — «Оптимизация с ячейкой»: a = 3.86361 Å of the primitive cell (5.4640 Å conventional).
