"""The result of an xtb run reaches the project with its geometry and its IR spectrum (the fix of 0.249.1, kept).

The report (a student, Azimuth 0.163.1, 2026-11-29): after «Оптимизация + частоты» in xtb of substituted pyridines the
window «Спектр» stayed empty; dragging `vibspectrum` in showed the spectrum. xtb writes the final geometry beside its
output (`xtbopt.xyz`), not into it: `batch.result_of` of 0.163.1 read the text only and the project got no geometry.
Data: tests/data/xtb/collidine_student, picoline_student (README there). Oracle: the files themselves — the atoms of
`xtbopt.xyz`, the 3N − 6 modes and their intensities of `g98.out`, the imaginary frequency xtb reports («found 1
significant imaginary frequency»).
"""

from pathlib import Path

import pytest

from modules.sextant import batch
from modules.spectrum.readers import xtb

DATA = Path(__file__).resolve().parents[1] / 'data' / 'xtb'


@pytest.mark.parametrize('folder, name, atoms, imaginary', [
    ('collidine_student', '2_4_6_tri_methyl_py', 20, True),
    ('picoline_student', '3_methyl_py', 14, False),
])
def test_the_result_with_its_geometry_and_spectrum(folder, name, atoms, imaginary):
    path = DATA / folder / f'{name}.out'
    text = path.read_text()
    energy, geometry, gibbs, _ = batch.result_of('xtb', text, path)
    optimized = (DATA / folder / 'xtbopt.xyz').read_text().split()
    assert energy is not None and gibbs is not None
    assert geometry is not None and len(geometry.atoms) == atoms == int(optimized[0])
    assert batch.result_of('xtb', text)[1] is None  # without the path, as 0.163.1 read it: no geometry
    output = xtb.read_xtb(text, str(path))
    assert output.normal_exit and len(output.modes) == 3 * atoms - 6
    assert all(m.intensity is not None for m in output.modes)
    assert any(f < 0 for _, f in output.frequencies) == imaginary
