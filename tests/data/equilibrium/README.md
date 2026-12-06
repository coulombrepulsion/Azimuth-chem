# 2 NO2 ⇌ N2O4: ORCA outputs for the equilibrium constant (0.350.0)

Calculated by «Азимут» on the owner's Mac (2026-12-06, ORCA 6, 7 cores): `! B3LYP D3BJ def2-TZVP Opt Freq`,
gas phase, defaults of the program otherwise (the inputs `NO2.inp`, `N2O4.inp` are kept with the outputs).

- `NO2.out` — doublet, C2v (σ 2), frequencies 768, 1393, 1696 cm⁻¹.
- `N2O4.out` — singlet, D2h (σ 4), lowest frequency 86 cm⁻¹ (the torsion about N–N), N–N 1.80 Å.

The oracles of `tests/spectrum/test_reaction_constant.py::test_two_no2_to_n2o4_from_orca`:

1. The «Final Gibbs free energy» printed by ORCA (its quasi-RRHO, 1 atm, 298.15 K): ΔG° of the program in the
   gas, quasi-RRHO, must equal the ΔG° of these printed values.
2. NIST-JANAF / NBS tables, 298.15 K, 1 bar: ΔrH° = −57.2 kJ/mol, ΔrG° = −4.7 kJ/mol, lg Kp = 0.82. B3LYP-D3
   underbinds the N–N bond: ΔG° comes out about 1 kcal/mol too high (lg K 0.0) — the expected error of DFT.
