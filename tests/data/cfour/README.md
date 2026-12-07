# CFOUR outputs (for reading only, 0.364.0)

From the test data of cclib (github.com/cclib/cclib, data/CFOUR/basicCFOUR2.1, the files *.c4 — the outputs; BSD-3-
Clause, © the cclib development team), taken 2026-12-07: CFOUR 2.1 runs of water (cc-pVDZ) and divinylbenzene (STO-3G).
water_gopt, water_mp2 and dvb_ir are kept gzipped.

| File | What |
|---|---|
| water_ccsd.out | CCSD energy |
| water_ccsdpt.out | CCSD(T) energy (E(CCSD) −75.017758174296, E(CCSD(T)) −75.017834877377) |
| dvb_sp.out | SCF energy (E(SCF) −379.769106957917) |
| water_gopt.out.gz | a CCSD optimization, 5 geometries, «Optimization completed» |
| water_mp2.out.gz | an MP2 (MBPT(2)) optimization, final −76.230989373148 |
| dvb_ir.out.gz | SCF frequencies and IR (54 vibrations; 6 rotations and translations left out) |

Oracle: the values printed in the files themselves (read by eye, 2026-12-07; cclib 1.8.1 of PyPI has no parser of
CFOUR, its development version was not installed here).
