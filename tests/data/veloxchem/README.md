# VeloxChem outputs of the jobs of Sextant (0.363.0)

Run on 2026-12-07 on the owner's Mac (osx-arm64) by the scripts of `modules/sextant/veloxchem_inputs.py`, with the
Python of `.tools/veloxchem` installed by Sextant: veloxchem 1.0rc4 (its channel), dftd4-python of conda-forge.

| File | Molecule | Method | Task |
|---|---|---|---|
| water_optfreq.out | H2O | B3LYP/def2-SVP, tight | optimization + frequencies |
| water_d4_pcm.out | H2O | B3LYP-D4/def2-SVP, C-PCM water | energy |
| formaldehyde_tda.out | CH2O | B3LYP/def2-SVP, TDA | 5 states |
| methyloxirane_ecd.out | methyloxirane | CAM-B3LYP/def2-SVP, full TD-DFT | 5 states with rotatory strengths |
| water_fixed.out | H2O, the bond O1–H2 frozen | PBE0/def2-SVP | optimization |
| oh_uks.out | OH, doublet | UB3LYP/def2-SVP | energy (SCF threshold 1e-6) |

Oracles: water B3LYP/def2-SVP of PySCF 2.15.1 (tests/data/pyscf/water_optfreq.out: 1638.7, 3791.5, 3886.6 cm⁻¹;
55.5, 4.9, 27.0 km/mol) and of ORCA 6.0.1 (1637.6, 3786.9, 3881.9; 55.3, 4.7, 26.5) — VeloxChem: 1638.8, 3791.8, 3887.0;
55.5, 4.9, 27.0. The frozen bond of water_fixed keeps its length to 1e-8 Å.
