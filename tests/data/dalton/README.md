# Dalton outputs (for reading only, 0.364.0)

From the test data of cclib (github.com/cclib/cclib, data/DALTON/basicDALTON-2015; BSD-3-Clause, © the cclib
development team), taken 2026-12-07: Dalton 2014/2015 runs of divinylbenzene (dvb, STO-3G) and water.

| File | What |
|---|---|
| dvb_sp_hf.out | HF energy |
| dvb_sp_un_ks.out | an unrestricted KS energy |
| dvb_gopt_ks.out | a KS optimization, converged in 4 iterations |
| dvb_ir.out | frequencies and IR intensities (54 modes) |
| dvb_td.out | linear response: 20 excited states in four symmetries |
| water_mp2.out | MP2 |
| water_ccsdt.out | CCSD(T) |

Oracle: cclib 1.8 parses the same files (2026-12-07): the same frequencies and IR intensities, the same 20 excitation
energies (to 6e-7 eV) and oscillator strengths (the sum over the x, y, z dipole operators of a state), the geometries
(to 2e-9 Å), MP2 −73.4463732665 and CCSD(T) −73.4491137256 Eh.
