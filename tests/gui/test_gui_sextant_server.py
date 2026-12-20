"""Window tests — Sextant on a server: where to calculate, the server dialog, VPN, two calculations at once (from
test_gui_sextant.py)."""

from tests.gui_support import *  # noqa: F401,F403 — the fixtures app, window and the helpers
from tests.fake_programs import program_script


def test_sextant_where_to_calculate(window, app, monkeypatch, tmp_path):
    # «Этот компьютер» / «Сервер» — two switches with icons; for the server its profile instead of the program
    # found here, «Сервер…» instead of «Указать…»; the profile is kept without a password; a run on the server checks
    # the profile (the sending itself is the next stage)
    import time

    from modules.sextant import remote
    from modules.sextant.server_dialog import ServerDialog

    saved = {key: window.preferences.value(key) for key in (remote.WHERE_KEY, remote.PROFILE_KEY, remote.PROFILES_KEY,
                                                         remote.CURRENT_KEY, 'sextant_program')}
    try:
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('orca'))
        local, server = window.where_buttons['local'], window.where_buttons['server']
        from azimuth.ui import SegmentButton

        assert isinstance(local, SegmentButton) and local.glyph == 'computer' and server.glyph == 'server'
        window.run_tool.set_where('local')
        assert local.isChecked() and window.server_button.isHidden() and not window.choose_program_button.isHidden()
        # both only icons, the chosen one marked (nothing in Sextant unfolds)
        assert not local.expanded and not server.expanded and local.width() == server.width() == server.SMALL
        local.grab()
        for key in (remote.PROFILE_KEY, remote.PROFILES_KEY, remote.CURRENT_KEY):
            window.preferences.remove(key)
        server.click()
        assert window.where == 'server' and window.preferences.value(remote.WHERE_KEY) == 'server'
        assert server.isChecked() and not local.isChecked() and not server.expanded
        assert not window.server_button.isHidden() and window.choose_program_button.isHidden()
        assert 'не настроен' in window.program_path.text() and window.program_found.isHidden()
        dialog = ServerDialog(remote.ServerProfile(), window)
        # the login is the window; the settings of the server slide out on «Настройки сервера» (the window widens by
        # the panel, its left edge in place) and back
        assert dialog.settings_panel.isHidden() and not dialog.settings_shown()
        narrow = dialog.width()
        assert dialog.toggle_settings() and dialog.settings_shown() and dialog.width() > narrow + 300
        assert dialog.settings_button.text() == 'Скрыть настройки сервера'
        assert not dialog.toggle_settings() and dialog.settings_panel.isHidden() and dialog.width() == narrow
        dialog.accept()  # empty: refused, the reasons shown
        assert not dialog.problems.isHidden() and 'адрес' in dialog.problems.text()
        assert dialog.settings_shown() or 'папку' not in dialog.problems.text()  # a wrong folder: the settings out
        dialog.host.setText('10.0.0.5')
        dialog.user.setText('student')
        dialog.name.setText('Кластер')
        assert 'student@10.0.0.5:22' in dialog.preview.text() and 'найдётся на сервере' in dialog.preview.text()
        dialog.setup.setPlainText('module load orca-6.1.1')  # the environment lines instead of a start command
        assert 'module load orca-6.1.1' in dialog.preview.text() and dialog.profile().setup == 'module load orca-6.1.1'
        assert dialog.command.isHidden() and not dialog.probe_button.isHidden()
        dialog.setup.setPlainText('')
        dialog.close()
        if os.name != 'nt':  # OpenVPN Connect, a fake one: its profiles, connecting when the server does not answer
            import socket
            import sys

            calls = tmp_path / 'calls.txt'
            fake = tmp_path / 'OpenVPN Connect'
            fake = program_script(fake, f'#!{sys.executable}\nimport sys\nopen({str(calls)!r}, "a").write(" ".join(sys.argv[1:]) + "\\n")\n'
                            'print(\'[{"id": "17", "name": "lab", "host": "vpn.lab.ru"}]\')\n')
            probe = ServerDialog(dialog.profile(), window, connect_app=fake)
            assert [p.id for p in probe.load_vpn_profiles()] == ['17'] and probe.vpn.currentData() == '17'
            listening = socket.socket()
            listening.bind(('127.0.0.1', 0))
            listening.listen(1)
            probe.host.setText('127.0.0.1')
            probe.port.setValue(listening.getsockname()[1])
            assert probe.check() and '✓' in probe.status.text()
            listening.close()
            assert not probe.check() and probe.timer.isActive() and 'VPN' in probe.status.text()
            end = time.monotonic() + 10
            while '--connect-shortcut=17' not in (calls.read_text() if calls.exists() else '') and time.monotonic() < end:
                time.sleep(0.05)
            assert '--connect-shortcut=17' in calls.read_text()
            assert probe.profile().vpn_id == '17' and probe.profile().vpn_name.startswith('lab')
            # the VPN by hand: «Подключить VPN» asks for the profile of the list and waits for the server, «Отключить
            # VPN» asks OpenVPN Connect to disconnect; without a profile chosen there is nothing to connect
            probe.timer.stop()
            calls.write_text('')
            assert probe.vpn_on.isEnabled() and probe.vpn_off.isEnabled() and probe.vpn_on.toolTip() == 'Подключить VPN'
            assert probe.connect_vpn() and probe.timer.isActive() and 'окно скрыто' in probe.status.text()
            assert probe.disconnect_vpn() and not probe.timer.isActive() and 'отключает' in probe.status.text()
            end = time.monotonic() + 10
            while len((calls.read_text() if calls.exists() else '').split()) < 2 and time.monotonic() < end:
                time.sleep(0.05)
            # two programs started one after another write in the order the system runs them, not that of the clicks
            assert sorted(calls.read_text().split()) == ['--connect-shortcut=17', '--disconnect-shortcut']
            probe.vpn.setCurrentIndex(probe.vpn.findData(''))
            assert not probe.vpn_on.isEnabled() and probe.vpn_off.isEnabled() and not probe.connect_vpn()
            assert 'Выберите профиль VPN' in probe.status.text()
            probe.reject()
            assert not probe.timer.isActive()
        # several profiles: saved under their names, chosen from the list; the password never in the settings
        from modules.sextant import keychain

        window.preferences.remove(remote.PROFILES_KEY)
        many = ServerDialog(remote.ServerProfile(), window, connect_app=tmp_path / 'none', settings=window.preferences)
        assert many.objectName() == 'workspace' and not many.profiles.isHidden() and many.profiles.currentData() is None
        for title, host in (('Кластер', '10.0.0.5'), ('Дома', '192.168.1.2')):
            many.new_profile()
            many.name.setText(title)
            many.host.setText(host)
            many.user.setText('student')
            many.password.setText('secret-' + title)
            many.remember.setChecked(False)  # only for this run of the program
            assert many.save()
        stored = window.preferences.value(remote.PROFILES_KEY)
        assert [p.title() for p in remote.load_all(window.preferences)] == ['Кластер', 'Дома'] and 'secret' not in stored
        assert keychain.SESSION[keychain.service_for(remote.load(window.preferences))] == 'secret-Дома'
        many.profiles.setCurrentIndex(many.profiles.findData('Кластер'))
        assert many.host.text() == '10.0.0.5' and many.password.text() == 'secret-Кластер'
        assert [p.title() for p in many.remove_profile()] == ['Дома'] and many.host.text() == '192.168.1.2'
        many.reject()
        keychain.SESSION.clear()
        window.preferences.remove(remote.PROFILES_KEY)
        remote.save(window.preferences, dialog.profile())
        window.run_tool.refresh_program_path()
        assert window.program_path.text() == 'ORCA · Кластер' and 'student@10.0.0.5:22' in window.program_path.toolTip()
        # the run opens the server first; cancelled there (the password window, the VPN) — nothing is sent
        from modules.sextant import server_access

        opened = []
        monkeypatch.setattr(server_access, 'open_server', lambda parent, p, **k: opened.append(p.address()))
        assert window.run_tool.run_calculation() is None and window.job is None and opened == ['student@10.0.0.5:22']
        local.click()
        assert window.where == 'local' and window.server_button.isHidden()
    finally:
        window.run_tool.set_where('local')
        for key, value in saved.items():
            if value is None:
                window.preferences.remove(key)
            else:
                window.preferences.setValue(key, value)


@pytest.mark.skipif(os.name == 'nt', reason='the fake server is a set of POSIX scripts')
def test_sextant_runs_on_a_server(window, app, tmp_path, monkeypatch):
    # «Сервер» → the server is asked what it has, the number of processes chosen, the calculation goes there
    # (the fake SLURM server of tests/fake_server.py: ssh, scp, sbatch, squeue, scancel, orca on this computer), the
    # window shows it like a local run, the result comes back and opens; the processes reach the input and sbatch
    import time

    from PySide6.QtWidgets import QInputDialog

    from modules.sextant import keychain, remote
    from tests import fake_server

    server = fake_server.install(tmp_path, monkeypatch)
    monkeypatch.setenv('FAKE_ORCA_OUTPUT', str(Path(__file__).parents[1] / 'data' / 'orca_cclib' / 'dvb_gopt_orca6.0.out'))
    monkeypatch.setattr(keychain, '_lib', lambda: None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    asked = []

    def how_many(*args, **kw):  # no question — the processes are those of the panel
        asked.append(args)
        return 7, True

    monkeypatch.setattr(QInputDialog, 'getInt', how_many)
    saved = {key: window.preferences.value(key) for key in (remote.WHERE_KEY, remote.PROFILES_KEY, remote.CURRENT_KEY,
                                                         'sextant_program')}
    opened = []
    try:
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.preferences.remove(remote.PROFILES_KEY)
        remote.save(window.preferences, remote.ServerProfile('serv3', 'serv3.lab', 22, 'user', '~/azimuth/calculations',
                                                             setup='export AZ_TEST=1'))
        window.run_tool.set_where('server')
        window.cores.setValue(1)
        window.cores.setValue(3)  # set in the panel after the server was chosen: kept, not replaced by the advice
        # (a value other than the one there — the same value is no change, and the advice may take its place)
        window.task.setCurrentIndex(window.task.findText('Оптимизация'))
        monkeypatch.setattr(window.opening_tool, 'open_example_path', lambda path, go=True, done=None: (opened.append(path), done and done()))
        job = window.run_tool.run_calculation()
        assert job is not None and job.remote_dir.startswith('~/azimuth/calculations/') and window.job is job
        assert asked == [] and window.cores.value() == 3
        assert window.job_window.windowTitle().endswith('· serv3') and '3 проц.' in window.job_window.details.text()
        end = time.monotonic() + 40
        while window.run_tool.poll_job() is None:
            assert time.monotonic() < end, 'the fake server did not finish'
            app.processEvents()
            time.sleep(0.05)
        assert job.code == 0 and job.state == 'finished' and 'завершён' in window.run_status.text()
        assert opened == [str(job.spec.output)] and (job.spec.folder / (job.spec.output.stem + '.molden.input')).exists()
        there = server / 'home' / 'azimuth' / 'calculations' / job.spec.folder.name
        assert '%pal nprocs 3 end' in (there / job.spec.output.with_suffix('.inp').name).read_text()
        assert '#SBATCH -n 3' in (there / 'job.sh').read_text() and 'export AZ_TEST=1' in (there / 'job.sh').read_text()
        assert not window.stop_button.isEnabled() and window.run_button.isEnabled()
        # back to this computer — its advice; to the server again — the advice of the server, in the panel
        from modules.sextant import cluster

        window.run_tool.set_where('local')
        title, resources = window.run_tool.server_resources
        window.run_tool.set_where('server')
        advised = cluster.plan(resources)
        assert (window.cores.value(), window.memory.value()) == (advised.processes, advised.maxcore)
        assert 'serv3' in window.cores.toolTip() and asked == []
    finally:
        window.run_tool.set_where('local')
        for key, value in saved.items():
            if value is None:
                window.preferences.remove(key)
            else:
                window.preferences.setValue(key, value)


def test_the_server_dialog_keeps_the_partition_and_the_time_limit(window, app):
    # the rows «SLURM: раздел / время», «SLURM: проект / QoS» of the profile, said under the setup lines
    from modules.sextant import remote
    from modules.sextant.server_dialog import ServerDialog

    profile = remote.ServerProfile('hpc', 'hpc.univ', 22, 'u', partition='long', time_limit='2-00:00:00', account='chem')
    dialog = ServerDialog(profile, window)
    try:
        kept = dialog.profile()
        assert (kept.partition, kept.time_limit, kept.account, kept.qos) == ('long', '2-00:00:00', 'chem', '')
        assert '-p long' in dialog.preview.text() and '-t 2-00:00:00' in dialog.preview.text()
        dialog.time_limit.setText('two days')
        assert any('Предел времени' in p for p in dialog.profile().validate())
    finally:
        dialog.close()
        dialog.deleteLater()


@pytest.mark.skipif(os.name == 'nt', reason='the fake server is a set of POSIX scripts')
def test_two_calculations_on_a_server_at_the_same_time(window, app, tmp_path, monkeypatch):
    # a single calculation on the server is moved aside into its own window, the card takes the next one; both are
    # followed to their ends, each in its own window; «Сервер → Другие расчёты на сервере» lists the one moved aside
    import time

    from azimuth.runtime.places import Slotted
    from modules.sextant import keychain, remote
    from tests import fake_server

    fake_server.install(tmp_path, monkeypatch)
    monkeypatch.setenv('FAKE_ORCA_OUTPUT', str(Path(__file__).parents[1] / 'data' / 'orca_cclib' / 'dvb_gopt_orca6.0.out'))
    monkeypatch.setenv('FAKE_ORCA_DELAY', '2.5')
    monkeypatch.setattr(keychain, '_lib', lambda: None)
    monkeypatch.setattr(window.run_tool, 'jobs_root', lambda: tmp_path / 'jobs')
    saved = {key: window.preferences.value(key) for key in (remote.WHERE_KEY, remote.PROFILES_KEY, remote.CURRENT_KEY,
                                                         'sextant_program')}
    monkeypatch.setattr(window.opening_tool, 'open_example_path', lambda path, go=True, done=None: done and done())
    try:
        show_model(window, app)
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.preferences.remove(remote.PROFILES_KEY)
        remote.save(window.preferences, remote.ServerProfile('serv3', 'serv3.lab', 22, 'user', '~/azimuth/calculations'))
        window.run_tool.set_where('server')
        window.task.setCurrentIndex(window.task.findText('Энергия'))
        first = window.run_tool.run_calculation()
        assert first is not None and first.running and window.run_button.isEnabled()  # the next one can be started
        assert window.parked_server_jobs() == []
        second = window.run_tool.run_calculation()
        assert second is not None and second is not first and window.job is second and first.running
        parked = window.parked_server_jobs()
        assert [(p, r) for p, _, r in parked] == [('server~2', True)] and 'serv3' in parked[0][1]
        slot = Slotted.slots(window).of_job(first)
        assert slot.place == 'server~2' and slot.job_window is not window.job_window
        assert slot.job_window.place == 'server~2' and not slot.job_window.docked and slot.job_window.isVisible()
        end = time.monotonic() + 60
        while first.running or second.running:
            assert time.monotonic() < end, 'the fake server did not finish'
            window.run_tool.poll_job()
            app.processEvents()
            time.sleep(0.05)
        window.run_tool.poll_job()
        assert first.code == 0 and second.code == 0 and slot.job_done
        assert 'завершён' in slot.job_window.status.text() and 'завершён' in window.run_status.text()
        assert [(p, r) for p, _, r in window.parked_server_jobs()] == [('server~2', False)]
        window.show_parked_job('server~2')
        assert slot.job_window.isVisible()
    finally:
        window.run_tool.set_where('local')
        for key, value in saved.items():
            if value is None:
                window.preferences.remove(key)
            else:
                window.preferences.setValue(key, value)


@pytest.mark.skipif(os.name == 'nt', reason='the fake server is a set of POSIX scripts')
def test_sextant_launch_card_and_two_places(window, app, tmp_path, monkeypatch):
    # the molecule and the launch in one card (a thin rule between, no title); the sliders of «Дополнительные
    # настройки» and the gear of the server; «Окно расчёта» at the bottom of the input file, the arrow forward; no
    # «Вывод программы» in the card; the folder of the calculations chosen and kept; «Проверить подключение» gives a
    # tick or a cross; a calculation on this computer does not keep the button of the server off
    from types import SimpleNamespace

    from modules.sextant import remote

    show_model(window, app)
    window.navigate(1)
    app.processEvents()
    assert window.calc_card.isAncestorOf(window.run_button) and window.calc_card.isAncestorOf(window.calc_rule)
    assert window.options_button.property('quail_icon') == 'sliders' and window.server_button.property('quail_icon') == 'gear'
    assert window.preview_card.isAncestorOf(window.job_window_button) and window.job_window_button.property('quail_icon') == 'forward'
    assert not hasattr(window, 'output_button') and len(window.job_windows()) == 2
    saved = {key: window.preferences.value(key) for key in ('jobs_folder', remote.PROFILES_KEY, remote.CURRENT_KEY, remote.WHERE_KEY)}
    try:
        assert window.run_tool.choose_jobs_folder(str(tmp_path / 'calcs')) == tmp_path / 'calcs'
        assert window.run_tool.jobs_root() == tmp_path / 'calcs'  # the button «Папка для расчётов…» went (0.249.5)
        # the check logs in as the calculation does (the fake server), shows the free cores and memory, then
        # asks again every SERVER_PING_S seconds: the server goes offline — a cross, back — a tick
        import time

        from modules.sextant import keychain
        from tests import fake_server

        server = fake_server.install(tmp_path, monkeypatch)
        monkeypatch.setattr(keychain, 'SESSION', {})
        monkeypatch.setattr(keychain, '_lib', lambda: None)
        monkeypatch.setattr(window, 'SERVER_PING_S', 0.2)
        window.preferences.remove(remote.PROFILES_KEY)
        remote.save(window.preferences, remote.ServerProfile('serv3', '192.0.2.103', 22, 'user', '~/azimuth/calculations'))
        window.run_tool.set_where('server')
        assert not window.check_server_button.isHidden() and window.server_mark.isHidden()
        assert not window.server_files_button.isHidden()  # between «Сервер…» and the check
        xs = [w.mapTo(window, w.rect().topLeft()).x() for w in (window.server_button, window.server_files_button,
                                                                 window.check_server_button)]
        assert xs == sorted(xs)  # in the row: «Сервер…», the files, the check
        from azimuth import tasks

        def no_window(*args, **kwargs):  # the check opens no waiting window, only the spinner turns
            raise AssertionError('a waiting window was opened')

        monkeypatch.setattr(tasks, 'run_waiting', no_window)
        window.program.setCurrentIndex(window.program.findData('orca'))
        assert window.run_tool.check_server() and window.server_mark.text().startswith('✓') and 'ядер' in window.server_mark.text()
        assert not window.server_spinner.running() and window.server_spinner.isHidden()
        # is the program there — the fake ORCA is in PATH of the server
        assert not window.program_found.isHidden() and 'на сервере serv3' in window.program_found.toolTip()
        # Psi4 is not run by a server (0.249.15): the calculation goes to this computer, «Сервер» says why
        window.program.setCurrentIndex(window.program.findData('psi4'))
        assert window.where == 'local' and 'Psi4' in window.where_buttons['server'].toolTip()
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.run_tool.set_where('server')
        assert window.run_tool.check_server() and not window.program_found.isHidden()
        window.server_spinner.start()
        window.server_spinner.grab()  # it paints
        window.server_spinner.stop()
        assert 'serv3: свободно' in window.server_mark.toolTip() and window.server_watch_timer.isActive()

        def wait_for(mark):
            end = time.monotonic() + 15
            while not window.server_mark.text().startswith(mark):
                assert time.monotonic() < end, window.server_mark.text()
                app.processEvents()
                time.sleep(0.05)

        (server / 'offline').write_text('')
        wait_for('✗')
        assert 'Connection timed out' in window.server_mark.toolTip() or 'связ' in window.server_mark.toolTip()
        (server / 'offline').unlink()
        wait_for('✓')
        window.run_tool.set_where('local')
        assert window.check_server_button.isHidden() and window.server_mark.isHidden()
        assert window.server_files_button.isHidden()
        assert not window.server_watch_timer.isActive()
        busy = SimpleNamespace(running=True, code=None, stop=lambda: None)
        with window.at_place('local'):
            window.job = busy
        window.input_tool.refresh_input()
        assert window.run_tool.job_running() and not window.run_button.isEnabled()
        window.run_tool.set_where('server')
        assert window.job is None and not window.run_tool.job_running() and window.run_button.isEnabled()
        window.run_tool.set_where('local')
        assert window.job is busy and not window.run_button.isEnabled()
    finally:
        with window.at_place('local'):
            window.job = None
        for key, value in saved.items():
            if value is None:
                window.preferences.remove(key)
            else:
                window.preferences.setValue(key, value)
        window.run_tool.set_where(saved[remote.WHERE_KEY] or 'local')
        window.navigate(0)


def test_the_server_dialog_keeps_the_lines_of_each_program(window, app):
    # «Строки окружения для»: «Все программы» — the lines of every job; a program — the lines of its jobs only. The
    # field shows the lines of the one chosen, those of the others are kept; «·» marks who has lines
    from modules.sextant import remote
    from modules.sextant.server_dialog import ServerDialog

    cp2k = 'module load cp2k\nsource /opt/cp2k/tools/toolchain/install/setup'
    profile = remote.ServerProfile('serv3', '192.0.2.103', 22, 'user', setup='export PATH=/opt/mopac/bin:$PATH',
                                   setups={'cp2k': cp2k})
    dialog = ServerDialog(profile, window)
    try:
        box = dialog.setup_program
        assert [box.itemData(k) for k in range(box.count())] == ['', 'orca', 'mopac', 'xtb', 'qe', 'cp2k']
        assert [box.itemText(k) for k in range(box.count())] == ['Все программы ·', 'ORCA', 'MOPAC', 'xtb', 'Quantum ESPRESSO',
                                                                 'CP2K ·']
        assert dialog.setup.toPlainText() == profile.setup and dialog.profile() == profile
        box.setCurrentIndex(box.findData('cp2k'))
        assert dialog.setup.toPlainText() == cp2k and 'Перед CP2K в задаче' in dialog.preview.text()
        assert 'source /opt/cp2k' in dialog.preview.text()
        box.setCurrentIndex(box.findData('orca'))
        assert dialog.setup.toPlainText() == '' and 'ORCA найдётся на сервере сама' in dialog.setup.placeholderText()
        dialog.setup.setPlainText('module load orca-6.1.1')
        box.setCurrentIndex(0)  # back to the common lines: what was typed for ORCA is kept
        assert dialog.setup.toPlainText() == profile.setup and box.itemText(1) == 'ORCA ·'
        kept = dialog.profile()
        assert kept.setup == profile.setup and kept.setups == {'orca': 'module load orca-6.1.1', 'cp2k': cp2k}
        box.setCurrentIndex(box.findData('cp2k'))
        dialog.setup.setPlainText('')  # emptied: no lines of CP2K, it is looked for on the server again
        assert dialog.profile().setups == {'orca': 'module load orca-6.1.1'}
        dialog.fill(remote.ServerProfile('other', 'h', 22, 'u'))  # another profile: nothing of this one is left
        assert dialog.profile().setups == {} and dialog.profile().setup == ''
    finally:
        dialog.close()
        dialog.deleteLater()


def test_the_button_of_the_server_settings_opens_them(window, app):
    # the button itself, not the method: clicked(bool) of a plain button is False, and given to toggle_settings as
    # «shown» it hid the hidden panel — «кнопка … ничего не открывает». And the window of the login is narrow: its
    # width is not set by a row of six buttons («по ширине … уже», «еще уже»)
    import time

    from modules.sextant import remote
    from modules.sextant.server_dialog import ServerDialog

    dialog = ServerDialog(remote.ServerProfile('serv3', '192.0.2.103', 22, 'user'), window)
    try:
        dialog.show()
        narrow = dialog.width()
        assert narrow <= 500 and dialog.settings_button.text() == 'Настройки сервера'
        dialog.settings_button.click()
        end = time.monotonic() + 3
        while dialog.width() < narrow + 300 and time.monotonic() < end:
            QTest.qWait(30)
        assert dialog.settings_shown() and dialog.width() > narrow + 300
        assert dialog.settings_button.text() == 'Скрыть настройки сервера' and dialog.height() <= 730
        dialog.settings_button.click()
        end = time.monotonic() + 3
        while dialog.settings_shown() and time.monotonic() < end:
            QTest.qWait(30)
        assert not dialog.settings_shown() and dialog.width() == narrow
        # the buttons of the login stand in its card, «Узнать ресурсы» under them
        for item in (dialog.check_button, dialog.key_button, dialog.probe_button):
            assert dialog.login_card.isAncestorOf(item)
    finally:
        dialog.close()
        dialog.deleteLater()


def test_the_server_settings_are_as_wide_as_the_login_and_say_nothing_twice(window, app):
    # «окно настройки сервера при раскрытии … одной ширины … лишние фразы … убери»: the panel is as wide as the card
    # of the login, the lines «Вход: … / Перед ORCA в задаче: …» are not shown (they are the tip of the field)
    import time

    from modules.sextant import remote
    from modules.sextant.server_dialog import ServerDialog

    dialog = ServerDialog(remote.ServerProfile('serv1', '192.0.2.101', 10002, 'user'), window)
    try:
        dialog.show()
        app.processEvents()
        tall, top = dialog.height(), dialog.name.mapTo(dialog, dialog.name.rect().topLeft()).y()
        dialog.toggle_settings(True)
        end = time.monotonic() + 3
        while dialog.settings_panel.width() < dialog.settings_panel_target() and time.monotonic() < end:
            app.processEvents()
        app.processEvents()
        # «немного смещается по высоте»: the settings out — the window is as tall as before, the fields of the login
        # stand where they stood, and the title of the card of the calculations is level with «Вход»
        from PySide6.QtWidgets import QLabel

        assert dialog.height() == tall and dialog.name.mapTo(dialog, dialog.name.rect().topLeft()).y() == top
        titles = {t.text(): t.mapTo(dialog, t.rect().topLeft()).y() for t in dialog.findChildren(QLabel)
                  if t.text() in ('Вход', 'Расчёты на сервере')}
        assert len(titles) == 2 and abs(titles['Вход'] - titles['Расчёты на сервере']) <= 2, titles
        assert dialog.settings_panel.width() == dialog.login_card.width(), (dialog.settings_panel.width(), dialog.login_card.width())
        assert dialog.width() < 1000 and dialog.preview.isHidden()
        assert 'user@192.0.2.101:10002' in dialog.setup.toolTip()
        # nothing lies over anything: the rows of the card of the calculations stand one under another
        tops = [w.mapTo(dialog, w.rect().topLeft()).y() for w in (dialog.folder, dialog.setup_program, dialog.setup, dialog.partition, dialog.account)]
        bottoms = [w.mapTo(dialog, w.rect().bottomLeft()).y() for w in (dialog.folder, dialog.setup_program, dialog.setup, dialog.partition)]
        assert all(top > bottom for top, bottom in zip(tops[1:], bottoms)), (tops, bottoms)
    finally:
        dialog.close()
        dialog.deleteLater()


def test_the_resources_fill_the_lines_of_a_program_found_outside_path(window, app, monkeypatch):
    # «Заполни окружение»: MOPAC found only in an environment of conda gets its line written (the next sending does
    # not search the folders), the lines the user wrote are kept, and what was found outside PATH is said (xtb, CREST)
    from modules.sextant import cluster, remote, server_access
    from modules.sextant.server_dialog import ServerDialog

    resources = cluster.parse_probe('@nproc 20\n@lscpu Core(s) per socket: 10\n@lscpu Socket(s): 2\n@orca /opt/orca/orca\n'
                                    '@prog orca /opt/orca/orca\n@found /opt/anaconda3/envs/mopac/bin/mopac\n'
                                    '@found /home/user/xtb/bin/xtb\n@found /opt/cp2k/exe/local/cp2k.psmp\n@load 3.2\n')
    asked = {}

    def opened(parent, profile, **options):
        asked.update(options)
        return None, resources

    monkeypatch.setattr(server_access, 'open_server', opened)
    profile = remote.ServerProfile('serv1', '192.0.2.101', 10002, 'user', '~/calc', setups={'cp2k': 'module load cp2k'})
    dialog = ServerDialog(profile, window)
    try:
        assert dialog.probe() is resources and asked['search'] is True
        kept = dialog.profile()
        assert kept.setups == {'mopac': 'export PATH=/opt/anaconda3/envs/mopac/bin:$PATH', 'cp2k': 'module load cp2k',
                               'xtb': 'export PATH=/home/user/xtb/bin:$PATH'}  # xtb runs on a server too (0.249.29)
        status = dialog.status.text()
        assert 'свободно 13 из 20 ядер' in status and 'nohup' in status  # 16 may be busy, 3 are
        assert 'Строки окружения вписаны: MOPAC' in status and 'xtb — /home/user/xtb/bin/xtb' in status
        assert dialog.probe_button.isEnabled()
        # a long answer (eight lines) makes the window taller, it does not squeeze the fields of the login over each
        # other (the owner's screenshot, 2026-11-23); the copies in the package cache of conda are not listed
        dialog.show()
        app.processEvents()
        before = dialog.height()
        many = ''.join(f'@found /opt/anaconda3/envs/env{k}/bin/xtb\n@found /opt/anaconda3/pkgs/xtb-6.{k}/bin/xtb\n' for k in range(9))
        resources = cluster.parse_probe('@nproc 48\n@orca /opt/orca/orca\n@prog orca /opt/orca/orca\n' + many)
        assert cluster.found_programs(resources) == [('xtb', '/opt/anaconda3/envs/env0/bin/xtb')]
        dialog.status.setText('\n'.join(f'строка ответа сервера {k}: ' + 'путь/' * 12 for k in range(8)))
        app.processEvents()
        assert dialog.height() > before
        fields = (dialog.name, dialog.host, dialog.port, dialog.user, dialog.password)
        tops = [w.mapTo(dialog, w.rect().topLeft()).y() for w in fields]
        bottoms = [w.mapTo(dialog, w.rect().bottomLeft()).y() for w in fields]
        assert all(top >= bottom for top, bottom in zip(tops[1:], bottoms)), (tops, bottoms)
    finally:
        dialog.close()
        dialog.deleteLater()


def test_the_vpn_is_waited_for_without_holding_the_window(window, app, tmp_path, monkeypatch):
    # «при попытке включения openvpn окно зависает»: a server that does not answer and has a VPN — OpenVPN Connect is
    # asked, the answer is waited for by the timer (no waiting that holds the clicks), then what was asked is done
    import os
    import sys
    import time

    import pytest

    from modules.sextant import remote, server_access, vpn
    from modules.sextant.server_dialog import ServerDialog
    from tests.fake_programs import program_script

    if os.name == 'nt':
        pytest.skip('the fake OpenVPN Connect is a POSIX script')
    fake = program_script(tmp_path / 'OpenVPN Connect', f'#!{sys.executable}\nprint("[]")\n')
    up = {'now': False}
    monkeypatch.setattr(vpn, 'reachable', lambda host, port, timeout=2.0: up['now'])
    calls = []
    monkeypatch.setattr(server_access, 'open_server', lambda parent, profile, **options: calls.append(options) or None)
    profile = remote.ServerProfile('serv1', '192.0.2.101', 10002, 'user', '~/calc', vpn_id='17', vpn_name='lab')
    dialog = ServerDialog(profile, window, connect_app=fake)
    try:
        dialog.vpn.addItem('lab', '17')
        dialog.vpn.setCurrentIndex(dialog.vpn.findData('17'))
        assert dialog.probe() is None and dialog.timer.isActive() and not calls  # the server was not asked yet
        assert dialog.probe_button.isEnabled() and 'Подключаю VPN' in dialog.status.text()
        up['now'] = True
        end = time.monotonic() + 5
        while not calls and time.monotonic() < end:
            dialog._wait_step()
            app.processEvents()
            time.sleep(0.02)
        assert calls and calls[0]['search'] is True and not dialog.timer.isActive()  # «Узнать ресурсы» went on by itself
    finally:
        dialog.timer.stop()
        dialog.close()
        dialog.deleteLater()


def test_the_server_is_offered_only_for_the_programs_it_runs(window):
    # ROADMAP, Sextant 1 («честно показывать в интерфейсе, что где считается»): a server runs ORCA and MOPAC; for
    # the others «Сервер» says so (its tip; pressed — the status line, the place stays this computer) — the error
    # came only after «Запустить расчёт», and a button switched off said nothing (the owner's Windows, 2026-11-28)
    from modules.sextant import remote

    saved = {key: window.preferences.value(key) for key in (remote.WHERE_KEY, 'sextant_program')}
    try:
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.run_tool.set_where('server')
        server = window.where_buttons['server']
        assert window.where == 'server' and server.isEnabled()
        window.program.setCurrentIndex(window.program.findData('psi4'))
        assert window.where == 'local' and server.isEnabled() and 'Psi4' in server.toolTip()
        assert 'Сервер' not in window.program_missing_text.text()
        server.click()  # pressed: stays here, and the status line tells why
        assert window.where == 'local' and window.where_buttons['local'].isChecked()
        assert 'ORCA, MOPAC и xtb' in window.run_status.text() and 'Psi4' in window.run_status.text()
        window.program.setCurrentIndex(window.program.findData('mopac'))
        assert server.isEnabled() and 'Сервер…' in server.toolTip()
    finally:
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.run_tool.set_where('local')
        for key, value in saved.items():
            if value is None:
                window.preferences.remove(key)
            else:
                window.preferences.setValue(key, value)


def test_the_card_says_what_is_waited_for_while_the_server_is_opened(window, app, monkeypatch):
    # EYE_CHECK §3 (2026-11-29): «Запустить расчёт» on the server — about 40 s a grey button and «нет связи», no card
    # (the server did not answer, VPN was being connected); now the card of the calculation comes at once with what
    # is waited for, and says why when nothing was sent
    from modules.sextant import keychain, remote, server_access

    monkeypatch.setattr(keychain, '_lib', lambda: None)
    saved = {key: window.preferences.value(key) for key in (remote.WHERE_KEY, remote.PROFILES_KEY, remote.CURRENT_KEY,
                                                         'sextant_program')}
    seen = []

    def opening(parent, profile, say=None, **kw):
        say('Подключение к серверу serv1…')
        seen.append(window.job_window.status.text())
        say('Сервер не ответил — подключаю VPN в OpenVPN Connect…')
        seen.append(window.job_window.status.text())
        raise ValueError('сервер не отвечает')

    monkeypatch.setattr(server_access, 'open_server', opening)
    monkeypatch.setattr(window, 'error', lambda exc: None)
    try:
        window.navigate(1)
        window.program.setCurrentIndex(window.program.findData('orca'))
        window.preferences.remove(remote.PROFILES_KEY)
        remote.save(window.preferences, remote.ServerProfile('serv1', 'serv1.lab', 22, 'user', '~/azimuth/calculations'))
        window.run_tool.set_where('server')
        assert window.run_tool.run_calculation() is None
        assert seen == ['Подключение к серверу serv1…', 'Сервер не ответил — подключаю VPN в OpenVPN Connect…']
        card = window.job_window
        assert card.heading.text().endswith('· serv1') and 'не отправлен: сервер не отвечает' in card.status.text()
    finally:
        window.run_tool.set_where('local')
        for key, value in saved.items():
            if value is None:
                window.preferences.remove(key)
            else:
                window.preferences.setValue(key, value)
