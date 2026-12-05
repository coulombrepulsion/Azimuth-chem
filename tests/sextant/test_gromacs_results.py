"""The result of a GROMACS run (modules/sextant/gromacs_results.py).

Oracle: md_energy.xvg written by the chain of Azimuth with GROMACS 2026.3 (tests/data/gromacs/NOTICE.md) — 501 frames,
0–50 ps after 70 ps of equilibration; its averages counted here independently with the statistics module: SPC/E water
at 300 K and 1 bar has a density near 0.997–1.00 g/cm³ (Berendsen et al. 1987), and the thermostat keeps 300 K.
"""

import statistics
from pathlib import Path

import pytest

from modules.sextant import gromacs_results as gr

DATA = Path(__file__).resolve().parents[1] / 'data' / 'gromacs'


def test_the_energies_of_a_real_run():
    series = gr.read_xvg((DATA / 'md_energy.xvg').read_text(encoding='utf-8'))
    assert len(series.time) == 501 and series.time[0] == 0.0 and series.time[-1] == pytest.approx(50.0)
    assert list(series.columns) == ['Potential', 'Kinetic En.', 'Total Energy', 'Temperature', 'Pressure', 'Density']
    assert series.units['Density'] == 'kg/m^3' and series.units['Temperature'] == 'K'
    found = gr.summary(series)
    density = series.columns['Density']
    assert found['Density'][0] == pytest.approx(statistics.fmean(density))
    assert 0.995 < found['Density'][0] / 1000 < 1.002
    assert found['Temperature'][0] == pytest.approx(300.0, abs=1.0)
    # the error of block averages: five blocks of 100 frames, standard deviation of their means / √5
    means = [statistics.fmean(density[k * 100:(k + 1) * 100]) for k in range(5)]
    assert found['Density'][1] == pytest.approx(statistics.stdev(means) / 5 ** 0.5)
    text = gr.lines(series)
    assert text[0].startswith('Рабочая МД: 501 кадров энергии, 0–50 пс')
    assert any(line.startswith('Плотность: 0.99') and line.endswith('г/см³') for line in text)


def test_the_rmsd_of_a_protein(tmp_path):
    # gmx rms writes one column without a legend: named RMSD, in nm
    assert gr.rmsd(tmp_path) is None
    (tmp_path / 'md_rmsd.xvg').write_text('# gmx rms\n@    title "RMSD"\n@    yaxis  label "RMSD (nm)"\n'
                                          '0.000 0.0000005\n10.000 0.10\n20.000 0.12\n')
    found = gr.rmsd(tmp_path)
    assert found.time == (0.0, 10.0, 20.0) and found.columns['RMSD'][1] == 0.1 and found.units == {'RMSD': 'nm'}
    assert gr.lines(found)[1] == 'RMSD остова белка: 0.07 nm'  # too few values for an error of blocks


def test_the_rmsd_of_crambin():
    # a real run of the chain of a protein (tests/data/gromacs/NOTICE.md): crambin stays folded — the RMSD of its
    # backbone levels off below 0.1 nm in 100 ps (a folded protein: 0.1–0.2 nm at most)
    import shutil
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        shutil.copy(DATA / 'crambin_rmsd.xvg', Path(folder) / 'md_rmsd.xvg')
        found = gr.rmsd(folder)
    values = found.columns['RMSD']
    assert len(values) == 101 and found.time[-1] == pytest.approx(100.0) and values[0] < 0.001
    assert 0.04 < statistics.fmean(values) < 0.08 and max(values) < 0.1


def test_a_folder_and_bad_files(tmp_path):
    assert gr.folder_result(tmp_path) == (None, None)
    (tmp_path / 'md_energy.xvg').write_bytes((DATA / 'md_energy.xvg').read_bytes())
    (tmp_path / 'md.xtc').write_bytes(b'')
    series, trajectory = gr.folder_result(tmp_path)
    assert len(series.time) == 501 and trajectory == tmp_path / 'md.xtc'
    (tmp_path / 'md_whole.xtc').write_bytes(b'')
    assert gr.folder_result(tmp_path)[1] == tmp_path / 'md_whole.xtc'  # the whole molecules first
    with pytest.raises(ValueError):
        gr.read_xvg('# nothing\n@ title "x"\n')
    series = gr.read_xvg('@ s0 legend "Unknown"\n0 1\n1 3\n')
    assert series.columns == {'Unknown': (1.0, 3.0)} and series.units == {'Unknown': ''}
