# NBO 7.0 outputs (ORCA 5.0) for tests (from cclib)

Source: the cclib test data, https://github.com/cclib/cclib, folder `data/NBO/basicNBO7.0/basicORCA5.0`, branch
`master`, downloaded 2026-12-04. cclib is BSD-3-Clause (copyright the cclib development team).

| File here | Original | Content |
|---|---|---|
| `water_mp2.out`, `water_mp2.inp` | the same names (whole files) | water, MP2/STO-3G with `! NBO`: ORCA output with the NBO 7.0.10 analysis |
| `dvb_sp.nbo.out` | the same name (whole file) | divinylbenzene, closed shell: the NBO 7.0.10 analysis alone |
| `dvb_sp_un.nbo.out` | the same name (whole file) | divinylbenzene cation, open shell: α and β parts |

Used by tests/spectrum/test_nbo.py and the tab «NBO» of Spectrum (tests/gui/test_gui_spectrum.py).
