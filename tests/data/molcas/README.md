# OpenMolcas outputs (for reading only, 0.364.0)

From the test data of cclib (github.com/cclib/cclib, data/Molcas/basicOpenMolcas18.0; BSD-3-Clause, © the cclib
development team), taken 2026-12-07: OpenMolcas 18.0 / 18.09 runs of divinylbenzene (dvb, B3LYP/STO-3G) and water.
dvb_gopt and dvb_ir are kept gzipped (1.7 and 0.8 MB).

| File | What |
|---|---|
| dvb_sp.out | KS-DFT energy, Mulliken charges, dipole |
| dvb_sp_un.out | an unrestricted cation (charges as α + β) |
| dvb_gopt.out.gz | an optimization (slapaf): 24 geometries, converged |
| dvb_ir.out.gz | frequencies and IR intensities (54 modes, two imaginary) |
| water_ccsd.out | CCSD of module ccsdt on RASSCF |
| water_mbpt2.out | MBPT2 (MP2) |

Oracle: cclib 1.8 parses the same files (2026-12-07): the same frequencies, IR intensities and displacements, the
same 24 geometries (to 5e-7 Å) and energies, the same Mulliken charges, CCSD −75.01515936 and MP2 −75.0008801966 Eh.
