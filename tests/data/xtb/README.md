# xtb test data (from cclib)

Source: the cclib test data, https://github.com/cclib/cclib, commit
`76df867532961117427cb3e0877913db3233f83f` (2026-10-07), downloaded 2026-10-23.

Whole files of `data/XTB/basicXTB6.6.1/` (xtb 6.6.1): `dvb_sp/` (dvb_sp.out, dvb_sp.xyz, charges,
wbo), `dvb_opt/` (dvb_opt.out, dvb_opt.xyz, charges, wbo, xtbopt.log, xtbopt.xyz), `dvb_ir/` (dvb_ir.out,
dvb_ir.xyz, charges, wbo, g98.out, vibspectrum). Used by `tests/spectrum/test_xtb.py` (Azimuth, 2026-10-23, Jane).

## Azimuth's own

`ch3_uhf/ch3_optfreq_uhf1_xtb-6.7.1.out` — the methyl radical from SMILES `[CH3]`, «Оптимизация + частоты», charge 0,
multiplicity 2, the input of Sextant (`--gfn 2 --chrg 0 --uhf 1 --ohess`), xtb 6.7.1 of Azimuth on macOS, 2026-11-29
(the MCP server, `azimuth_run`). The multiplicity of xtb — its «program call» (`tests/spectrum/test_thermo.py`).

`collidine_student/` (2,4,6-trimethylpyridine) and `picoline_student/` (3-methylpyridine) — xtb «Оптимизация + частоты»
(`--gfn 2 --ohess`) of a student, Azimuth 0.163.1 on macOS, 2026-11-29, sent with her report that the IR spectrum did
not open by itself after the run (it did when `vibspectrum` was dragged in): the output, its input `.xyz` and the files
xtb writes beside it (`xtbopt.xyz`, `xtbopt.log`, `g98.out`, `vibspectrum`, `charges`, `wbo`; the collidine also
`xtbhess.xyz` — one significant imaginary frequency, a methyl). The folder of the user in «program call» is replaced
by `/Users/student/Documents/Azimuth`. The collidine's output has the stderr of xtb mixed in («normal termination of
xtb» after «finished run»). Used by `tests/projects/test_xtb_result_in_project.py`.

## Licence of the data (cclib)

BSD 3-Clause License

Copyright (c) 2024, the cclib development team
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

* Redistributions of source code must retain the above copyright notice, this
  list of conditions and the following disclaimer.

* Redistributions in binary form must reproduce the above copyright notice,
  this list of conditions and the following disclaimer in the documentation
  and/or other materials provided with the distribution.

* Neither the name of the copyright holder nor the names of its
  contributors may be used to endorse or promote products derived from
  this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
