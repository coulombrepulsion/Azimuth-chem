"""MACE for crystals (modules/sextant/mace_crystal.py, modules/spectrum/readers/mace_crystal.py, the program «mace» of
azimuth/headless_crystal.py, its installation in modules/sextant/install_tools.py).

Oracles:
  * the real outputs of tests/data/mace (mace-torch 0.3.17, MACE-MP-0 «small», silicon; README.md there): V₀ = 20.3996
    Å³ per atom (a₀ = 5.4648 Å), B₀ = 72.03 GPa — the numbers the notebook of practicum 16 of the course gives by ASE;
    the optical mode at Γ 11.4646 THz in the supercell 3 × 3 × 3;
  * the script is checked as text and compiled; it is not run here (MACE is not in the environment of the tests).
"""
import ast
import json
from pathlib import Path

import pytest

from azimuth import headless_crystal as hc
from modules.compass.chemistry import crystal as cr
from modules.sextant import install_tools, mace_crystal as mc
from modules.spectrum.readers import mace_crystal as reader

DATA = Path(__file__).resolve().parents[1] / 'data' / 'mace'
SILICON = ("data_Si\n_cell_length_a 5.431\n_cell_length_b 5.431\n_cell_length_c 5.431\n"
           "_space_group_name_H-M_alt 'F d -3 m'\nloop_\n_atom_site_label\n_atom_site_fract_x\n_atom_site_fract_y\n"
           '_atom_site_fract_z\nSi1 0 0 0\n')


def settings_of(text):
    line = next(x for x in text.splitlines() if x.startswith('SETTINGS = '))
    return ast.literal_eval(line[len('SETTINGS = '):])


def test_the_script():
    silicon = cr.primitive(cr.parse_cif(SILICON))
    text = mc.mace_script(silicon, 'Энергия', mc.Options(), model_file='/m/small.model', threads=3)
    compile(text, 'azimuth.py', 'exec')
    s = settings_of(text)
    assert s['task'] == 'scf' and len(s['atoms']) == 2 and s['model_file'] == '/m/small.model' and s['threads'] == 3
    assert '@TITLE@' not in text and '@SETTINGS@' not in text and 'mace_mp(' in text
    eos = settings_of(mc.mace_script(silicon, mc.EOS_TASK, mc.Options(volumes=(0.6, 0.8, 1.0, 1.2, 1.5))))
    assert eos['task'] == 'eos' and eos['volumes'] == [0.6, 0.8, 1.0, 1.2, 1.5]
    phonons = settings_of(mc.mace_script(silicon, mc.PHONON_TASK, mc.Options()))
    assert phonons['supercell'] == [3, 3, 3] and phonons['freq_file'] == 'azimuth.freq'  # edges of 10 Å at least
    assert phonons['qpoints'] and phonons['ticks'][0][0] == 0 and 'Γ' in {t[1] for t in phonons['ticks']}
    # the path of the lattice of the file (face-centred cubic) is given by the caller, as headless_crystal does
    from modules.sextant import qe_paths

    whole_path = qe_paths.path(cr.parse_cif(SILICON), cr.primitive_basis(cr.parse_cif(SILICON)))
    named = settings_of(mc.mace_script(silicon, mc.PHONON_TASK, mc.Options(), whole_path.fractions,
                                       mc.path_ticks(whole_path)))
    assert {'Γ', 'X', 'L', 'W'} <= {t[1] for t in named['ticks']} and len(named['qpoints']) == len(whole_path.fractions)
    asked = settings_of(mc.mace_script(silicon, mc.PHONON_TASK, mc.Options(phonon_supercell=(2, 2, 2))))
    assert asked['supercell'] == [2, 2, 2]
    whole = cr.parse_cif(SILICON)
    md = settings_of(mc.mace_script(whole, mc.MD_TASK, mc.Options(temperatures=(300.0, 2500.0), friction=0.02)))
    assert md['supercell'] == [2, 2, 2] and md['temperatures'] == [300.0, 2500.0] and md['friction'] == 0.02
    assert md['equilibration'] == 300 and md['production'] == 1200 and md['every'] == 10 and md['timestep'] == 1.0


def test_what_is_refused():
    silicon = cr.primitive(cr.parse_cif(SILICON))
    for task, options in (('Зонная структура', mc.Options()), ('Энергия', mc.Options(model='huge')),
                          (mc.EOS_TASK, mc.Options(volumes=(0.9, 1.0, 1.1))), (mc.MD_TASK, mc.Options(temperatures=())),
                          (mc.MD_TASK, mc.Options(production=0)), (mc.PHONON_TASK, mc.Options(phonon_supercell=(2, 2)))):
        with pytest.raises(ValueError):
            mc.mace_script(silicon, task, options)
    polonium = cr.parse_cif(SILICON.replace('Si1', 'Po1'))
    with pytest.raises(ValueError, match='Po'):
        mc.mace_script(polonium, 'Энергия', mc.Options())


def test_the_real_outputs_are_read():
    eos = reader.summary((DATA / 'si_eos.out').read_text(encoding='utf-8'))
    assert eos['done'] and eos['converged'] and eos['program'] == 'MACE 0.3.17' and eos['model'] == 'small'
    assert eos['atoms'] == 2 and eos['energy_ev_per_atom'] == pytest.approx(-5.36933, abs=1e-5)
    found = eos['equation_of_state']
    assert found['v0_per_atom'] == pytest.approx(20.3996, abs=1e-4) and found['b0_gpa'] == pytest.approx(72.033, abs=1e-3)
    assert found['b0_prime'] == pytest.approx(4.1713, abs=1e-4) and len(found['points']) == 7 and found['inside']
    assert (8 * found['v0_per_atom']) ** (1 / 3) == pytest.approx(5.4648, abs=1e-4)  # a₀ of the notebook
    assert 5.431 * found['scale_at_v0'] == pytest.approx(5.4648, abs=1e-4)
    phonons = reader.summary((DATA / 'si_phonons.out').read_text(encoding='utf-8'))['phonons']
    assert phonons['supercell'] == [3, 3, 3] and phonons['supercell_atoms'] == 54
    assert phonons['gamma_thz'][3:] == pytest.approx([11.4646] * 3, abs=1e-4) and max(map(abs, phonons['gamma_thz'][:3])) < 1e-4
    at = {p['label']: p['thz'] for p in phonons['points_thz']}
    assert at['X'] == pytest.approx([4.6048, 4.6048, 9.1791, 9.1791, 10.5058, 10.5058], abs=1e-4)
    assert at['L'] == pytest.approx([3.2654, 3.2654, 8.4059, 9.5187, 11.0465, 11.0465], abs=1e-4)
    relaxed = reader.summary((DATA / 'si_vc_relax.out').read_text(encoding='utf-8'))
    assert relaxed['converged'] and relaxed['steps'] >= 2 and abs(relaxed['pressure_gpa']) < 0.1
    assert reader.summary('nothing of ours') == {'program': 'MACE', 'done': False, 'converged': False}
    cut = (DATA / 'si_eos.out').read_text(encoding='utf-8').split('@@AZIMUTH {"kind": "result"')[0]
    running = reader.summary(cut)
    assert not running['done'] and running['equation_of_state']['unfinished'] and running['progress']['kind'] == 'eos_point'
    failed = reader.summary('@@AZIMUTH {"kind": "start", "program": "MACE"}\n@@AZIMUTH {"kind": "error", "type": "ValueError", "message": "no"}')
    assert failed['error'] == 'ValueError: no' and not failed['done']


def test_the_program_of_the_server(tmp_path, monkeypatch):
    assert 'mace' in hc.PROGRAMS and hc.tasks('mace') == list(mc.TASKS)
    offered = hc.options('mace')
    assert offered['settings']['temperatures'] == [300.0] and offered['models'] == ['small'] and 'eV' in offered['note']
    with pytest.raises(ValueError, match='not installed'):
        monkeypatch.setattr(install_tools, 'mace_model', lambda root=None, name='small': None)
        hc.prepare('mace', {'cif': SILICON}, {'task': 'Энергия'})
    model = tmp_path / 'small.model'
    model.write_bytes(b'model')
    python = tmp_path / 'python'
    python.write_text('', encoding='utf-8')
    monkeypatch.setattr(install_tools, 'mace_model', lambda root=None, name='small': model)
    monkeypatch.setattr(install_tools, 'mace_program', lambda root=None, windows=None: python)
    made = hc.prepare('mace', {'cif': SILICON, 'title': 'Si'}, {
        'task': mc.MD_TASK, 'primitive': False, 'temperatures': [300, 1200], 'md_supercell': [2, 2, 2], 'processes': 4})
    assert made.program == 'mace' and made.atoms == 8 and made.steps[0][0] == 'azimuth.py'
    s = settings_of(made.steps[0][2])
    assert s['temperatures'] == [300.0, 1200.0] and s['supercell'] == [2, 2, 2] and s['threads'] == 4
    assert s['model_file'] == str(model)
    small = hc.prepare('mace', {'cif': SILICON}, {'task': mc.PHONON_TASK, 'phonon_supercell': [3, 3, 3]})
    assert small.atoms == 2 and settings_of(small.steps[0][2])['supercell'] == [3, 3, 3]
    for wrong in ({'functional': 'pbe'}, {'temperatures': 'hot', 'task': mc.MD_TASK}, {'task': 'Зонная структура'}):
        with pytest.raises(ValueError):
            hc.prepare('mace', {'cif': SILICON}, wrong)
    job = hc.job(made, tmp_path / 'jobs')
    assert job.kind == 'mace' and job.command == (str(python), 'azimuth.py') and job.output.name == 'mace.out'
    assert (job.folder / 'azimuth.py').is_file() and job.env['OMP_NUM_THREADS'] == '4'
    assert json.loads((job.folder / 'file_cell.json').read_text(encoding='utf-8'))['a'] == 5.431
    job.output.write_text((DATA / 'si_eos.out').read_text(encoding='utf-8'), encoding='utf-8')
    found = hc.result(job.folder)
    assert found['normal_exit'] and found['equation_of_state']['cell_of_the_file_at_v0']['a'] == pytest.approx(5.4648, abs=1e-4)
    assert found['cell']['alpha'] == pytest.approx(60.0, abs=1e-3) and 'cell_rows' not in found
    with pytest.raises(ValueError, match='not sent to a server'):
        hc.server_folder(made, tmp_path / 'server')


def test_the_installation():
    argv = install_tools.command('conda', '/r', ['mace'])
    assert 'create' in argv and argv[argv.index('-p') + 1].replace('\\', '/').endswith('.tools/mace')
    assert any(a.startswith('pytorch') and 'cpu' in a for a in argv) and 'phonopy' in argv and 'ase' in argv
    file, url, sha256 = install_tools.MACE_MODELS['small']
    assert url.endswith(file) and url.startswith('https://github.com/ACEsuit/mace-mp/') and len(sha256) == 64
    assert install_tools.MACE_PIP == ('mace-torch==0.3.17',)
    compile(install_tools.MACE_CHECK.format(file=file), 'check', 'exec')
    assert install_tools.places('/r', ['mace']) == [install_tools.mace_prefix('/r')]
    from azimuth import headless_install
    from modules.sextant import install_actions

    assert 'mace' in headless_install.packages_here() and install_actions.NAMES['mace'] == 'MACE'
    assert 'mace' in dict(install_actions.TABS)['Кристаллы']
