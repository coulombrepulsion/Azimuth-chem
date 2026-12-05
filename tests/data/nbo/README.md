# NBO 7.0 outputs (ORCA 5.0) for tests (from cclib)

Source: the cclib test data, https://github.com/cclib/cclib, folder `data/NBO/basicNBO7.0/basicORCA5.0`, branch
`master`, downloaded 2026-12-04. cclib is BSD-3-Clause (copyright the cclib development team).

| File here | Original | Content |
|---|---|---|
| `water_mp2.out`, `water_mp2.inp` | the same names (whole files) | water, MP2/STO-3G with `! NBO`: ORCA output with the NBO 7.0.10 analysis |
| `dvb_sp.nbo.out` | the same name (whole file) | divinylbenzene, closed shell: the NBO 7.0.10 analysis alone |
| `dvb_sp_un.nbo.out` | the same name (whole file) | divinylbenzene cation, open shell: α and β parts |
| `dvb_sp.out`, `dvb_sp.inp`, `dvb_sp_un.out`, `dvb_sp_un.inp` | the same names (whole files) | the ORCA 5.0.4 outputs of those two runs with the basis and the orbitals printed (`print[p_basis] 2`, `print[p_mos] 1`): the wavefunction NBO 7 analysed — the oracle of the NBO computed here (tests/spectrum/test_natural.py) |

Used by tests/spectrum/test_nbo.py, tests/spectrum/test_natural.py and the tab «NBO» of Spectrum (tests/gui/test_gui_spectrum.py).

`methylamine_rhf_321g.inp`, `methylamine_rhf_321g.molden.input` — methylamine RHF/3-21G at the geometry of the example
of the manual of NBO (nbo.chem.wisc.edu/nboman.pdf, the sample output CH3NH2), run here with ORCA 6.0.1 (orca_2mkl):
the oracle of the Rydberg part of the NAOs computed here — the natural charges, the N lone pair and the C–N bond, E(2)
printed in that manual (tests/spectrum/test_natural.py).

`formamide_rhf_321g.inp`, `formamide_rhf_321g.molden.input` — formamide RHF/3-21G at the geometry of the example «NLMO»
of the NBO 7 manual (nbo7.chem.wisc.edu/ex_nlmo.htm, its output nlmo.pdf), run here on 2026-12-05 with ORCA 6.0.1
(E = −167.984273246 Eh; orca_2mkl): the oracle of the NLMOs computed here — «% from parent NBO» and the atomic
hybrid contributions of the 12 NLMOs printed in that example (tests/spectrum/test_nlmo.py).
