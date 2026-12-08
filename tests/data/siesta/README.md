# Outputs of SIESTA jobs of Sextant

Written by the scripts of `modules/sextant/siesta_inputs.py` (0.367.0) and run by SIESTA 5.4.2 (conda-forge, the build
without MPI, linux-aarch64, with its Python and NumPy) and the pseudopotentials of PseudoDojo NC SR PBE v0.4.1
«standard» in psml (github.com/PseudoDojo/ONCVPSP-PBE-SR, commit 823b18f), 2026-12-08, two OpenMP threads. Each output
holds the output of SIESTA itself between the records «@@AZIMUTH …» of the script.

| file | molecule | basis | task |
|---|---|---|---|
| water_optfreq.out | water | SIESTA DZP | optimization (Broyden) + frequencies (central differences, IR) |
| water_fixed.out | water, H2 fixed | SIESTA DZP | optimization |
| oh_szp.out | OH (doublet, Spin.Total 1) | SIESTA SZP | optimization |
| water_energy.out | water | SIESTA SZP | energy |

SIESTA is GPL-3; these outputs are made here.
