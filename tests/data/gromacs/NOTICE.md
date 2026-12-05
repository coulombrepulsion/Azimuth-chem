# GROMACS trajectories (tests/compass/test_formats_xdr.py)

Written here on 2026-12-04 by GROMACS 2026.3 (conda-forge, `.tools/gromacs`): the water box `spc216.gro` of GROMACS
(216 SPC waters, 648 atoms, a cube of 1.86206 nm), OPLS-AA, `md.mdp` and `topol.top` beside — 50 MD steps of 2 fs,
every 10th written as XTC (precision 1000) and as TRR (full precision); `md.gro` is the last frame (only its atoms
are used — the elements of the trajectory). Recipe: artifacts/diag/test_tmp_gromacs.py.

`md_energy.xvg` (tests/sextant/test_gromacs_results.py) — written on 2026-12-05 by the chain of Azimuth itself
(modules/sextant/gromacs_inputs.py, GROMACS 2026.3, 7 threads of an Apple M-series Mac): a 3-nm box of 884 SPC/E waters,
OPLS-AA, EM → NVT 20 ps → NPT 50 ps → MD 50 ps at 300 K and 1 bar; «gmx energy» of the production run (501 frames,
0.1 ps apart). Its averages: density 999.6 ± 1.2 kg/m³, temperature 300.42 ± 0.26 K (blocks of 10 ps).
Recipe: artifacts/diag/test_tmp_gmx-*.py.

`crambin_rmsd.xvg` (tests/sextant/test_gromacs_results.py) — written on 2026-12-05 by the chain of a protein of Azimuth
(0.320.0, GROMACS 2026.3, 7 threads): crambin `tests/data/protein/1crn.pdb`, OPLS-AA, SPC/E, a rhombic dodecahedron
1 nm around it, 2890 waters, 9 Na⁺ and 9 Cl⁻ (0.15 mol/L), EM → NVT 20 ps → NPT 20 ps (restrained) → MD 100 ps at
300 K; «gmx rms» of the backbone against the start of the MD: 101 frames, 0.05–0.08 nm — the folded protein stays.
The run: T 299.88 ± 0.06 K, density 1.0288 ± 0.0006 g/cm³. Recipe: artifacts/diag/test_tmp_gmx_protein-*.py.
