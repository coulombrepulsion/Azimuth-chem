"""Read the output of a SIESTA job written by Sextant (modules/sextant/siesta_inputs.py, 0.367.0) into an Output.

§1 THEORY
    The script of Sextant prints the records of the PySCF script («@@AZIMUTH {json}»: start, geometry, step, optimized,
    energy — «siesta: Total =», a pseudopotential energy, dipole, charges — Hirshfeld, frequencies — central
    differences of the forces and the dipole made by the script, IR in km/mol) between the output of SIESTA itself,
    read by readers/pyscf_out.
§4 SPECIFICATION is_siesta(text) -> bool; read_siesta(text) -> Output (program 'SIESTA <version>').
§7 TESTS tests/spectrum/test_siesta_out.py.
"""

from modules.spectrum.readers.pyscf_out import MARK, read_pyscf


def is_siesta(text):
    head = text[:200000]  # a crystal job of SIESTA (its start has «task», no «method») — readers/gpaw_crystal (0.369.0)
    return MARK + '{"kind": "start", "program": "SIESTA"' in head and '"method": ' in head


def read_siesta(text):
    return read_pyscf(text, 'SIESTA')
