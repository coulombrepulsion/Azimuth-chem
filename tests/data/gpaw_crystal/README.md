# Outputs of GPAW jobs of crystals (Compass)

Written by the scripts of `modules/sextant/gpaw_crystal.py` (0.368.0) and run by GPAW 26.11.0 with gpaw-data 1.0.1
(conda-forge, the build without MPI, linux-aarch64, ASE 3.30.0), 2026-12-08, two OpenMP threads; the primitive cells of
examples/10-crystals (Si_diamond.cif, NaCl_rock_salt.cif), PBE, PW 500 eV, the k-points of the spacing 0.25 Å⁻¹.

| file | crystal | task |
|---|---|---|
| si_scf.out | Si (diamond, primitive) | scf (9 × 9 × 9) |
| si_vc.out | Si | vc-relax (FrechetCellFilter + BFGS) |
| nacl_scf.out | NaCl (rock salt, primitive) | scf (8 × 8 × 8) |

Si relaxed: a = 5.474 Å (PBE of the literature: 5.47 Å; experiment 5.431 Å).
