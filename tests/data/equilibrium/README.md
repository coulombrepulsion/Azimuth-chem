# Reference equilibria in the gas: ORCA outputs for the equilibrium constant (0.350.0, 0.352.0)

Calculated by «Азимут» on the owner's Mac (2026-12-06, ORCA 6, 7 cores): `! B3LYP D3BJ def2-TZVP Opt Freq`,
gas phase, defaults of the program otherwise (the inputs `NO2.inp`, `N2O4.inp` are kept with the outputs).

- `NO2.out` — doublet, C2v (σ 2), frequencies 768, 1393, 1696 cm⁻¹.
- `N2O4.out` — singlet, D2h (σ 4), lowest frequency 86 cm⁻¹ (the torsion about N–N), N–N 1.80 Å.

The oracles of `tests/spectrum/test_reaction_constant.py::test_two_no2_to_n2o4_from_orca`:

1. The «Final Gibbs free energy» printed by ORCA (its quasi-RRHO, 1 atm, 298.15 K): ΔG° of the program in the
   gas, quasi-RRHO, must equal the ΔG° of these printed values.
2. NIST-JANAF / NBS tables, 298.15 K, 1 bar: ΔrH° = −57.2 kJ/mol, ΔrG° = −4.7 kJ/mol, lg Kp = 0.82. B3LYP-D3
   underbinds the N–N bond: ΔG° comes out about 1 kcal/mol too high (lg K 0.0) — the expected error of DFT.

## 0.352.0: more reference equilibria

`H2`, `N2`, `O2` (triplet), `NH3`, `CO`, `CO2`, `H2O`, `CH4`, `SO2`, `SO3` — the same method and program, the same Mac
(2026-12-06/07), one after another on 7 cores. Used by
`tests/spectrum/test_reaction_constant.py::test_reference_equilibria_against_janaf` for

    N2 + 3 H2 ⇌ 2 NH3, CO + H2O ⇌ CO2 + H2, CH4 + H2O ⇌ CO + 3 H2, 2 SO2 + O2 ⇌ 2 SO3, 2 H2 + O2 ⇌ 2 H2O, 2 NO2 ⇌ N2O4

against ΔfG° (298.15 K, 1 bar) of the NIST-JANAF tables (Chase 1998, janaf.nist.gov, read 2026-12-07): H-083 NH3
−16.367, C-093 CO −137.163, C-095 CO2 −394.389, H-064 H2O(g) −228.582, C-067 CH4 −50.768, O-034 SO2 −300.125, O-058
SO3 −371.016, N-007 NO2 51.258, N-032 N2O4 97.787 kJ/mol (H2, N2, O2 — 0). ORCA prints G with σ = 1 for linear
molecules and SO3 (its symmetry is not found); the program takes σ from the point group (2 for H2, N2, O2, CO2; 6 for
SO3), so its G differs from the printed one there by RT ln σ.
