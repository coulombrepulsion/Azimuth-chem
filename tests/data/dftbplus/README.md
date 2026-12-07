# DFTB+ outputs of the jobs of Sextant (0.360.0)

Run on 2026-12-07 by the scripts of `modules/sextant/dftb_inputs.py` (`sh <name>.sh`, DFTB=dftb+, SKDIR=the sets) with
DFTB+ 25.1 of conda-forge (linux-aarch64, the build without MPI; its banner says «development version (commit:
a23bfb2)») and the parameter sets of dftbparams: 3ob v3.1.0, mio v1.1.0 (CC-BY-SA 4.0; cite the papers named in
their README — the references are in `modules/sextant/dftb_inputs.REFERENCES`).

| File | Molecule | Method | Task |
|---|---|---|---|
| water_energy.out | H2O (input geometry) | DFTB3/3ob-D3(BJ) | energy |
| water_optfreq.out | H2O | DFTB3/3ob-D3(BJ), GradElem 1e-5 | optimization + frequencies |
| water_freq.out | H2O (input geometry, not a minimum) | DFTB3/3ob | energy, then frequencies |
| acetate_opt.out | CH3COO⁻, charge −1 | DFTB3/3ob-D3(BJ) | optimization |
| ethanol_mio_optfreq.out | C2H5OH | DFTB2/mio | optimization + frequencies |
| water_fixed.out | H2O, atoms 1 and 2 fixed | DFTB3/3ob | optimization |
| water_no_sets.out | H2O, SKDIR=/nonexistent | DFTB3/3ob | an error of DFTB+ |
| mac_water_optfreq.out | as water_optfreq | DFTB+ 26.1 of conda-forge osx-arm64, installed by Sextant on the owner's Mac | the same job |
| mac_ethanol_mio_optfreq.out | as ethanol_mio_optfreq | DFTB+ 26.1, osx-arm64 | the same job |

The Mac (26.1) and Linux (25.1) runs agree: the same energies to 1e-10 Eh, the frequencies within 0.001 cm⁻¹.

The oracle of the frequencies — the program `modes` of DFTB+ 25.1 on the same hessian.out, translations and rotations
removed (its masses, not the isotopic ones of Spectrum: within 1 cm⁻¹):

- water_optfreq: 1381.01, 3653.72, 3921.99 cm⁻¹;
- ethanol_mio_optfreq: 203.25, 263.42, 429.80, 840.23, 934.76, 1095.26, 1116.75, 1195.55, 1264.13, 1297.66, 1401.12,
  1452.85, 1456.74, 1476.19, 1496.82, 2738.29, 2804.12, 2934.40, 3073.49, 3074.02, 3678.30 cm⁻¹.

The Born charges of born.out: row (atom k, displacement β), column μ_α — checked by central differences of the dipole
of water (atom 2 displaced by ±0.001 Å along y and z: dμ/dy = (0, 0.2687, −0.0334), dμ/dz = (0, 0.0645, 0.2811) e,
the rows 5 and 6 of born.out).
