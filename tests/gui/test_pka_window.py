"""«Инструменты → pKa в воде…» (modules/spectrum/views/pka_view.py): species typed in (reaction.typed_species) instead
of files; the numbers against pka.relative / pka.absolute; a COSMO-RS run of ORCA 6.1.1 (tests/data/cosmors) gives ΔG."""

from pathlib import Path

import pytest

from tests.gui_support import *  # noqa: F401,F403

DATA = Path(__file__).resolve().parents[1] / 'data' / 'cosmors'


def test_the_pka_window(window):
    from modules.spectrum.analysis import pka, reaction

    made = {
        'ha': reaction.typed_species('ha', -229.0, 0.06, 0.065, 0.035, formula='C2H4O2', charge=0),
        'a': reaction.typed_species('a', -228.5, 0.05, 0.055, 0.025, formula='C2H3O2', charge=-1),
        'hb': reaction.typed_species('hb', -189.8, 0.03, 0.035, 0.01, formula='CH2O2', charge=0),
        'b': reaction.typed_species('b', -189.3, 0.02, 0.025, 0.0, formula='CHO2', charge=-1),
    }
    dialog = window.spectrum_tools.pka_dialog()
    dialog.read = lambda path, label: made[label]
    assert dialog.compute() is None and 'Нужны результаты' in dialog.note.text()
    for role, name in zip(('acid', 'base', 'reference_acid', 'reference_base'), ('ha', 'a', 'hb', 'b')):
        dialog.set_result(role, f'/x/{name}.out')
    for role, value in (('acid', -7.0), ('base', -80.0), ('reference_acid', -6.5), ('reference_base', -79.0)):
        dialog.solvations[role].setValue(value)
    dialog.reference.setCurrentIndex(dialog.reference.findData('муравьиная кислота'))
    assert dialog.reference_pka.value() == 3.75
    states = {r: pka.State(reaction.value(made[n], 'G'), dialog.solvations[r].value()) for r, n in
              zip(('acid', 'base', 'reference_acid', 'reference_base'), ('ha', 'a', 'hb', 'b'))}
    expected = pka.relative(states['acid'], states['base'], states['reference_acid'], states['reference_base'], 3.75)
    assert dialog.compute() == pytest.approx(expected, abs=1e-9)
    assert dialog.result.text() == f'pKa = {expected:.2f}'.replace('.', ',').replace('-', '−')
    assert '⚠' not in dialog.note.text()
    dialog.mode.setCurrentIndex(dialog.mode.findData('absolute'))
    assert not dialog.reference.isVisibleTo(dialog)
    assert dialog.compute() == pytest.approx(pka.absolute(states['acid'], states['base']), abs=1e-9)
    # a wrong pair is said
    made['a'] = reaction.typed_species('a', -228.5, 0.05, 0.055, 0.025, formula='C2H4O2', charge=0)
    dialog.set_result('base', '/x/a.out')
    assert 'заряд основания' in dialog.note.text()
    dialog.close()


def test_the_solvation_of_a_run(tmp_path):
    import gzip

    from modules.spectrum.analysis import cosmors
    from modules.spectrum.views.pka_view import solvation_of_run

    out = tmp_path / 'acoh.out'
    out.write_bytes(gzip.decompress((DATA / 'acoh_orca611.out.gz').read_bytes()))
    assert solvation_of_run(out) == -7.396343  # printed by ORCA
    mac = tmp_path / 'mac'
    mac.mkdir()
    import shutil

    for name in ('acoh.out', 'acoh.json', 'acoh.solute.orcacosmo.gz', 'acoh.solvent.orcacosmo.gz'):
        shutil.copy(DATA / name, mac / name)
    assert solvation_of_run(mac / 'acoh.out') == pytest.approx(cosmors.solvation_of_job(cosmors.job(DATA / 'acoh.json')))
    assert solvation_of_run(mac / 'acoh.json') == pytest.approx(-7.3899, abs=1e-3)  # 0.318.1: σ_corr, C++ classes
    with pytest.raises(ValueError):
        solvation_of_run(DATA / 'NOTICE.md')
