"""The Multiwfn of a build checked on a molecule: the ADCH and CM5 charges of water (MP2, tests/data/orbitals) — the
step of the builds after PyInstaller (.github/workflows/build-*.yml): an installer is not made with a Multiwfn that does
not run there.

    python tools/check_multiwfn.py <folder of the built program: dist/Azimuth/_internal, dist/Azimuth.app/Contents/…>

Exit 0 when the charges are there and sum to zero (the molecule is neutral; Multiwfn normalizes them), else 1 with the
end of the output of Multiwfn. Prints the version of the bundled Multiwfn.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main(argv=None):
    from modules.spectrum.wavefunction import multiwfn

    args = sys.argv[1:] if argv is None else argv
    base = Path(args[0]) if args else ROOT
    names = {n for n in multiwfn.NAMES} | {n + '.exe' for n in multiwfn.NAMES}
    found = sorted(p for p in base.rglob('*') if p.parent.name == multiwfn.BUNDLED and p.name in names
                   and multiwfn._runnable(p)) if base.is_dir() else []
    program = found[0] if found else multiwfn.bundled(base)
    program = program.resolve() if program is not None else None  # Multiwfn runs in a folder of its own
    if program is None:
        print(f'Multiwfn в {base} не найден')
        return 1
    stamp = program.parent / 'VERSION'
    shipped = stamp.read_text(encoding='utf-8').strip() if stamp.is_file() else '?'
    print(f'Multiwfn: {program} · версия {shipped}')
    try:
        charges, _text, version = multiwfn.run_charges(program, ROOT / 'tests' / 'data' / 'orbitals' /
                                                       'molden5.7_water_mp2.molden', timeout=300)
    except (ValueError, OSError) as exc:
        print(f'Multiwfn не посчитал заряды: {exc}')
        return 1
    print(f'Multiwfn {version}: {charges}')
    adch = charges.get('adch') if isinstance(charges, dict) else None
    if not adch or len(adch) != 3 or abs(sum(adch)) > 0.01:
        print('Заряды ADCH воды не те')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
