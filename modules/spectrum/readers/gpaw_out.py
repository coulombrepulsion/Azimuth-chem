"""Read the output of a GPAW job written by Sextant (modules/sextant/gpaw_inputs.py, 0.366.0) into an Output.

§1 THEORY
    The script of Sextant prints the records of the PySCF script («@@AZIMUTH {json}»: start, geometry, step, optimized,
    energy — the total energy, the reference energy of the atoms added back, dipole, charges — Hirshfeld, frequencies —
    by finite differences of ASE with IR from the dipole, km/mol), read by readers/pyscf_out.
§4 SPECIFICATION is_gpaw(text) -> bool; read_gpaw(text) -> Output (program 'GPAW <version>').
§7 TESTS tests/spectrum/test_gpaw_out.py.
"""

from modules.spectrum.readers.pyscf_out import MARK, read_pyscf


def is_gpaw(text):
    return MARK + '{"kind": "start", "program": "GPAW"' in text[:200000]


def read_gpaw(text):
    return read_pyscf(text, 'GPAW')
