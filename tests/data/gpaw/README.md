# Outputs of GPAW jobs of Sextant

Written by the scripts of `modules/sextant/gpaw_inputs.py` (0.366.0) and run by GPAW 26.11.0 with gpaw-data 1.0.1
(conda-forge, the build without MPI, linux-aarch64, ASE 3.30.0), 2026-12-07, two OpenMP threads.

| file | molecule | method | representation | task |
|---|---|---|---|---|
| water_optfreq.out | water | PBE | LCAO dzp | optimization + frequencies (ASE Infrared, IR) |
| water_fd.out | water | PBE | FD h 0.20 Å | energy |
| water_pw_pbe0.out | water | PBE0 | PW 400 eV | energy |
| water_fixed.out | water, O1–H2 1.0115 Å fixed | PBE | LCAO dzp | optimization |
| oh_lcao.out | OH (doublet) | PBE | LCAO dzp | optimization |

GPAW is GPL-3; these outputs are made here.
