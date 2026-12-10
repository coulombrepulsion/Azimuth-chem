"""GAMESS built from the sources the user downloaded (modules/sextant/gamess_build.py, 0.374.2).

Oracles: the variables the interactive script config of GAMESS 2024.2.1 writes into install.info (its step
«dump_install_info») for mac64, gfortran, vecLib and sockets; the three lines of rungms it tells the user to edit
(SCR, USERSCR, GMSPATH); the names rungms accepts for a job (0-9A-Za-z-_./).
"""

import os

import pytest

from azimuth import core
from modules.sextant import gamess_build as gb
from modules.sextant import runner

RUNGMS = """#!/bin/csh -f
#  comment
set TARGET=sockets
set SCR=~/gamess/restart
set USERSCR=~/gamess/restart
set GMSPATH=~/gamess
set DEL_OLD=yes
source $GMSPATH/gms-files.csh
"""


def _sources(folder):
    for name in ('comp', 'compall', 'lked', 'rungms', 'Makefile'):
        (folder / name).write_text(RUNGMS if name == 'rungms' else '#\n')
    (folder / 'source').mkdir()
    (folder / 'ddi').mkdir()
    (folder / 'ddi' / 'compddi').write_text('#\n')
    (folder / 'VERSION.md').write_text('# Commit ID\nabc\n# Version\nv2024.2.1\n')
    return folder


def test_the_folder_of_the_sources_is_known(tmp_path):
    assert not gb.is_sources(tmp_path)
    _sources(tmp_path)
    assert gb.is_sources(tmp_path)
    assert gb.sources_version(tmp_path) == 'v2024.2.1'
    assert gb.sources_version(tmp_path / 'none') == ''


def test_install_info_as_config_writes_it(tmp_path):
    text = gb.install_info(tmp_path / 'gamess', '13.3')
    values = dict(line.split()[1:3] for line in text.splitlines() if line.startswith('setenv') and len(line.split()) > 2)
    assert values['GMS_TARGET'] == 'mac64' and values['GMS_FORTRAN'] == 'gfortran'
    assert values['GMS_GFORTRAN_VERNO'] == '13.3' and values['GMS_MATHLIB'] == 'vecLib'
    assert values['GMS_DDI_COMM'] == 'sockets' and values['GMS_VERSION'] == '00'
    assert values['GMS_PATH'] == values['GMS_BUILD_DIR'] == str(tmp_path / 'gamess')
    for name in ('GMS_OPENMP', 'GMS_LIBXC', 'GMS_MDI', 'TINKER', 'VB2000', 'NBO', 'RISM', 'NEO', 'XMVB'):
        assert values[name] == 'false'
    assert text.startswith('#!/bin/csh -f')


def test_rungms_set_up_for_azimuth(tmp_path):
    text = gb.set_up_rungms(RUNGMS, tmp_path / 'gamess')
    assert '~/gamess' not in text
    assert f'set GMSPATH={tmp_path / "gamess"}' in text
    assert 'set SCR=$TMPDIR/azimuth-gamess-$$' in text and 'mkdir -p $SCR' in text
    assert 'if ("$cwd" !~ "* *") set USERSCR=$cwd' in text
    lines = text.splitlines()
    assert lines[0] == '#!/bin/csh -f' and lines.index('set TARGET=sockets') < lines.index('mkdir -p $SCR')
    assert lines.index('mkdir -p $SCR') < lines.index('source $GMSPATH/gms-files.csh')
    with pytest.raises(ValueError):
        gb.set_up_rungms('#!/bin/csh\n', tmp_path)


def test_a_finished_build_is_found(tmp_path, monkeypatch):
    home = gb.gamess_home(tmp_path)
    assert home == tmp_path / '.tools' / 'gamess' / 'gamess'
    home.mkdir(parents=True)
    script = home / 'rungms'
    script.write_text(RUNGMS)
    script.chmod(0o755)
    assert gb.gamess_program(tmp_path) is None  # no programs yet
    for name in ('gamess.00.x', 'ddikick.x'):
        (home / name).write_text('')
    assert gb.gamess_program(tmp_path) == script
    if os.name != 'nt':
        monkeypatch.setattr('modules.sextant.install_tools.tool_roots', lambda: [tmp_path])
        assert runner.find_program('gamess', path_env='', home=tmp_path / 'home') == script


def test_a_path_with_a_space_builds_elsewhere(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setattr(gb.Path, 'home', classmethod(lambda cls: tmp_path))
    assert gb.gamess_prefix(tmp_path / 'Application Support' / 'Azimuth') == tmp_path / '.azimuth' / 'gamess'


def test_build_refuses_what_is_not_the_sources(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(gb, 'buildable', lambda: True)
    assert gb.build('conda', tmp_path, tmp_path / 'nothing') == 2
    assert 'is not the folder of the sources of GAMESS' in capsys.readouterr().out
    monkeypatch.setattr(gb, 'buildable', lambda: False)
    assert gb.build('conda', tmp_path, _sources(tmp_path)) == 2


def test_the_name_of_a_gamess_job_has_no_plus(monkeypatch):
    monkeypatch.setattr(core, 'calculation_title', lambda molecule, calculation, kind: 'water B3LYP+D3')
    assert core.file_base(None, None, 'gamess') == 'water_B3LYP_D3'
    assert core.file_base(None, None, 'orca') == 'water_B3LYP+D3'
