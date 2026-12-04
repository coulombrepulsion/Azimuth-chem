# GROMACS trajectories (tests/compass/test_formats_xdr.py)

Written here on 2026-12-04 by GROMACS 2026.3 (conda-forge, `.tools/gromacs`): the water box `spc216.gro` of GROMACS
(216 SPC waters, 648 atoms, a cube of 1.86206 nm), OPLS-AA, `md.mdp` and `topol.top` beside — 50 MD steps of 2 fs,
every 10th written as XTC (precision 1000) and as TRR (full precision); `md.gro` is the last frame (only its atoms
are used — the elements of the trajectory). Recipe: artifacts/diag/test_tmp_gromacs.py.
