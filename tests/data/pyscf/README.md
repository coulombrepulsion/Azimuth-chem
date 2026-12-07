# PySCF outputs (0.359.0)

The outputs of the scripts Sextant writes (`modules/sextant/pyscf_inputs.py`), run by PySCF 2.15.1 (pip, Linux,
Python 3.10; geomeTRIC 1.1, pyscf-dispersion 1.7) on 2026-12-07, two threads. Water at O (0, 0, 0.117),
H (0, ±0.757, −0.469) Å unless said; nothing edited.

| File | Calculation |
|---|---|
| `water_energy.out`, `water_energy.molden` | B3LYP-D3(BJ)/def2-SVP, energy; the orbitals written by the script |
| `water_optfreq.out` | B3LYP/def2-SVP, optimization + frequencies (IR intensities by the dipole along the modes) |
| `water_td.out` | B3LYP/def2-SVP, TD-DFT (TDA), 5 states |
| `water_triplets.out` | B3LYP/def2-SVP, TDA, 3 singlets and 3 triplets |
| `water_mp2opt.out` | MP2/cc-pVDZ, optimization |
| `water_ccsdt.out` | CCSD(T)/cc-pVDZ, energy |
| `water_pcm.out` | B3LYP/def2-SVP in water (C-PCM, ε = 78.36), optimization + frequencies |
| `water_fixed.out` | B3LYP/def2-SVP, optimization with the O1–H2 bond frozen |
| `oh_uks_optfreq.out` | OH radical, UB3LYP/def2-SVP, doublet, optimization + frequencies |
| `ethylene_nevpt2.out` | ethylene, NEVPT2 on CASSCF(2,2)/cc-pVDZ, energy |

The oracle of the frequencies: ORCA 6.0.1, B3LYP/def2-SVP Opt Freq of the same water
(`tests/data/orca601/h2o_optfreq.out`): 1637.62 / 55.30, 3786.94 / 4.67, 3881.92 / 26.51 cm⁻¹ / km/mol.
