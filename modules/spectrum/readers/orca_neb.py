"""The reaction path of an ORCA NEB-CI calculation: the images, the barrier, the saddle point.

§1 THEORY
    The nudged elastic band joins the reactant and the product by a chain of images, relaxed across the path and
    held apart along it by springs; the climbing image (CI) is driven up the path to the saddle point (Henkelman,
    Uberuaga, Jónsson, J. Chem. Phys. 113, 9901, 2000). The barrier is E(CI) − E(reactant), the energy of the
    reaction E(product) − E(reactant).
§2 ALGORITHM
    The last table «PATH SUMMARY» of the output («Image Dist.(Ang.) E(Eh) dE(kcal/mol) max(|Fp|) RMS(Fp)»; «<= CI»
    marks the climbing image, «<= TS» the optimized saddle of NEB-TS); the block «SADDLE POINT (ANGSTROEM)»; the
    line «THE NEB OPTIMIZATION HAS CONVERGED». with_trajectory takes the energies («… E <hartree>» on the comment
    lines) and the frames of <name>_MEP_trj.xyz when it has one frame per image.
§3 APPLICATIONS
    azimuth/headless.py (result — «reaction_path» of the MCP server; practicum 3 of the course, HCN → HNC).
§4 SPECIFICATION
    read_path(text) -> None | {'images': [{'image', 'distance_angstrom', 'energy_hartree', 'relative_kj',
        'climbing'}], 'climbing_image' (None without one), 'barrier_kj', 'reaction_kj', 'converged',
        'saddle_xyz' (the text of an xyz file, or None)}.
    with_trajectory(path, xyz_text) -> the same with the energies of the file (more digits) and 'xyz' of each image;
        the path unchanged when the frames are not one per image.
§5 PROCEDURES - below.
§6 NOTES
    Verified on ORCA 6.0.1, «! XTB2 NEB-CI» of HCN → HNC (tests/data/orca601/xtb_neb_hcn): 8 images, CI — image 3,
    72.40 kcal/mol. IRC paths are read by orca_scan (their table is «IRC PATH SUMMARY»).
§7 TESTS
    tests/spectrum/test_orca_neb.py.
"""

import re

HARTREE_KJ = 2625.4996394799  # kJ/mol per hartree (CODATA 2018)
KCAL_KJ = 4.184
_ROW = re.compile(r'^\s*(\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+\S+\s+\S+\s*(<=\s*(?:CI|TS))?\s*$')


def read_path(text):
    starts = [m.end() for m in re.finditer(r'(?<!IRC )PATH SUMMARY', text)]
    for start in reversed(starts):
        lines = text[start:].splitlines()
        head = next((k for k, line in enumerate(lines[:12]) if re.search(r'Image\s+Dist', line)), None)
        if head is None:
            continue
        images = []
        for line in lines[head + 1:]:
            m = _ROW.match(line)
            if m is None:
                if images:
                    break
                continue
            images.append({'image': int(m[1]), 'distance_angstrom': float(m[2]), 'energy_hartree': float(m[3]),
                           'relative_kj': round(float(m[4]) * KCAL_KJ, 2), 'climbing': bool(m[5])})
        if len(images) >= 2:
            return _whole(images, text)
    return None


def _whole(images, text):
    top = next((p['image'] for p in images if p['climbing']), None)
    saddle = re.search(r'SADDLE POINT \(ANGSTROEM\)\s*\n\s*-+\s*\n((?:[ \t]*[A-Z][a-z]?(?:[ \t]+-?\d+\.\d+){3}[ \t]*\n)+)', text)
    rows = [' '.join(line.split()) for line in saddle[1].strip().splitlines()] if saddle else []
    return {
        'images': images, 'climbing_image': top,
        'barrier_kj': next((p['relative_kj'] for p in images if p['climbing']), None),
        'reaction_kj': images[-1]['relative_kj'],
        'converged': 'THE NEB OPTIMIZATION HAS CONVERGED' in text or 'NEB-CI HAS CONVERGED' in text,
        'saddle_xyz': f'{len(rows)}\nsaddle point (climbing image)\n' + '\n'.join(rows) + '\n' if rows else None,
    }


def with_trajectory(path, xyz_text):
    lines = xyz_text.splitlines()
    frames, k = [], 0
    while k < len(lines):
        try:
            n = int(lines[k].split()[0])
        except (ValueError, IndexError):
            break
        frames.append(lines[k:k + n + 2])
        k += n + 2
    if path is None or len(frames) != len(path['images']):
        return path
    images = []
    for old, frame in zip(path['images'], frames):
        found = re.search(r'\bE\s+(-?\d+\.\d+)\s*$', frame[1])
        images.append({**old, 'xyz': '\n'.join(frame) + '\n',
                       **({'energy_hartree': float(found[1])} if found else {})})
    if all(re.search(r'\bE\s+(-?\d+\.\d+)\s*$', f[1]) for f in frames):
        first = images[0]['energy_hartree']
        for p in images:
            p['relative_kj'] = round((p['energy_hartree'] - first) * HARTREE_KJ, 2)
    out = {**path, 'images': images, 'reaction_kj': images[-1]['relative_kj']}
    out['barrier_kj'] = next((p['relative_kj'] for p in images if p['climbing']), None)
    return out
