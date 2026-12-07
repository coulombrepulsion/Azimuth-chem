"""Read the output of a VeloxChem job written by Sextant (modules/sextant/veloxchem_inputs.py, 0.363.0) into an Output.

§1 THEORY
    The script of Sextant prints the records of the PySCF script («@@AZIMUTH {json}»: start, geometry, step, optimized,
    energy, dipole, frequencies — VeloxChem's own frequencies, IR intensities km/mol and normalized Cartesian modes,
    excitations — with the rotatory strengths, velocity gauge, 10⁻⁴⁰ cgs, for ECD), read by readers/pyscf_out.
§4 SPECIFICATION is_veloxchem(text) -> bool; read_veloxchem(text) -> Output (program 'VeloxChem <version>').
§7 TESTS tests/spectrum/test_veloxchem_out.py.
"""

from modules.spectrum.readers.pyscf_out import MARK, read_pyscf


def is_veloxchem(text):
    return MARK + '{"kind": "start", "program": "VeloxChem"' in text[:200000]


def read_veloxchem(text):
    return read_pyscf(text, 'VeloxChem')
