"""AIMNet2 of Sextant (modules/sextant/aimnet2_inputs.py, 0.371.0) and the reading of its output
(modules/spectrum/readers/aimnet2_out.py).

Oracles: the elements of AIMNet2 (isayevlab/aimnetcentral: H, B, C, N, O, F, Si, P, S, Cl, As, Se, Br, I); its models
(the registry of aimnet 0.2.6: «aimnet2» — ωB97M-D3, «aimnet2-b973c», open shells «aimnet2-nse»); the records of the
PySCF script that Spectrum reads.
"""

import ast

import pytest

from azimuth.core import Calculation, read_xyz
from modules.sextant import aimnet2_inputs, inputs
from modules.spectrum.readers.outputs import program, read_any as read_output

WATER = read_xyz('3\nwater\nO 0 0 0.117\nH 0.757 0 -0.469\nH -0.757 0 -0.469\n')


def settings(script):
    line = next(l for l in script.splitlines() if l.startswith('SETTINGS = '))
    return ast.literal_eval(line[len('SETTINGS = '):])


def test_the_script_and_its_settings():
    calc = Calculation(task='Оптимизация + частоты', method='AIMNet2', dispersion='', cores=2)
    files = inputs.input_files('aimnet2', WATER, calc)
    (name, script), = files.items()
    assert name.endswith('.py') and 'AIMNet2' in name
    compile(script, name, 'exec')
    s = settings(script)
    assert s['model'] == 'aimnet2' and s['optimize'] and s['frequencies'] and s['cores'] == 2 and s['fmax'] == 0.02
    b973c = settings(aimnet2_inputs.aimnet2_script(WATER, Calculation(task='Энергия', method='AIMNet2 (B97-3c)',
                                                                      dispersion='')))
    assert b973c['model'] == 'aimnet2-b973c' and not b973c['optimize']
    radical = read_xyz('2\nOH\nO 0 0 0\nH 0 0 0.97\n')
    open_shell = settings(aimnet2_inputs.aimnet2_script(radical, Calculation(task='Энергия', method='AIMNet2',
                                                                             dispersion='', multiplicity=2)))
    assert open_shell['model'] == 'aimnet2-nse' and open_shell['multiplicity'] == 2


@pytest.mark.parametrize('molecule, calc, words', [
    (read_xyz('1\nNa\nNa 0 0 0\n'), dict(charge=1), 'обучен на'),
    (WATER, dict(solvent='water'), 'в газе'),
    (WATER, dict(dispersion='D3BJ'), 'D3'),  # refused by the form itself: no parameters for it
    (WATER, dict(task='Спектр UV-Vis (TD-DFT)'), 'задачу'),
    (read_xyz('2\nOH\nO 0 0 0\nH 0 0 0.97\n'), dict(multiplicity=2, method='AIMNet2 (B97-3c)'), 'Открытую оболочку'),
])
def test_what_is_not_written_for_aimnet2(molecule, calc, words):
    options = dict(task='Энергия', method='AIMNet2', dispersion='')
    options.update(calc)
    with pytest.raises(ValueError, match=words):
        aimnet2_inputs.aimnet2_script(molecule, Calculation(**options))


def test_the_output_is_read_with_its_charges_and_modes():
    records = [
        {'kind': 'start', 'program': 'AIMNet2', 'version': '0.2.6', 'method': 'AIMNet2', 'basis': '', 'model': 'aimnet2'},
        {'kind': 'geometry', 'atoms': [['O', 0, 0, 0.117], ['H', 0.757, 0, -0.469], ['H', -0.757, 0, -0.469]]},
        {'kind': 'step', 'cycle': 1, 'energy': -76.42, 'atoms': [['O', 0, 0, 0.117], ['H', 0.757, 0, -0.469],
                                                                   ['H', -0.757, 0, -0.469]]},
        {'kind': 'step', 'cycle': 2, 'energy': -76.43, 'atoms': [['O', 0, 0, 0.12], ['H', 0.76, 0, -0.47],
                                                                   ['H', -0.76, 0, -0.47]]},
        {'kind': 'optimized', 'cycles': 2},
        {'kind': 'energy', 'energy': -76.43, 'atoms': [['O', 0, 0, 0.12], ['H', 0.76, 0, -0.47], ['H', -0.76, 0, -0.47]]},
        {'kind': 'dipole', 'au': [0.0, 0.0, 0.8]},
        {'kind': 'charges', 'aimnet2': [-0.7, 0.35, 0.35]},
        {'kind': 'frequencies', 'atoms': [['O', 0, 0, 0.12], ['H', 0.76, 0, -0.47], ['H', -0.76, 0, -0.47]],
         'modes': [{'frequency': f, 'ir': 50.0, 'vector': [[0, 0, 0.1], [0.5, 0, -0.4], [-0.5, 0, -0.4]]}
                   for f in (1600.0, 3700.0, 3800.0)]},
        {'kind': 'done'},
    ]
    import json

    text = 'Azimuth\n' + ''.join('@@AZIMUTH ' + json.dumps(r) + '\n' for r in records)
    assert program(text) == 'AIMNet2'
    out = read_output(text)
    assert out.program == 'AIMNet2 0.2.6' and out.normal_exit and out.optimization_converged
    assert out.energies[-1] == pytest.approx(-76.43) and [f for _, f in out.frequencies] == [1600.0, 3700.0, 3800.0]
    assert out.properties.charges['aimnet2'] == (-0.7, 0.35, 0.35)


def test_the_outputs_of_a_real_run_on_the_mac():
    from pathlib import Path

    data = Path(__file__).parents[1] / 'data' / 'aimnet2'
    water = read_output((data / 'water_optfreq.out').read_text(encoding='utf-8'))
    assert water.program == 'AIMNet2 0.2.6' and water.normal_exit and water.optimization_converged
    assert water.energies[-1] == pytest.approx(-76.4770514636736, abs=1e-9)
    assert [round(f) for _, f in water.frequencies] == [1594, 3790, 3941]
    assert sum(water.properties.charges['aimnet2']) == pytest.approx(0, abs=1e-5)
    ethanol = read_output((data / 'ethanol_opt.out').read_text(encoding='utf-8'))
    assert ethanol.optimization_converged and len(ethanol.steps) == 12 and len(ethanol.geometry.atoms) == 9
