"""openCOSMO-RS computed here (modules/spectrum/analysis/cosmors.py) against the programs of its authors.

Oracles (tests/data/cosmors/NOTICE.md): the reference numbers of the tests of openCOSMO-RS_py (TUHH) — those of
its C++ program openCOSMO-RS_cpp (the one ORCA 6 calls) for the version 25a without polarizabilities: ΔG of
solvation in water of 1,1,1,2-tetrachloroethane and methanol with arbitrary gas energies −1453.123 and −115.5 Eh —
−292015.141049 and −177.344966 kcal/mol; the Staverman–Guggenheim term (z 10, A_std 47.999 Å²) of the mixture
0.2 / 0.5 / 0.3 — −0.262550192, 0.001227582, −0.143122763; and of its Python program with the first ORCA parameters:
ln γ∞ of tetrachloroethane in water, residual 9.737092773, combinatorial −1.050818792 (to 1e-5: both stop
COSMOSPACE at a relative change of 1e-6). Acetic acid: ΔG_solv measured −6.70 kcal/mol (Minnesota Solvation
Database); our geometry is not optimized, so only within 1 kcal/mol.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from modules.spectrum.analysis import cosmors

DATA = Path(__file__).resolve().parents[1] / 'data' / 'cosmors'


def surface(name):
    return cosmors.read(DATA / f'{name}.orcacosmo.gz')


def test_reading_an_orca_surface():
    water = surface('cpp_water')
    assert water.numbers == (8, 1, 1) and len(water.areas) == len(water.charges) == len(water.owners)
    assert abs(water.charges.sum()) < 0.01  # a neutral molecule: the screening charge is zero
    old = surface('water_old')  # the older file: no atomic numbers beside the radii — they come from the XYZ
    assert old.numbers == (8, 1, 1) and old.area > 30
    acid = surface('acoh.solute')
    # the energy with the corrected dielectric energy: −229.205030268 − (−0.014744717) + (−0.014699078)
    assert acid.energy == pytest.approx(-229.205030268431 + 0.014744717 - 0.014699078, abs=1e-9)


def test_activity_coefficients_as_the_python_program():
    solute, water = surface('tetrachloroethane_old'), surface('water_old')
    residual, combinatorial = cosmors.activity([solute, water], [0.0, 1.0], model=cosmors.DEFAULT_ORCA)
    pure_res, pure_comb = cosmors.activity([solute, water], [1.0, 0.0], model=cosmors.DEFAULT_ORCA)
    assert residual[0] - pure_res[0] == pytest.approx(9.737092773371355, abs=1e-5)
    assert combinatorial[0] - pure_comb[0] == pytest.approx(-1.050818792360915, abs=1e-8)


def test_solvation_and_the_combinatorial_term_as_the_cpp_program():
    files = [surface(f'cpp_{n}') for n in ('1112tetrachloroethane', 'methanol', 'water')]
    model = cosmors.MODEL_25A_NO_POLARIZABILITY
    found = cosmors.solvation(files[:2], files[2], [-1453.123, -115.5], [0, 0], model=model)
    assert found == pytest.approx([-292015.141049, -177.344966], abs=1e-4)
    _, combinatorial = cosmors.activity(files, [0.2, 0.5, 0.3], model=replace(model, z=10.0, a_std=47.999))
    assert list(combinatorial) == pytest.approx([-0.262550192, 0.001227582, -0.143122763], abs=1e-6)


def test_the_job_of_orca_on_this_computer():
    job = cosmors.job(DATA / 'acoh.json')
    assert job.e_gas == -229.192479417645 and job.rings == 0 and job.temperature == 298.15
    assert job.model.a_eff == 5.925 and job.model.tau[53] == 0.213 and job.model.eta == -4.448
    assert job.solvent.name == 'acoh.solvent.orcacosmo.gz'
    acid = cosmors.solvation_of_job(job)
    assert acid == pytest.approx(-6.70, abs=1.0)
    anion = cosmors.solvation_of_job(cosmors.job(DATA / 'aco.json'))
    assert -95 < anion < -70  # an anion: −77.6 measured (Kelly, Cramer, Truhlar 2006)
    assert cosmors.find_job(DATA, 'acoh') == DATA / 'acoh.json' and cosmors.find_job(DATA, 'nothing') is None


def test_the_output_of_orca_and_the_line_of_spectrum(tmp_path):
    # ORCA 6.0.1 for macOS ran the three single points and stopped at «openCOSMORS: No such file or directory»
    import shutil

    from modules.spectrum.readers.orca import read_output
    from modules.spectrum.workspace import SpectrumWorkspace

    output = read_output((DATA / 'acoh.out').read_text(encoding='utf-8'))
    found = output.cosmors
    assert found['solvent'] == 'water' and found['missing'] and found['orca'] is None
    assert (found['gas'], found['cpcm'], found['solvent_cpcm']) == (-229.192479417645, -229.205030268431,
                                                                   -76.479236610791)
    assert output.error_module == 'OpenCOSMO-RS' and not output.energies  # not an energy for the reaction diagram
    assert SpectrumWorkspace.cosmors_text(output, None).startswith('\nCOSMO-RS: рядом с файлом нет задания')
    for name in ('acoh.out', 'acoh.json', 'acoh.solute.orcacosmo.gz', 'acoh.solvent.orcacosmo.gz'):
        shutil.copy(DATA / name, tmp_path / name)
    line = SpectrumWorkspace.cosmors_text(output, str(tmp_path / 'acoh.out'))
    value = cosmors.solvation_of_job(cosmors.job(DATA / 'acoh.json'))
    assert f'{value:.2f}'.replace('-', '−') + ' ккал/моль' in line and 'water' in line
    assert 'нет программы openCOSMORS' in line
    assert 'В октаноле: ' in line and 'logP (октанол/вода) = ' in line  # 0.316.0


def test_against_orca_611_with_its_own_opencosmors():
    # ORCA 6.1.1 for Linux on the server with its own openCOSMORS, on its own files (0.318.1, 2026-12-05): acetate
    # (geometry by hand) −85.020279, phenol (MMFF) −5.739891 kcal/mol — ours within 0.0005 (as for acetic and formic
    # acid, formate, hexane: 0.0002 at most). It takes σ_corr on the grid and the hydrogen-bond classes of the C++
    # program: with σ⊥ and any element a donor or acceptor (the Python 24a of TUHH) acetate was 0.137 kcal/mol off.
    import gzip
    from dataclasses import replace

    from modules.spectrum.readers.orca import read_output

    for name, atoms in (('aco611', 7), ('phenol611', 13)):
        output = read_output(gzip.decompress((DATA / f'{name}.out.gz').read_bytes()).decode('utf-8'))
        assert output.normal_exit and not output.cosmors['missing'] and len(output.geometry.atoms) == atoms
        job = cosmors.job(DATA / f'{name}.json')
        assert cosmors.solvation_of_job(job) == pytest.approx(output.cosmors['orca'], abs=5e-4)
    assert output.cosmors['orca'] == -5.739891
    aco = cosmors.job(DATA / 'aco611.json')
    old = replace(aco.model, descriptor='orth', hb='any')
    found = cosmors.solvation([cosmors.read(aco.solute)], cosmors.read(aco.solvent), [aco.e_gas], [0], model=old)[0]
    assert found == pytest.approx(-85.020279 - 0.137, abs=0.01)
    # the files of ORCA 6.0.1 here, the same geometries: acetic acid and acetate within 0.06 of 6.1.1
    for name, orca in (('acoh', -7.396343), ('aco', -85.020279)):
        assert abs(cosmors.solvation_of_job(cosmors.job(DATA / f'{name}.json')) - orca) < 0.06

def test_log_p_of_octanol_and_water():
    # 0.316.0: one run of «! COSMORS(water)» (ORCA 6.0.1 here, 2026-12-04; geometries of MMFF from SMILES) and the
    # surfaces of water and dry 1-octanol kept with the program (modules/spectrum/analysis/data/cosmors). Measured logP
    # (Sangster 1989; Hansch, Leo): methanol −0.77, phenol 1.46, hexane 3.90, chloroform 1.97; measured ΔG of hydration
    # (Minnesota Solvation Database): methanol −5.11, phenol −6.62, hexane 2.48, chloroform −1.07 kcal/mol. Ours at the
    # time of writing (0.318.1): logP −0.65, 1.46, 3.87, 2.28 (eight molecules: mean error 0.10).
    measured = {'methanol': (-0.77, -5.11), 'phenol': (1.46, -6.62), 'hexane': (3.90, 2.48), 'chloroform': (1.97, -1.07)}
    ours = {'methanol': -0.65, 'phenol': 1.46, 'hexane': 3.87, 'chloroform': 2.28}
    for name, (log_p, hydration) in measured.items():
        job = cosmors.job(DATA / f'logp_{name}.json')
        found, water, octanol = cosmors.log_p(job)
        assert found == pytest.approx(ours[name], abs=0.01)
        assert abs(found - log_p) < 0.35 and abs(water - hydration) < 1.0
        assert water == pytest.approx(cosmors.solvation_of_job(job), abs=1e-9)  # the water kept = that of the run
    assert cosmors.job(DATA / 'logp_phenol.json').rings == 6  # the atoms in rings — ORCA's count in the job
    octanol = cosmors.solvent_surface('octanol')
    assert len(octanol.numbers) == 27 and 155 < cosmors.molar_volume(octanol, cosmors.ORCA_24A) < 165  # measured 158.4
    with pytest.raises(ValueError):
        cosmors.solvent_surface('hexane')
