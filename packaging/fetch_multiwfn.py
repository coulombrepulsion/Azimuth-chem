"""The Multiwfn that comes with Azimuth: fetched (Windows, Linux) or taken from a build of its source (macOS) into one
folder — .tools/multiwfn —, which packaging/azimuth.spec puts into the installers as «multiwfn» next to the code.

§1 PURPOSE
    The owner, 2026-12-03: «Давай первый вариант» (Multiwfn inside the installer, not a separate download), «стоит тогда
    иногда смотреть за последней версией мультивфн», «чтоб программа не пыталась автоматически подцепить мультивфн из
    компьютера а использовала свой» (modules/spectrum/wavefunction/multiwfn.find). The license of Multiwfn (its download
    page): free for academic and commercial use, «Multiwfn can be distributed as a free component of commercial code»;
    the original papers must be cited — MULTIWFN-LICENSE.txt goes with it.
§2 SOURCES (the download page http://sobereva.com/multiwfn/download.html, read 2026-12-03, version 2026.11.29)
    Windows: the permanent link of the latest 64-bit build, Multiwfn_latest_bin_Win64.7z (Multiwfn.exe with its DLLs
    and settings.ini; the window of graphs is kept quiet by «-silent», multiwfn.command). Linux: Multiwfn_latest_bin_
    Linux_noGUI.zip (no graphical libraries needed). macOS: no build of the author — the CMake project
    digital-chemistry-laboratory/multiwfn-mac-build (its branch source_dist follows the published sources) is built by
    .github/workflows/build-macos.yml and handed here with --from-build. The version is the date in the name of the
    folder of the archive (Multiwfn_2026.11.29_bin_Win64), else the one of the download page (the noGUI archive of
    Linux of 2026-12-03 had a folder without it; the page said 2026.12.3).
§4 SPECIFICATION
    python packaging/fetch_multiwfn.py --platform windows|linux [--dest .tools/multiwfn]
    python packaging/fetch_multiwfn.py --from-build <binary> [--source <folder with settings.ini>] [--version V]
    python packaging/fetch_multiwfn.py --latest-version   — the version of the download page (packaging/multiwfn.txt
        holds the one of the last release: .github/workflows/multiwfn-watch.yml compares them every week).
    page_version(html) -> '2026.11.29' | None; archive_version(name) -> '2026.11.29' | None.
§7 TESTS tests/core/test_fetch_multiwfn.py (offline: the page and the names; the fetch itself runs in the builds).
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = 'http://sobereva.com/multiwfn/download.html'
LATEST = {
    'windows': 'http://sobereva.com/multiwfn/misc/Multiwfn_latest_bin_Win64.7z',
    'linux': 'http://sobereva.com/multiwfn/misc/Multiwfn_latest_bin_Linux_noGUI.zip',
}
PROGRAMS = {'windows': ('Multiwfn.exe',), 'linux': ('Multiwfn_noGUI', 'Multiwfn')}
KEEP = re.compile(r'(?i)^(multiwfn(_noGUI)?(\.exe)?|.*\.dll|settings\.ini|LICENSE.*|How to cite.*\.pdf)$')
LICENSE = Path(__file__).resolve().parent / 'MULTIWFN-LICENSE.txt'
DEST = ROOT / '.tools' / 'multiwfn'


def page_version(html):
    found = re.search(r'Version:\s*(\d{4}\.\d{1,2}\.\d{1,2})', html or '')
    return found.group(1) if found else None


def archive_version(name):
    found = re.search(r'Multiwfn_(\d{4}\.\d{1,2}\.\d{1,2})_', name or '')
    return found.group(1) if found else None


def download(url, target, tries=4):
    """The file of url into target; the site of Multiwfn is slow at times — a few tries, longer pauses."""
    last = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as answer, open(target, 'wb') as out:
                shutil.copyfileobj(answer, out)
            return target
        except OSError as exc:
            last = exc
            time.sleep(10 * (k + 1))
    raise SystemExit(f'Multiwfn: {url} не скачан: {last}')


def latest_version():
    with tempfile.TemporaryDirectory() as tmp:
        page = download(PAGE, Path(tmp) / 'page.html')
        return page_version(page.read_text(encoding='utf-8', errors='replace'))


def _extract(archive, folder):
    if archive.suffix == '.zip':
        with zipfile.ZipFile(archive) as z:
            z.extractall(folder)
    else:  # .7z: 7-Zip of the runner of Windows
        subprocess.run(['7z', 'x', '-y', f'-o{folder}', str(archive)], check=True, stdout=subprocess.DEVNULL)


def _finish(dest, version):
    shutil.copyfile(LICENSE, dest / 'MULTIWFN-LICENSE.txt')
    (dest / 'VERSION').write_text((version or 'unknown') + '\n', encoding='utf-8')
    print(f'Multiwfn {version or "?"} → {dest}: ' + ', '.join(sorted(p.name for p in dest.iterdir())))


def fetch(platform, dest=DEST):
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        url = LATEST[platform]
        archive = download(url, tmp / Path(url).name)
        _extract(archive, tmp / 'x')
        program = next((p for name in PROGRAMS[platform] for p in sorted((tmp / 'x').rglob(name)) if p.is_file()), None)
        if program is None:
            raise SystemExit(f'Multiwfn: в {url} нет {PROGRAMS[platform]}')
        version = archive_version(program.parent.name) or archive_version(str(program))
        if version is None:  # the folder of the «latest» archive may not tell it: the version of the download page
            try:
                version = latest_version()
            except SystemExit:
                version = None
        for path in program.parent.iterdir():
            if path.is_file() and KEEP.match(path.name):
                shutil.copy2(path, dest / path.name)
        if platform == 'linux':
            (dest / program.name).chmod(0o755)
    _finish(dest, version)
    return dest


def from_build(binary, dest=DEST, source=None, version=None):
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    target = dest / 'Multiwfn'
    shutil.copy2(binary, target)
    target.chmod(0o755)
    settings = next(iter(sorted(Path(source).rglob('settings.ini'))), None) if source else None
    if settings is not None:
        shutil.copyfile(settings, dest / 'settings.ini')
    if version is None:
        try:
            version = latest_version()
        except SystemExit:
            version = None
    _finish(dest, version)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description='The Multiwfn that comes with Azimuth')
    parser.add_argument('--platform', choices=sorted(LATEST))
    parser.add_argument('--from-build')
    parser.add_argument('--source')
    parser.add_argument('--version')
    parser.add_argument('--dest', default=str(DEST))
    parser.add_argument('--latest-version', action='store_true')
    args = parser.parse_args(argv)
    if args.latest_version:
        version = latest_version()
        if not version:
            raise SystemExit('Multiwfn: на странице загрузки нет строки «Version: …»')
        print(version)
        return 0
    if args.from_build:
        from_build(args.from_build, args.dest, args.source, args.version)
    elif args.platform:
        fetch(args.platform, args.dest)
    else:
        parser.error('--platform, --from-build or --latest-version')
    return 0


if __name__ == '__main__':
    sys.exit(main())
