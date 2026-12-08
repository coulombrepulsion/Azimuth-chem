"""Read the output of an AIMNet2 job written by Sextant (modules/sextant/aimnet2_inputs.py, 0.371.0) into an Output.

§1 THEORY
    The script of Sextant prints the records of the PySCF script («@@AZIMUTH {json}»: start, geometry, step, optimized,
    energy — the energy of the potential in Eh, of the DFT it was trained on, dipole, charges — those of AIMNet2,
    frequencies — central differences of the forces and the dipole made by the script, IR in km/mol) between the log
    of the optimizer of ASE, read by readers/pyscf_out.
§4 SPECIFICATION is_aimnet2(text) -> bool; read_aimnet2(text) -> Output (program 'AIMNet2 <version>').
§7 TESTS tests/sextant/test_aimnet2_inputs.py.
"""

from modules.spectrum.readers.pyscf_out import MARK, read_pyscf


def is_aimnet2(text):
    return MARK + '{"kind": "start", "program": "AIMNet2"' in text[:200000]


def read_aimnet2(text):
    return read_pyscf(text, 'AIMNet2')
