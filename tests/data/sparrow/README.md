# SCINE Sparrow outputs of the jobs of Sextant (0.362.0)

Run on 2026-12-07 by the scripts of `modules/sextant/sparrow_inputs.py` with the Python of a prefix of conda-forge
(linux-aarch64): scine-sparrow 3.1.0, scine-sparrow-python 3.1.0, scine-utilities-python 6.0.0, numpy 2.5.

| File | Molecule | Method | Task |
|---|---|---|---|
| water_pm6_energy.out | H2O | PM6 | energy |
| water_pm6_optfreq.out | H2O | PM6, tight | optimization + frequencies |
| water_dftb3_energy.out | H2O | DFTB3 (3ob) | energy |
| water_dftb2_freq.out | H2O (input geometry) | DFTB2 (mio) | frequencies |
| water_dftb0_opt.out | H2O | DFTB0 (mio) | optimization |
| formaldehyde_pm6_uvvis.out | CH2O | PM6, NDDO-CIS, singlets and triplets | 6 states each |
| ethylene_dftb2_uvvis.out | C2H4 | DFTB2, TD-DFTB | 4 states |
| water_am1_fixed.out | H2O, atoms 1 and 2 fixed | AM1 | optimization |
| oh_pm6_uhf_opt.out | OH, doublet | PM6, unrestricted | optimization |
| mac_water_pm6_optfreq.out, mac_formaldehyde_pm6_uvvis.out | as above | Sparrow 3.1.0 of osx-arm64, installed by Sextant on the owner's Mac | the same jobs — the same numbers |

Oracles (2026-12-07):

- water_pm6_optfreq: the program `sparrow -x geometry -M PM6 -H` at the optimized geometry prints 1336.52, 2528.64,
  2615.07 cm⁻¹ (its masses: within 0.2 cm⁻¹ of Spectrum);
- water_dftb2_freq: DFTB+ 25.1 with mio at the same geometry — −4.0775714028 Eh, 1534.98, 3855.25, 4112.91 cm⁻¹,
  IR 75.7, 35.2, 20.8 km/mol (Sparrow: the same to 0.1 cm⁻¹ and 0.1 km/mol);
- water_dftb3_energy: DFTB+ 25.1 with 3ob — −4.0709615121 Eh (tests/data/dftbplus/water_freq.out).

The gradient of DFTB3 in Sparrow 3.1.0 is not the derivative of its energy (water, H displaced: analytic 0.0119,
central differences of the energy 0.0152 Eh/bohr) — the other methods agree to 1e-7. Sextant therefore refuses DFTB3 of
Sparrow for optimizations and frequencies.
