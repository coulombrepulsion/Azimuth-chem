"""Files whose content is only in the cloud: fetched in a thread, the window alive.

§1 PURPOSE
    «Документы» of a Mac are kept in iCloud Drive («Оптимизировать хранилище»), on Windows in OneDrive: the system takes
    the content of files not used lately off the disk and leaves the name. The first reading waits for the network. The
    window stood 2.6 s for the few kB of an xtb run (the owner, 2026-12-22; ≈7800 files of his folder were like that).
§2 RULES
    1. offloaded(path) asks the flags of the file only — this does not fetch it. macOS: SF_DATALESS in st_flags; Windows:
       RECALL_ON_DATA_ACCESS, RECALL_ON_OPEN or OFFLINE in st_file_attributes; elsewhere False.
    2. bring(window, paths): the offloaded ones are read in a thread (azimuth.tasks.run_waiting) with the share done;
       nothing to fetch — returns at once, no thread. False — the user pressed Esc. A file that cannot be fetched (no
       network) is left to the reading that comes after: it says its own error.
§4 SPECIFICATION
    offloaded(path) -> bool; any_offloaded(folders) -> bool (the files right in the folders); fetch(paths, step=None);
    bring(window, paths) -> bool.
§7 TESTS
    tests/core/test_cloud_files.py.
"""

import os
from pathlib import Path

DATALESS = 0x40000000
RECALLED = 0x00400000 | 0x00040000 | 0x00001000
PART = 1 << 20  # bytes read at once: Esc is seen between the parts


def offloaded(path):
    try:
        stat = os.stat(path)
    except OSError:
        return False
    return bool(getattr(stat, 'st_flags', 0) & DATALESS or getattr(stat, 'st_file_attributes', 0) & RECALLED)


def any_offloaded(folders):
    for folder in folders:
        try:
            if any(offloaded(path) for path in Path(folder).iterdir()):
                return True
        except OSError:
            continue
    return False


def fetch(paths, step=None):
    sizes = [os.stat(path).st_size for path in paths]
    done, total = 0, sum(sizes)
    for path in paths:
        try:
            with open(path, 'rb') as file:
                while part := file.read(PART):
                    done += len(part)
                    if step is not None and not step(min(done, total), total):
                        raise InterruptedError('the fetching was cancelled')
        except InterruptedError:
            raise
        except OSError:
            continue


def bring(window, paths):
    wanted = [path for path in paths if offloaded(path)]
    if not wanted:
        return True
    from azimuth.i18n import tr
    from azimuth.tasks import run_waiting

    try:
        run_waiting(window, tr('Файлы скачиваются из облака…'), lambda step: fetch(wanted, step), alone=False)
    except InterruptedError:
        return False
    return True
