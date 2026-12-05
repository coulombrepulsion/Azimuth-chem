# Test data of COSMO-RS (tests/spectrum/test_cosmors.py)

- `acoh.*`, `aco.*` — ORCA 6.0.1 `! COSMORS(water)` on this computer, 2026-12-04 (acetic acid and acetate, geometry
  by hand, not optimized): the surfaces of the solute and of the solvent and the job ORCA wrote for openCOSMORS
  (`componentPaths` renamed to the gzipped files).
- `cpp_*.orcacosmo.gz`, `tetrachloroethane_old.orcacosmo.gz`, `water_old.orcacosmo.gz` — ORCA surface files of the
  tests of openCOSMO-RS_py (TUHH-TVT, https://github.com/TUHH-TVT/openCOSMO-RS_py, `tests/COSMO_ORCA`, LGPL-3.0),
  gzipped, unchanged otherwise. Only these input files and the reference numbers of those tests (computed there by
  the C++ program openCOSMO-RS_cpp and by the Python program) are used; no code of openCOSMO-RS is in Azimuth.
- `acoh_orca611.out.gz`, `aco_orca611.out.gz` — the same two runs on the server (ORCA 6.1.1 for Linux, with its
  own openCOSMORS): «Free energy of solvation (dGsolv)» −7.396343 and −85.020279 kcal/mol.
- `logp_*` — ORCA 6.0.1 `! COSMORS(water)` here (2026-12-04; 7 cores; geometries of MMFF from SMILES by
  `azimuth.headless.molecule`): the surfaces of methanol, phenol, hexane, chloroform and of water (the solvent; the
  same file as `modules/spectrum/analysis/data/cosmors/water.orcacosmo.gz`), the jobs with `componentPaths` renamed.
  The surface of dry 1-octanol of the program came from `! COSMORS(octanol)` of a water molecule the same way.
- `aco611.*`, `phenol611.*` — ORCA 6.1.1 for Linux on the server (2026-12-05, `! COSMORS(water)`, its own openCOSMORS):
  the surfaces, the job (componentPaths renamed) and the output with «Free energy of solvation (dGsolv)» −85.020279
  (acetate, the hand geometry of `aco`) and −5.739891 kcal/mol (phenol, MMFF from SMILES).
