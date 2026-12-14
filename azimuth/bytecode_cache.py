"""The compiled code of Azimuth kept between starts, outside the folder of the program.

The launchers start Python with -B (no __pycache__ in the folder of the program: it is a checkout, synchronised and
copied as it is), so every start compiled every module of Azimuth anew — about 200 files, 0.5 s of the 7.5 s of a start
(measured 2026-12-13, artifacts/speed). install() keeps that code in the cache folder of the user instead.

Rules:
1. Only the code of Azimuth: the folders PACKAGES of the program (and the program folder itself). The libraries of
   the environment keep their own __pycache__ — sys.pycache_prefix would move them all here and compile them again.
2. Where: cache_dir() — ~/Library/Caches/Azimuth/pycache (macOS), %LOCALAPPDATA%/Azimuth/pycache (Windows),
   $XDG_CACHE_HOME or ~/.cache /azimuth/pycache (Linux); AZIMUTH_PYCACHE names another folder. One file per module:
   <folder of the version of Python>/<path under the program folder>.bin.
3. A file is the header (the magic number of this Python, the modification time in ns and the size of the source) and
   the marshalled code. Another header — the source changed or Python did: compiled anew and written again.
4. Nothing here may stop a start: a cache that cannot be read or written (no rights, a full disk, a broken file) means
   the module is compiled as before. The installed program (PyInstaller) has its code inside and installs nothing.
"""

import importlib.machinery
import importlib.util
import marshal
import os
import sys
from pathlib import Path

PACKAGES = ('azimuth', 'hub', 'modules', 'tools')
HEADER = 4 + 8 + 8  # the magic number, mtime ns, size


def cache_dir():
    given = os.environ.get('AZIMUTH_PYCACHE')
    if given:
        return Path(given)
    if sys.platform == 'darwin':
        return Path.home() / 'Library' / 'Caches' / 'Azimuth' / 'pycache'
    if sys.platform == 'win32':
        return Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Azimuth' / 'pycache'
    return Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'azimuth' / 'pycache'


class CachedLoader(importlib.machinery.SourceFileLoader):
    root = None  # the folder of the program
    store = None  # the folder of the cache for this Python

    def cache_file(self, path):
        try:
            inside = Path(path).resolve().relative_to(self.root)
        except (ValueError, OSError):
            return None
        if len(inside.parts) > 1 and inside.parts[0] not in PACKAGES:
            return None  # a folder of the program that is not its code (rule 1)
        return self.store / (str(inside) + '.bin')

    def get_code(self, fullname):
        path = self.get_filename(fullname)
        try:
            file = self.cache_file(path)
            status = os.stat(path)
            stamp = (importlib.util.MAGIC_NUMBER + status.st_mtime_ns.to_bytes(8, 'little', signed=True)
                     + status.st_size.to_bytes(8, 'little'))
        except (OSError, OverflowError, TypeError):
            return super().get_code(fullname)
        if file is None:
            return super().get_code(fullname)
        try:
            data = file.read_bytes()
            if data[:HEADER] == stamp:
                return marshal.loads(data[HEADER:])
        except (OSError, ValueError, EOFError, TypeError):
            pass
        code = self.source_to_code(self.get_data(path), path)
        try:
            file.parent.mkdir(parents=True, exist_ok=True)
            fresh = file.with_name(file.name + f'.{os.getpid()}.tmp')
            fresh.write_bytes(stamp + marshal.dumps(code))
            os.replace(fresh, file)
        except (OSError, ValueError):
            pass
        return code


def install(root=None, store=None):
    """Import the code of Azimuth through the cache from now on; True when installed (False: the installed program,
    installed already, or the cache folder cannot be made)."""
    if getattr(sys, 'frozen', False) or CachedLoader.root is not None:
        return False
    try:
        root = Path(root or Path(__file__).resolve().parents[1]).resolve()
        version = f'{sys.implementation.cache_tag}'
        store = Path(store) if store else cache_dir() / version
        store.mkdir(parents=True, exist_ok=True)
    except OSError:
        return False
    CachedLoader.root, CachedLoader.store = root, store
    machinery = importlib.machinery
    loaders = [(machinery.ExtensionFileLoader, machinery.EXTENSION_SUFFIXES),
               (CachedLoader, machinery.SOURCE_SUFFIXES),
               (machinery.SourcelessFileLoader, machinery.BYTECODE_SUFFIXES)]
    plain = machinery.FileFinder.path_hook(*loaders)
    ours = tuple(str(root / name) for name in PACKAGES)

    def hook(path):
        try:
            real = str(Path(path).resolve())
        except OSError:
            raise ImportError(path) from None
        if real == str(root) or any(real == folder or real.startswith(folder + os.sep) for folder in ours):
            return plain(path)
        raise ImportError(path)

    hook.azimuth_bytecode = True
    sys.path_hooks.insert(0, hook)
    sys.path_importer_cache.clear()
    return True


def uninstall():
    """For the tests: the import system as it was."""
    sys.path_hooks[:] = [h for h in sys.path_hooks if not getattr(h, 'azimuth_bytecode', False)]
    sys.path_importer_cache.clear()
    CachedLoader.root = CachedLoader.store = None
