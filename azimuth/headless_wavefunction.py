"""The wavefunction for a language model (0.356.0): orbitals, grids (cube files) with a picture of their
isosurfaces, maps in a plane, the molecular graph of QTAIM, weak interactions (NCI, IRI), the ESP on the molecular
surface and the spectra of an output — as files and pictures, by the code of Spectrum — tools/azimuth_mcp.py
(azimuth_orbitals, azimuth_wavefunction).

§1 PURPOSE
    The owner, 2026-12-07: «Работа с волновой функцией — построение поверхностей и 2D карт и графов» for the model.
    Spectrum draws all of it in the window; here the same numbers go to files the model can show the user (PNG) and
    read (CSV, JSON, cube), without the window.
§2 RULES
    1. The wavefunction: a Molden file (.molden, .molden.input), a Gaussian .fchk, an ORCA output with the orbitals
       printed, a .gz of one of them, or an ORCA output / .gbw — then <name>.molden.input beside it, made by orca_2mkl
       when missing (runner.molden_from_gbw). The orbitals are read by modules/spectrum/readers/orbital_files.
    2. Our own code (modules/spectrum/analysis/orbitals.py, density.py) gives the orbitals, ρ, the spin density and
       ∇²ρ on grids and in planes, and the critical points of ρ with the bond paths; Multiwfn (multiwfn.find) gives
       ELF and LOL, NCI / IRI, the maps of its other functions and the ESP on the surface ρ = 0.001 — as Spectrum.
    3. An orbital is 'homo', 'lumo', 'homo-2', 'lumo+1' (alpha; 'beta:homo' for beta) or its number in the file
       (from 1, within its spin).
    4. Every file goes to `out` (default: the folder «Анализ» beside the wavefunction), named after the wavefunction
       and the kind, never over a file (window_control.free_name). A picture of a surface is drawn as Compass draws
       it (the owner: «в азимуте картинки поверхностей смотрятся лучше»): the meshes of modules/compass/view/surfaces.py
       (orbitals + blue / − red, NCI coloured by sign(λ₂)ρ, the ESP on SCALE: − red, 0 white, + blue) with the
       balls and sticks of the colours of Compass, by its off-screen VTK (vtk_model.render: its light and
       material), on white — off the main thread (the tasks of the MCP server) in a child process, as OpenGL on macOS
       lives on the main thread only (0.356.3); where VTK cannot draw (no OpenGL) — by matplotlib (engine says which).
       The molecule is in the frame of its axes (PCA), seen obliquely (VIEW) unless view = [elevation, azimuth] —
       [90, -90] looks along the normal of a planar molecule. With scale (default) a picture carries its scale for an
       article (the owner: «без шкалы — непорядок»): the colour bar of the ESP (kcal/mol) and of NCI (sign(λ₂)ρ, a.u.),
       the signs and the isovalue of an orbital or the spin density, the isovalue of ρ, ELF, LOL;
       a map in a plane — filled contours (ρ on a log scale, a signed value on SCALE: blue – white – red), the atoms
       within 0.6 Å of the plane, the critical points and bond paths of the plane; the graph — atoms, bond paths,
       the critical points by kind (bond green, ring red, cage blue).
    5. The answers are numbers and paths: the files written, the isovalue, the extrema, the table of the critical
       points; nothing of the grids themselves (they are in the files).
§3 INTERFACE
    load(path, configured=None) -> OrbitalSet; orbitals(path, around=10) -> dict; resolve_orbital(set, text) -> index;
    surface(path, what, orbital=None, iso=None, step=0.15, out=None, view=None, cores=7) -> dict;
    plane_map(path, field='rho', atoms=None, orbital=None, half=4.0, points=161, cps=True, out=None, cores=7) -> dict;
    graph(path, out=None, view=None) -> dict; weak(path, kind='nci', grid='low', out=None, cores=7) -> dict;
    esp_surface(path, out=None, cores=7) -> dict; spectrum(path, kind='ir', width=None, out=None) -> dict.
§7 TESTS tests/core/test_headless_wavefunction.py (water of tests/data/orbitals; Multiwfn — skipped without it).
"""

import gzip
import json
import os
import re
import threading
from pathlib import Path

import numpy as np

COLORS = {'H': '#d9d9d9', 'C': '#404040', 'N': '#3050f8', 'O': '#ff0d0d', 'F': '#90e050', 'S': '#e6c619',
          'P': '#ff8000', 'Cl': '#1ff01f', 'Br': '#a62929', 'I': '#940094', 'B': '#ffb5b5'}
CP_COLORS = {'bond': '#1a9641', 'ring': '#d7191c', 'cage': '#2c7bb6', 'nucleus': '#000000'}
OWN_FIELDS = ('orbital', 'density', 'spin', 'laplacian')
MULTIWFN_FIELDS = ('elf', 'lol')
DEFAULT_ISO = {'orbital': 0.05, 'density': 0.05, 'spin': 0.005, 'laplacian': 0.25, 'elf': 0.8, 'lol': 0.5}
HARTREE_EV = 27.211386
# the view of a picture in 3D: oblique to the plane of the molecule — straight along its normal the two lobes of a π
# orbital fall on each other (the HOMO of water was one blue disc)
VIEW = (28, -62)


# -- the wavefunction ---------------------------------------------------------------------------------------------
def _text(path):
    path = Path(path)
    data = path.read_bytes()
    if path.suffix == '.gz':
        data = gzip.decompress(data)
    return data.decode('utf-8', 'replace')


def wavefunction_file(path, configured=None):
    """The file of the orbitals for path (rule 1)."""
    from modules.sextant import runner

    path = Path(str(path)).expanduser()
    if path.is_dir():
        found = sorted(list(path.glob('*.molden.input')) + list(path.glob('*.molden')) + list(path.glob('*.fchk'))
                       + list(path.glob('*.gbw')))
        if not found:
            raise ValueError(f'no wavefunction (.molden, .fchk, .gbw) in {path}')
        path = found[0]
    if not path.is_file():
        raise ValueError(f'no file {path}')
    if path.suffix in ('.out', '.log'):
        stem = path.with_suffix('')
        for candidate in (Path(f'{stem}.molden.input'), Path(f'{stem}.molden'), Path(f'{stem}.fchk')):
            if candidate.is_file():
                return candidate
        gbw = Path(f'{stem}.gbw')
        if gbw.is_file():
            return Path(runner.molden_from_gbw(gbw, configured))
        return path  # an ORCA output with print[p_mos]
    if path.suffix == '.gbw':
        return Path(runner.molden_from_gbw(path, configured))
    return path


def load(path, configured=None):
    from modules.spectrum.readers.orbital_files import read_orbitals

    return read_orbitals(_text(wavefunction_file(path, configured)))


def resolve_orbital(orbital_set, text):
    """The index in orbital_set.orbitals of 'homo', 'lumo-1', 'beta:lumo' or a number (rule 3)."""
    spin = 'alpha'
    text = str(text if text is not None else 'homo').strip().lower()
    if ':' in text:
        spin, text = text.split(':', 1)
    own = [k for k, o in enumerate(orbital_set.orbitals) if o.spin == spin]
    if not own:
        raise ValueError(f'no {spin} orbitals')
    if text.isdigit():
        found = [k for k in own if orbital_set.orbitals[k].number == int(text)]
        if not found:
            raise ValueError(f'no {spin} orbital {text}')
        return found[0]
    match = re.fullmatch(r'(homo|lumo)\s*([+-]\s*\d+)?', text)
    if not match:
        raise ValueError("an orbital is 'homo', 'lumo', 'homo-1', 'lumo+2', 'beta:homo' or its number")
    homo, lumo = orbital_set.frontier(spin)
    base = homo if match.group(1) == 'homo' else lumo
    if base is None:
        raise ValueError(f'no {match.group(1).upper()} among the {spin} orbitals')
    shift = int(match.group(2).replace(' ', '')) if match.group(2) else 0
    ordered = sorted(own, key=lambda k: orbital_set.orbitals[k].energy)
    position = ordered.index(base) + shift
    if not 0 <= position < len(ordered):
        raise ValueError(f'{text}: beyond the orbitals of the file')
    return ordered[position]


def orbitals(path, around=10, configured=None):
    found = load(path, configured)
    out = {'title': found.title, 'atoms': len(found.molecule.atoms), 'formula': found.molecule.formula,
           'unrestricted': bool(found.unrestricted), 'source': getattr(found, 'source', ''), 'spins': {}}
    for spin in ('alpha', 'beta') if found.unrestricted else ('alpha',):
        homo, lumo = found.frontier(spin)
        own = sorted((k for k, o in enumerate(found.orbitals) if o.spin == spin),
                     key=lambda k: found.orbitals[k].energy)
        centre = own.index(homo) if homo in own else 0
        rows = []
        for k in own[max(0, centre - around + 1):centre + around + 1]:
            o = found.orbitals[k]
            label = ''
            if homo is not None:
                delta = own.index(k) - own.index(homo)
                label = 'HOMO' if delta == 0 else f'HOMO{delta:+d}' if delta < 0 else (
                    'LUMO' if delta == 1 else f'LUMO{delta - 1:+d}')
            rows.append({'number': o.number, 'label': label, 'energy_hartree': round(o.energy, 6),
                         'energy_ev': round(o.energy * HARTREE_EV, 3), 'occupation': o.occupation,
                         'symmetry': o.symmetry})
        gap = None
        if homo is not None and lumo is not None:
            gap = round((found.orbitals[lumo].energy - found.orbitals[homo].energy) * HARTREE_EV, 3)
        out['spins'][spin] = {'orbitals': rows, 'gap_ev': gap}
    return out


# -- files and pictures --------------------------------------------------------------------------------------------
def _folder(path, out):
    folder = Path(str(out)).expanduser() if out else Path(str(path)).expanduser().resolve().parent / 'Анализ'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _file(folder, stem, kind, suffix):
    from azimuth.window_control import free_name

    name = re.sub(r'[^\w.+\-]+', '_', f'{stem}_{kind}')[:120]
    return free_name(Path(folder) / f'{name}{suffix}')


def _stem(path):
    name = Path(str(path)).name
    for tail in ('.gz', '.input', '.molden', '.fchk', '.out', '.log', '.gbw'):
        if name.endswith(tail):
            name = name[:-len(tail)]
    return name or 'wavefunction'


def _figure(size=(6.4, 5.6)):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    figure = Figure(figsize=size, dpi=150)
    FigureCanvasAgg(figure)
    return figure


def _frame(positions):
    """(centre, rotation) — the axes of the molecule, the smallest last (the viewer looks along it)."""
    centre = positions.mean(axis=0)
    if len(positions) < 3:
        return centre, np.eye(3)
    _, _, vectors = np.linalg.svd(positions - centre)
    rotation = vectors.copy()
    if np.linalg.det(rotation) < 0:
        rotation[2] *= -1
    return centre, rotation


def isosurface(cube, level):
    """(vertices Å (m, 3), triangles (k, 3)) of the surface value = level of a cube (VTK contour, no rendering)."""
    from vtkmodules.util import numpy_support
    from vtkmodules.vtkCommonDataModel import vtkImageData
    from vtkmodules.vtkFiltersCore import vtkContourFilter

    values = np.asarray(cube.values)[..., 0]
    nx, ny, nz = values.shape
    image = vtkImageData()
    image.SetDimensions(nx, ny, nz)
    flat = np.ascontiguousarray(values.transpose(2, 1, 0).ravel(), dtype=float)
    image.GetPointData().SetScalars(numpy_support.numpy_to_vtk(flat, deep=True))
    contour = vtkContourFilter()
    contour.SetInputData(image)
    contour.SetValue(0, float(level))
    contour.Update()
    poly = contour.GetOutput()
    if poly.GetNumberOfPoints() == 0 or poly.GetNumberOfPolys() == 0:
        return np.zeros((0, 3)), np.zeros((0, 3), int)
    index = numpy_support.vtk_to_numpy(poly.GetPoints().GetData())
    cells = numpy_support.vtk_to_numpy(poly.GetPolys().GetData()).reshape(-1, 4)[:, 1:]
    vertices = np.asarray(cube.origin, float) + index @ np.asarray(cube.axes, float)
    return vertices, cells


def _draw_molecule(axes, molecule, transform, radius=60):
    from modules.compass.chemistry.builder import connections

    positions = transform(np.array([a.position for a in molecule.atoms], float))
    for i, j, _ in connections(molecule):
        axes.plot(*zip(positions[i], positions[j]), color='#555555', linewidth=1.6, zorder=3)
    axes.scatter(*positions.T, s=[radius * (0.55 if a.symbol == 'H' else 1.0) for a in molecule.atoms],
                 c=[COLORS.get(a.symbol, '#b05cc9') for a in molecule.atoms], edgecolors='#222222',
                 linewidths=0.5, depthshade=False, zorder=4)
    return positions


def _picture_3d(path, molecule, surfaces, title, view=None, legend=None):
    """surfaces: [(vertices Å, triangles, colour or per-triangle colours, alpha)] → the PNG path."""
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    positions = np.array([a.position for a in molecule.atoms], float)
    centre, rotation = _frame(positions)

    def transform(points):
        return (np.asarray(points, float) - centre) @ rotation.T

    figure = _figure()
    axes = figure.add_subplot(projection='3d')
    for vertices, triangles, colour, alpha in surfaces:
        if not len(triangles):
            continue
        mesh = Poly3DCollection(transform(vertices)[triangles], alpha=alpha, linewidths=0)
        mesh.set_facecolor(colour)
        axes.add_collection3d(mesh)
    shown = _draw_molecule(axes, molecule, transform)
    every = np.vstack([shown] + [transform(v) for v, t, _, _ in surfaces if len(t)])
    low, high = every.min(axis=0), every.max(axis=0)
    middle, half = (low + high) / 2, max((high - low).max() / 2, 1.0)
    for setter, m in zip((axes.set_xlim, axes.set_ylim, axes.set_zlim), middle):
        setter(m - half, m + half)
    axes.set_box_aspect((1, 1, 1))
    elevation, azimuth = view if view else VIEW
    axes.view_init(elev=elevation, azim=azimuth)
    axes.set_axis_off()
    figure.suptitle(title, fontsize=10)
    _legend(figure, legend)
    figure.savefig(path, bbox_inches='tight')
    return str(path)


# -- grids and their isosurfaces ------------------------------------------------------------------------------------
def surface(path, what='orbital', orbital=None, iso=None, step=0.15, out=None, view=None, cores=7, configured=None,
            scale=True):
    from modules.spectrum.analysis import density, orbitals as orb

    if what not in OWN_FIELDS + MULTIWFN_FIELDS:
        raise ValueError(f'what is one of {", ".join(OWN_FIELDS + MULTIWFN_FIELDS)}')
    source = wavefunction_file(path, configured)
    folder, stem = _folder(path, out), _stem(source)
    found = load(path, configured)
    label = what
    if what == 'orbital':
        index = resolve_orbital(found, orbital)
        o = found.orbitals[index]
        cube = orb.orbital_cube(found, index, step=step)
        label = f'MO{o.number}{"b" if o.spin == "beta" else ""}'
        title = f'{orbital or "homo"} — MO {o.number} {o.spin}, E = {o.energy * HARTREE_EV:.2f} эВ'
    elif what in ('density', 'spin'):
        cube = orb.density_cube(found, what == 'spin', step=step)
        title = 'электронная плотность' if what == 'density' else 'спиновая плотность'
    elif what == 'laplacian':
        cube = density.laplacian_cube(found, step=step)
        title = '−∇²ρ'
    else:
        multiwfn, program = _multiwfn()
        cube, _said, _version = multiwfn.run_function(program, source, what, 'medium' if step < 0.2 else 'low', cores)
        title = what.upper()
    from modules.compass.view import surfaces as meshes_of

    level = DEFAULT_ISO[what] if iso is None else float(iso)
    cube_path = _file(folder, stem, label, '.cube')
    orb.write_cube(cube, cube_path)
    values = np.asarray(cube.values)[..., 0]
    if what in ('orbital', 'spin', 'laplacian'):  # both signs, the colours of Compass (+ blue, − red)
        meshes = meshes_of.orbital_meshes(cube, level)
    else:
        mesh = meshes_of.isosurface(cube, level)
        meshes = [mesh] if mesh is not None else []
    legend = None
    if scale:
        if what in ('orbital', 'spin', 'laplacian'):
            legend = {'signs': [(m.color, f'{"+" if k == 0 else "−"}{abs(level):g}') for k, m in enumerate(meshes)]}
        else:
            legend = {'signs': [(meshes[0].color if meshes else '#3f7fe0', f'{label} = {level:g}')]}
    picture, engine = _model_picture(_file(folder, stem, label, '.png'), found.molecule, meshes,
                                     f'{title} · изоповерхность {level:g}', view, legend=legend)
    return {'cube': str(cube_path), 'picture': picture, 'engine': engine, 'scale': _scale_text(legend), 'isovalue': level, 'what': what,
            'minimum': float(values.min()), 'maximum': float(values.max()),
            'triangles': int(sum(len(m.triangles) for m in meshes)), 'grid': list(values.shape)}


def _multiwfn():
    from modules.spectrum.wavefunction import multiwfn

    program = multiwfn.find()
    if program is None:
        raise ValueError('Multiwfn is not found on this computer (it gives ELF, LOL, NCI, IRI and the ESP surface)')
    return multiwfn, program


# -- a map in a plane -----------------------------------------------------------------------------------------------
def _levels(values, field):
    finite = values[np.isfinite(values)]
    top = float(np.abs(finite).max()) if finite.size else 1.0
    steps = [v for v in (0.001, 0.002, 0.004, 0.008, 0.02, 0.04, 0.08, 0.2, 0.4, 0.8, 2, 4, 8, 20) if v < top]
    if field == 'rho':
        return np.array(steps or [top / 2])
    if field in ('laplacian', 'orbital', 'esp', 'spin', 'sign'):
        return np.array(sorted([-v for v in steps] + steps)) if steps else np.array([0.0])
    return np.linspace(float(finite.min()), float(finite.max()), 16)[1:-1]


def _plane_values(found, source, field, chosen, orbital, half, points, origin, u, v, cores):
    from modules.compass.chemistry.geometry_tools import BOHR
    from modules.spectrum.analysis import density, gto

    if field in ('rho', 'laplacian'):
        xs, ys, values = density.slice_values(found, origin, u, v, float(half), int(points), field)
        return np.asarray(xs), np.asarray(ys), (-np.asarray(values) if field == 'laplacian' else np.asarray(values))
    if field == 'orbital':
        index = resolve_orbital(found, orbital)
        xs = ys = np.linspace(-half, half, int(points))
        gx, gy = np.meshgrid(xs, ys)
        grid = np.asarray(origin) + gx.ravel()[:, None] * np.asarray(u) + gy.ravel()[:, None] * np.asarray(v)
        values = gto.values_at(found.shells, found.centres, found.coefficients[:, index], grid / BOHR)
        return xs, ys, np.asarray(values).reshape(gx.shape)
    multiwfn, program = _multiwfn()
    if field not in multiwfn.LINE_FUNCTIONS:
        raise ValueError(f'field: rho, laplacian, orbital, or of Multiwfn {", ".join(multiwfn.LINE_FUNCTIONS)}')
    if chosen is None:
        raise ValueError('a map of Multiwfn needs three atoms')
    made = multiwfn.run_plane(program, source, field, chosen, size=points, cores=cores)
    values = _on_our_axes(made['points'], made['values'], origin, u, v)
    if field == 'esp':  # kcal/mol, as on the surface and in the articles (0.356.4)
        values = (values[0], values[1], values[2] * KCAL)
    return values


def _on_our_axes(points, values, origin, u, v):
    """The grid of Multiwfn (points (n1, n2, 3) Å, its own axes in the plane — turned and perhaps mirrored against u,
    v) resampled on a square grid of u, v: bilinear in its indices, NaN outside it. Before 0.356.4 its values were laid
    on u, v as they were — a map of water put the maximum of H3 1.5 Å away from H3."""
    points, values = np.asarray(points, float), np.asarray(values, float)
    n1, n2 = values.shape
    rel = points - np.asarray(origin, float)
    x, y = rel @ np.asarray(u, float), rel @ np.asarray(v, float)
    step = np.array([[x[1, 0] - x[0, 0], x[0, 1] - x[0, 0]], [y[1, 0] - y[0, 0], y[0, 1] - y[0, 0]]])
    # the largest square on u, v inside its grid (outside it white would read as a zero of the field)
    half = min(np.hypot(*step[:, 0]) * (n1 - 1), np.hypot(*step[:, 1]) * (n2 - 1)) / 2
    angle = np.arctan2(step[1, 0], step[0, 0])
    half /= abs(np.cos(angle)) + abs(np.sin(angle))
    centre_x, centre_y = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
    xs = np.linspace(centre_x - half, centre_x + half, max(n1, n2))
    ys = np.linspace(centre_y - half, centre_y + half, max(n1, n2))
    gx, gy = np.meshgrid(xs, ys)  # [j, i]: y down the rows, as the maps of Azimuth
    index = np.linalg.solve(step, np.stack((gx.ravel() - x[0, 0], gy.ravel() - y[0, 0])))
    a, b = index
    inside = (a >= -1e-9) & (a <= n1 - 1 + 1e-9) & (b >= -1e-9) & (b <= n2 - 1 + 1e-9)
    a, b = np.clip(a, 0, n1 - 1), np.clip(b, 0, n2 - 1)
    a0, b0 = np.minimum(a.astype(int), n1 - 2), np.minimum(b.astype(int), n2 - 2)
    fa, fb = a - a0, b - b0
    value = (values[a0, b0] * (1 - fa) * (1 - fb) + values[a0 + 1, b0] * fa * (1 - fb)
             + values[a0, b0 + 1] * (1 - fa) * fb + values[a0 + 1, b0 + 1] * fa * fb)
    return xs, ys, np.where(inside, value, np.nan).reshape(gx.shape)


def plane_map(path, field='rho', atoms=None, orbital=None, half=4.0, points=161, cps=True, out=None, cores=7,
              configured=None, range=None):  # noqa: A002 — the word of the MCP tool
    from modules.spectrum.analysis import density

    source = wavefunction_file(path, configured)
    folder, stem = _folder(path, out), _stem(source)
    found = load(path, configured)
    chosen = None if atoms is None else [int(a) - 1 for a in atoms]
    origin, u, v = density.plane(found, chosen)
    u, v, origin = np.asarray(u, float), np.asarray(v, float), np.asarray(origin, float)
    xs, ys, values = _plane_values(found, source, field, chosen, orbital, half, points, origin, u, v, cores)
    figure = _figure((6.2, 5.6))
    axes = figure.add_subplot()
    if field == 'rho':
        from matplotlib.colors import LogNorm

        shown = np.clip(values, 1e-4, None)
        filled = axes.contourf(xs, ys, shown, levels=np.geomspace(1e-4, max(float(shown.max()), 2e-4), 30),
                               norm=LogNorm(), cmap='viridis')
    elif range is not None:  # one scale for many maps: low…0…high, white on zero (0.356.4)
        from matplotlib.colors import TwoSlopeNorm

        low, high = colour_range(range)
        levels = np.unique(np.concatenate((np.linspace(low, 0, 21), np.linspace(0, high, 21))))
        filled = axes.contourf(xs, ys, np.clip(values, low, high), levels=levels, cmap=scale_map(field == 'esp'),
                               norm=TwoSlopeNorm(0.0, low, high))
    else:
        limit = float(np.nanpercentile(np.abs(values), 99)) or 1.0
        filled = axes.contourf(xs, ys, np.clip(values, -limit, limit), levels=41, cmap=scale_map(field == 'esp'),
                               vmin=-limit, vmax=limit)
    lines = _levels(values / KCAL, field) * KCAL if field == 'esp' else _levels(values, field)
    axes.contour(xs, ys, values, levels=lines, colors='k', linewidths=0.5)
    figure.colorbar(filled, ax=axes, shrink=0.8)
    normal = np.cross(u, v)
    for k, atom in enumerate(found.molecule.atoms):
        rel = np.asarray(atom.position, float) - origin
        if abs(rel @ normal) <= 0.6:
            x, y = rel @ u, rel @ v
            axes.scatter([x], [y], s=60, c=COLORS.get(atom.symbol, '#b05cc9'), edgecolors='k', zorder=5)
            axes.annotate(f'{atom.symbol}{k + 1}', (x, y), textcoords='offset points', xytext=(5, 5), fontsize=8)
    in_plane = []
    if cps and field in ('rho', 'laplacian'):
        topology = density.critical_points(found)
        for line in topology.paths:
            rel = np.asarray(line, float) - origin
            if np.all(np.abs(rel @ normal) <= 0.6):
                axes.plot(rel @ u, rel @ v, color='#1a9641', linewidth=1.0, zorder=4)
        for point in topology.points:
            rel = np.asarray(point.position, float) - origin
            if point.kind != 'nucleus' and abs(rel @ normal) <= 0.3:
                x, y = rel @ u, rel @ v
                axes.scatter([x], [y], s=25, c=CP_COLORS[point.kind], edgecolors='white', zorder=6)
                in_plane.append({'kind': point.kind, 'x_A': round(float(x), 3), 'y_A': round(float(y), 3),
                                 'rho': round(float(point.rho), 5)})
    axes.set_aspect('equal')
    axes.set_xlabel('Å')
    axes.set_ylabel('Å')
    names = {'rho': 'ρ, e/бор³', 'laplacian': '−∇²ρ, e/бор⁵', 'orbital': f'орбиталь {orbital or "homo"}',
             'esp': 'ESP, ккал/моль'}
    axes.set_title(names.get(field, field), fontsize=10)
    picture = _file(folder, stem, f'plane_{field}', '.png')
    figure.savefig(picture, bbox_inches='tight')
    table = _file(folder, stem, f'plane_{field}', '.csv')
    with open(table, 'w', encoding='utf-8') as handle:
        handle.write('x_A,y_A,value\n')
        for j, y in enumerate(ys):
            handle.write(''.join(f'{x:.4f},{y:.4f},{values[j, i]:.6e}\n' for i, x in enumerate(xs)))
    return {'picture': str(picture), 'table': str(table), 'field': field, 'atoms': atoms,
            'origin_A': [round(float(c), 4) for c in origin], 'u': [round(float(c), 5) for c in u],
            'v': [round(float(c), 5) for c in v], 'minimum': float(np.nanmin(values)),
            'maximum': float(np.nanmax(values)), 'critical_points_in_plane': in_plane}


# -- the molecular graph --------------------------------------------------------------------------------------------
def graph(path, out=None, view=None, configured=None):
    from modules.spectrum.analysis import density

    source = wavefunction_file(path, configured)
    folder, stem = _folder(path, out), _stem(source)
    found = load(path, configured)
    topology = density.critical_points(found)
    positions = np.array([a.position for a in found.molecule.atoms], float)
    centre, rotation = _frame(positions)

    def flat(points):
        return ((np.asarray(points, float) - centre) @ rotation.T)[..., :2]

    figure = _figure((6.4, 5.6))
    axes = figure.add_subplot()
    for line in topology.paths:
        xy = flat(line)
        axes.plot(xy[:, 0], xy[:, 1], color='#1a9641', linewidth=1.4, zorder=2)
    xy = flat(positions)
    axes.scatter(xy[:, 0], xy[:, 1], s=[110 if a.symbol != 'H' else 60 for a in found.molecule.atoms],
                 c=[COLORS.get(a.symbol, '#b05cc9') for a in found.molecule.atoms], edgecolors='k', zorder=4)
    for k, atom in enumerate(found.molecule.atoms):
        axes.annotate(f'{atom.symbol}{k + 1}', xy[k], textcoords='offset points', xytext=(6, 6), fontsize=8)
    rows = []
    for point in topology.points:
        if point.kind == 'nucleus':
            continue
        p = flat(point.position)
        axes.scatter([p[0]], [p[1]], s=28, c=CP_COLORS[point.kind], edgecolors='white', zorder=5)
        if point.kind == 'bond':
            axes.annotate(f'{point.rho:.3f}', p, textcoords='offset points', xytext=(3, -10), fontsize=7,
                          color='#1a9641')
        rows.append({'kind': point.kind, 'atoms': [a + 1 for a in point.atoms] if point.atoms else [],
                     'position_A': [round(float(c), 4) for c in point.position], 'rho': round(float(point.rho), 6),
                     'laplacian': round(float(point.laplacian), 6), 'energy_H': round(float(point.energy), 6),
                     'ellipticity': None if point.ellipticity is None else round(float(point.ellipticity), 4)})
    axes.set_aspect('equal')
    axes.set_axis_off()
    counts = dict(topology.counts)
    axes.set_title(f'молекулярный граф QTAIM · связей {counts.get("b", 0)}, циклов {counts.get("r", 0)}, '
                   f'клеток {counts.get("c", 0)}', fontsize=10)
    picture = _file(folder, stem, 'graph', '.png')
    figure.savefig(picture, bbox_inches='tight')
    table = _file(folder, stem, 'graph', '.json')
    table.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
    return {'picture': str(picture), 'table': str(table), 'counts': counts, 'poincare_hopf': topology.poincare_hopf,
            'notes': list(topology.notes), 'bonds': [r for r in rows if r['kind'] == 'bond']}


# -- Multiwfn: weak interactions and the ESP on the surface ---------------------------------------------------------
def weak(path, kind='nci', grid='low', out=None, cores=7, view=None, configured=None, scale=True):
    from modules.spectrum.analysis import orbitals as orb

    multiwfn, program = _multiwfn()
    if kind not in multiwfn.NCI:
        raise ValueError(f'kind is one of {", ".join(multiwfn.NCI)}')
    if kind == 'promolecular':
        from azimuth import headless

        source, molecule = Path(str(path)).expanduser(), headless.molecule({'path': str(path)})[0]
    else:
        source = wavefunction_file(path, configured)
        molecule = load(path, configured).molecule
    folder, stem = _folder(path, out), _stem(source)
    sign, field, _said, _version = multiwfn.run_nci(program, source, kind, grid, cores, molecule=molecule)
    sign_path, field_path = _file(folder, stem, f'{kind}_sign', '.cube'), _file(folder, stem, kind, '.cube')
    orb.write_cube(sign, sign_path)
    orb.write_cube(field, field_path)
    (low, high), top = multiwfn.PLOT_WINDOWS['iri' if kind == 'iri' else 'nci']
    x, y = multiwfn.scatter(sign, field, (low, high), top)[:2]
    figure = _figure((6.0, 4.4))
    axes = figure.add_subplot()
    axes.scatter(x, y, s=1, c=x, cmap='jet', vmin=low, vmax=high)
    axes.set_xlim(low, high)
    axes.set_ylim(0, top)
    axes.set_xlabel('sign(λ₂)ρ, а.е.')
    axes.set_ylabel('IRI' if kind == 'iri' else 'RDG')
    scatter_path = _file(folder, stem, f'{kind}_scatter', '.png')
    figure.savefig(scatter_path, bbox_inches='tight')
    from dataclasses import replace

    from modules.compass.view import surfaces as meshes_of

    level = 1.0 if kind == 'iri' else 0.5
    mesh = meshes_of.isosurface(field, level)
    meshes = []
    if mesh is not None:  # coloured by sign(λ₂)ρ, the scale of Multiwfn's VMD scripts (as Compass)
        meshes = [replace(mesh, colors=meshes_of.nci_colors(meshes_of.sample(sign, mesh.vertices)))]
    from modules.compass.view.surfaces import NCI_BLUE, NCI_GREEN, NCI_HIGH, NCI_LOW, NCI_RED

    legend = {'bar': ((tuple(NCI_BLUE), tuple(NCI_GREEN), tuple(NCI_RED)), NCI_LOW, NCI_HIGH, 'sign(λ₂)ρ, а.е.')} \
        if scale else None
    picture, engine = _model_picture(_file(folder, stem, f'{kind}_surface', '.png'), molecule, meshes,
                                     f'{kind.upper()} · изоповерхность {level:g}', view, legend=legend)
    return {'scatter': str(scatter_path), 'picture': picture, 'engine': engine, 'scale': _scale_text(legend),
            'cubes': [str(sign_path), str(field_path)], 'isovalue': level,
            'triangles': int(sum(len(m.triangles) for m in meshes))}


def esp_surface(path, out=None, cores=7, view=None, configured=None, scale=True, range=None):  # noqa: A002
    """The ESP on ρ = 0.001 (Multiwfn): the picture (range [low, high] kcal/mol — white on zero, one scale for many
    pictures; view 'top' — on a ring), the statistics, and the surface itself for a figure drawn elsewhere — the
    vertices (x, y, z Å, ESP a.u. and kcal/mol) and the triangles (0-based vertex numbers) as CSV (0.356.4)."""
    span = None if range is None else tuple(x / KCAL for x in colour_range(range))
    view_angles(view)  # a wrong view before Multiwfn runs
    multiwfn, program = _multiwfn()
    source = wavefunction_file(path, configured)
    folder, stem = _folder(path, out), _stem(source)
    found = load(path, configured)
    made = multiwfn.run_esp(program, source, cores)
    from dataclasses import replace

    from modules.compass.view import surfaces as meshes_of

    points, esp = np.asarray(made['points'], float), np.asarray(made['esp'], float)
    mesh = meshes_of.isosurface(made['density'], 0.001)  # the surface of Multiwfn, ρ = 0.001
    meshes, limit, files = [], None, {}
    if mesh is not None:  # the ESP of its vertices onto ours: red negative, blue positive (as Compass)
        on = meshes_of.nearest_values(mesh.vertices, points, esp)
        colours, limit = scale_colors(on, reverse=True, span=span)  # − red, 0 white, + blue (an ESP map)
        meshes = [replace(mesh, colors=colours)]
        files = _write_surface(folder, stem, mesh.vertices, mesh.triangles, on)
    legend = None
    if scale and limit is not None:  # − red … + blue, in kcal/mol as Multiwfn and the articles give it
        low, high = (span[0] * KCAL, span[1] * KCAL) if span else (-limit * KCAL, limit * KCAL)
        legend = {'bar': (tuple(reversed(SCALE)), low, high, 'ESP, ккал/моль')}
    picture, engine = _model_picture(_file(folder, stem, 'esp_surface', '.png'), found.molecule, meshes,
                                     'ESP на поверхности ρ = 0,001', view, opacity=ESP_OPACITY, legend=legend)
    summary = {k: v for k, v in made.items() if k not in ('text', 'points', 'esp', 'density')
               and isinstance(v, (int, float, str, list, tuple, dict))}
    return {'picture': picture, 'engine': engine, 'scale': _scale_text(legend), 'colour_limit': limit, **files,
            'view': list(view_angles(view)),
            'summary': json.loads(json.dumps(summary, default=float))}


KCAL = 627.5095  # kcal/mol in a hartree (Multiwfn's factor)


def _write_surface(folder, stem, vertices, triangles, values):
    """The surface for a figure drawn elsewhere: vertices (x, y, z Å, ESP a.u., kcal/mol) and triangles (0-based)."""
    vertices, triangles = np.asarray(vertices, float), np.asarray(triangles, int)
    values = np.asarray(values, float).ravel()
    first = _file(folder, stem, 'esp_vertices', '.csv')
    rows = np.column_stack((vertices, values, values * KCAL))
    np.savetxt(first, rows, delimiter=',', fmt=['%.5f', '%.5f', '%.5f', '%.8f', '%.4f'],
               header='x_A,y_A,z_A,esp_au,esp_kcal_mol', comments='')
    second = _file(folder, stem, 'esp_triangles', '.csv')
    np.savetxt(second, triangles, delimiter=',', fmt='%d', header='i,j,k', comments='')
    return {'vertices': str(first), 'triangles': str(second), 'vertex_count': len(vertices),
            'triangle_count': len(triangles)}


# -- spectra ----------------------------------------------------------------------------------------------------------
def spectrum(path, kind='ir', width=None, out=None):
    from dataclasses import replace

    from modules.spectrum.analysis import ir_spectrum
    from modules.spectrum.readers.outputs import read_any

    path = Path(str(path)).expanduser()
    output = read_any(_text(path), path)
    folder, stem = _folder(path, out), _stem(path)
    figure = _figure((6.4, 4.0))
    axes = figure.add_subplot()
    rows = []
    if kind in ('ir', 'raman'):
        modes = [m for m in output.modes if m.frequency > 0]
        if kind == 'raman':
            modes = [replace(m, intensity=m.raman_activity) for m in modes if m.raman_activity is not None]
        modes = [m for m in modes if m.intensity is not None]
        if not modes:
            raise ValueError(f'no {kind.upper()} intensities in {path.name}')
        x, y = ir_spectrum.broaden(modes, float(width or 15))
        axes.plot(x, y, color='#2b5c8a')
        top = max(m.intensity for m in modes) or 1.0
        axes.vlines([m.frequency for m in modes], 0, [m.intensity / top * y.max() for m in modes], color='#999999',
                    linewidth=0.6)
        axes.set_xlim(x.max(), 0)
        axes.set_xlabel('см⁻¹')
        axes.set_ylabel('км/моль' if kind == 'ir' else 'Å⁴/а.е.м.')
        rows = [{'frequency_cm1': round(m.frequency, 2), 'intensity': m.intensity} for m in modes]
    elif kind == 'uvvis':
        states = list(output.absorption)
        if not states:
            raise ValueError(f'no excited states in {path.name}')
        sigma = float(width or 0.25)  # eV
        energies = np.linspace(max(0.5, min(s.energy_ev for s in states) - 1.5), max(s.energy_ev for s in states) + 1.5,
                               1500)
        curve = sum(s.fosc * np.exp(-0.5 * ((energies - s.energy_ev) / sigma) ** 2) for s in states)
        axes.plot(1239.84193 / energies, curve, color='#7b3294')
        axes.vlines([s.wavelength for s in states], 0, [s.fosc for s in states], color='#999999', linewidth=0.8)
        axes.set_xlabel('нм')
        axes.set_ylabel('f')
        rows = [{'state': s.state, 'energy_ev': s.energy_ev, 'wavelength_nm': s.wavelength, 'f': s.fosc}
                for s in states]
    elif kind == 'nmr':
        shieldings = list(output.shieldings)
        if not shieldings:
            raise ValueError(f'no NMR shieldings in {path.name}')
        for element in sorted({s.element for s in shieldings}):
            chosen = [s.isotropic for s in shieldings if s.element == element]
            axes.vlines(chosen, 0, 1, label=element, linewidth=1.5, color=COLORS.get(element, '#555555')
                        if element != 'H' else '#555555')
        axes.invert_xaxis()
        axes.set_xlabel('σ, м.д. (экранирование; δ = σ(эталон) − σ)')
        axes.set_yticks([])
        axes.legend(fontsize=8)
        rows = [{'atom': s.atom, 'element': s.element, 'sigma_ppm': s.isotropic} for s in shieldings]
    else:
        raise ValueError("kind is 'ir', 'raman', 'uvvis' or 'nmr'")
    axes.set_title(f'{kind.upper()} · {path.name}', fontsize=10)
    picture = _file(folder, stem, f'spectrum_{kind}', '.png')
    figure.savefig(picture, bbox_inches='tight')
    table = _file(folder, stem, f'spectrum_{kind}', '.json')
    table.write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=float), encoding='utf-8')
    return {'picture': str(picture), 'table': str(table), 'lines': len(rows)}


# -- pictures as Compass draws them (0.356.0, the owner: «в азимуте картинки поверхностей смотрятся лучше») ------------
SIZE = 900  # px of the picture of the model
# the scale of a signed value (the owner, 2026-12-07: «карта будто какая-то не яркая»; blue – green – red was tried and
# dropped)
# blue – white – red, saturated at the ends (the owner: «пусть белый будет, как был, просто цвета более насыщенными»)
SCALE = ('#0a2fd8', '#ffffff', '#d8120a')


def colour_range(span):
    """(low, high) of a range asked for: low < 0 < high — white stays on zero (0.356.4, for the pictures of an article
    on one scale: «range: [-60, 30]»)."""
    try:
        low, high = (float(x) for x in span)
    except (TypeError, ValueError):
        raise ValueError('range is [low, high], low < 0 < high, e.g. [-60, 30]') from None
    if not low < 0 < high:
        raise ValueError(f'range {[low, high]}: low < 0 < high — white is on zero')
    return low, high


def scale_colors(values, limit=None, reverse=False, span=None):
    """((n, 3) colours 0–1, limit) of values on SCALE from −limit to +limit (reverse: + blue, − red — the ESP); with
    span = (low, high) the two halves are stretched apart — low…0 and 0…high, white on zero, beyond them the ends."""
    values = np.asarray(values, float)
    if limit is None:
        limit = float(np.nanmax(np.abs(values))) if values.size else 1.0
    limit = limit or 1.0
    if span is not None:
        low, high = colour_range(span)
        flat = values.ravel()
        t = np.where(flat < 0, 0.5 - 0.5 * np.clip(flat / low, 0, 1), 0.5 + 0.5 * np.clip(flat / high, 0, 1))
        limit = max(-low, high)
    else:
        t = np.clip((values.ravel() / limit + 1.0) / 2.0, 0.0, 1.0)
    if reverse:
        t = 1.0 - t
    stops = np.array([[int(c[k:k + 2], 16) / 255.0 for k in (1, 3, 5)] for c in SCALE])
    places = np.linspace(0.0, 1.0, len(stops))
    out = np.stack([np.interp(t, places, stops[:, k]) for k in range(3)], axis=1)
    return out, limit


def scale_map(reverse=False):
    """SCALE as a colour map; reverse — − red, + blue (the ESP, as on its surface)."""
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list('azimuth_bwr', SCALE[::-1] if reverse else SCALE)
OPACITY = 0.7  # the surfaces half seen through: the molecule stays visible inside (the owner, 2026-12-07)
ESP_OPACITY = 0.6  # the ESP surface wraps the whole molecule — more transparent still


VIEWS = {'top': (90.0, -90.0), 'side': (0.0, -90.0), 'oblique': VIEW}  # top: along the normal of the mean plane


def view_angles(view=None):
    """(elevation, azimuth) of view: None — VIEW; 'top' (on a ring: along the normal of the mean plane of the atoms),
    'side', 'oblique'; or [elevation, azimuth] in degrees."""
    if view is None:
        return VIEW
    if isinstance(view, str):
        if view.lower() not in VIEWS:
            raise ValueError(f'view is one of {", ".join(VIEWS)} or [elevation, azimuth]')
        return VIEWS[view.lower()]
    try:
        elevation, azimuth = (float(x) for x in view)
    except (TypeError, ValueError):
        raise ValueError('view is top, side, oblique or [elevation, azimuth]') from None
    return elevation, azimuth


def _view_matrix(positions, view=None):
    """(centre, M): v = (x − centre) @ M — x right, y up, z towards the viewer; the molecule in the frame of its axes,
    tilted by 90° − elevation about x and turned by azimuth about the normal (VIEW by default)."""
    centre, rotation = _frame(positions)
    elevation, azimuth = view_angles(view)
    tilt, spin = np.radians(90.0 - float(elevation)), np.radians(float(azimuth) + 90.0)
    turn = np.array([[np.cos(spin), -np.sin(spin), 0], [np.sin(spin), np.cos(spin), 0], [0, 0, 1]])
    lean = np.array([[1, 0, 0], [0, np.cos(tilt), -np.sin(tilt)], [0, np.sin(tilt), np.cos(tilt)]])
    return centre, rotation.T @ turn @ lean


def _render_in_child(path, molecule, meshes, title, view, opacity, legend):
    """_render_model in a child Python (its main thread); RuntimeError when it did not make the picture."""
    import pickle
    import subprocess
    import sys
    import tempfile

    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix='azimuth-render-') as folder:
        job = Path(folder) / 'picture.pickle'
        job.write_bytes(pickle.dumps((str(path), molecule, meshes, title, view, opacity, legend)))
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [str(root), os.environ.get('PYTHONPATH')])))
        try:
            done = subprocess.run([sys.executable, '-c', 'import sys; from azimuth.headless_wavefunction import '
                                   '_render_child; _render_child(sys.argv[1])', str(job)], cwd=str(root), env=env,
                                  capture_output=True, text=True, encoding='utf-8', errors='replace',
                                  timeout=RENDER_SECONDS)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f'VTK in a child process: no picture in {RENDER_SECONDS} s') from exc
    if done.returncode != 0 or not Path(path).is_file():
        reason = (done.stderr or '').strip().splitlines()[-1:] or [f'exit code {done.returncode}']
        raise RuntimeError(f'VTK in a child process: {reason[0][:200]}')
    return str(path)


def _render_child(job):
    """The child of _render_in_child: draws the picture of the pickle in its main thread."""
    import pickle

    path, molecule, meshes, title, view, opacity, legend = pickle.loads(Path(job).read_bytes())
    _render_model(path, molecule, meshes, title, view, opacity, legend=legend)


def _render_model(path, molecule, meshes, title, view=None, opacity=OPACITY, size=SIZE, legend=None):
    """The atoms (ball and stick, the colours of Compass), the bonds and the meshes (surfaces.Mesh) drawn by the
    off-screen VTK of Compass (vtk_model.render: its light and material), on white, with the title; PNG path."""
    from modules.compass.chemistry.builder import connections
    from modules.compass.view import vtk_model
    from modules.compass.view.raster import build_scene
    from modules.compass.view.schemes import AZIMUTH

    positions = np.array([a.position for a in molecule.atoms], float)
    centre, matrix = _view_matrix(positions, view)
    every = [positions] + [m.vertices for m in meshes if len(m.vertices)]
    shown = np.vstack(every) - centre
    reach = np.abs(shown @ matrix)[:, :2].max() + 0.6
    scale = 0.45 * size / max(reach, 1.0)

    def project(points):
        v = (np.asarray(points, float) - centre) @ matrix
        return np.column_stack((size / 2 + v[:, 0] * scale, size / 2 - v[:, 1] * scale, v[:, 2] * scale))

    def rgb(name):
        name = name.lstrip('#')
        return tuple(int(name[k:k + 2], 16) for k in (0, 2, 4))

    pixels = project(positions)
    atoms = [(x, y, z, scale * (0.17 if a.symbol == 'H' else 0.24), rgb(AZIMUTH.get(a.symbol, '#9c80b7')))
             for (x, y, z), a in zip(pixels, molecule.atoms)]
    bonds = [(i, j, order, max(1.0, scale * 0.08)) for i, j, order in connections(molecule)]
    spheres, rods = build_scene(atoms, bonds, 'smooth', None, True, 'dashed')
    surfaces = []
    for mesh in meshes:
        colours = mesh.colors if mesh.colors is not None else vtk_model.hex_rgb(mesh.color)
        surfaces.append((project(mesh.vertices), np.asarray(mesh.normals, float) @ matrix, mesh.triangles, colours,
                         opacity))
    rgb_image = _draw(vtk_model, size, spheres, rods, surfaces)
    figure = _figure((7.0, 6.3) if legend and 'bar' in legend else (6.0, 6.3))
    axes = figure.add_axes((0, 0, 0.84, 0.94) if legend and 'bar' in legend else (0, 0, 1, 0.94))
    axes.imshow(np.clip(rgb_image, 0, 255).astype(np.uint8))
    axes.set_axis_off()
    figure.suptitle(title, fontsize=10)
    _legend(figure, legend)
    figure.savefig(path, facecolor='white')
    return str(path)


def _draw(vtk_model, size, spheres, rods, surfaces, supersample=2):
    """The scene of vtk_model.render on a white background, its colours as they are (RGB, height × width × 3):
    render() takes the coverage from the depth buffer, and a translucent surface writes no depth — the orbitals
    vanished over white. Depth peeling, as the window of Compass (vtk_view.py), orders the translucent layers."""
    try:
        s = vtk_model._window()
        renderer, window = s['renderer'], s['window']
        W = H = size * supersample
        scaled_spheres = [(x * supersample, y * supersample, z * supersample, r * supersample, c)
                          for x, y, z, r, c in spheres]
        scaled_rods = [(tuple(k * supersample for k in a), tuple(k * supersample for k in b), rho * supersample, ca,
                        cb, u) for a, b, rho, ca, cb, u in rods]
        renderer.RemoveAllViewProps()
        renderer.SetBackground(1.0, 1.0, 1.0)
        renderer.SetBackgroundAlpha(1.0)
        renderer.SetUseDepthPeeling(True)
        renderer.SetMaximumNumberOfPeels(12)
        if scaled_spheres:
            renderer.AddActor(vtk_model._sphere_actor(s, scaled_spheres, H))
        if scaled_rods:
            renderer.AddActor(vtk_model._rod_actor(s, scaled_rods, H))
        tops = [z + r for _, _, z, r, _ in scaled_spheres]
        for points, normals, triangles, colours, opacity in surfaces:
            points = np.asarray(points, float) * supersample
            actor, data = vtk_model.surface_actor(triangles, colours, opacity)
            vtk_model.place_surface(data, points, normals, H)
            renderer.AddActor(actor)
            if len(points):
                tops.append(float(points[:, 2].max()))
        window.SetSize(W, H)
        top = max(tops or [0.0]) + 10.0 * W
        camera = renderer.GetActiveCamera()
        camera.ParallelProjectionOn()
        camera.SetFocalPoint(W / 2, H / 2, 0.0)
        camera.SetPosition(W / 2, H / 2, top)
        camera.SetViewUp(0.0, 1.0, 0.0)
        camera.SetParallelScale(H / 2)
        light = vtk_model.LIGHT
        s['light'].SetFocalPoint(W / 2, H / 2, 0.0)
        s['light'].SetPosition(W / 2 + light[0] * top, H / 2 + light[1] * top, light[2] * top)
        renderer.ResetCameraClippingRange()
        window.Render()
        grab = s['grab']
        grab.Modified()
        grab.Update()
        image = grab.GetOutput()
        w, h, _ = image.GetDimensions()
        pixels = s['v']['vtk_to_numpy'](image.GetPointData().GetScalars()).reshape(h, w, -1)[::-1]
    except Exception as exc:  # noqa: BLE001 — the caller draws by matplotlib then
        raise RuntimeError(f'VTK could not draw: {type(exc).__name__}: {exc}') from exc
    finally:
        try:
            renderer.SetBackground(0.0, 0.0, 0.0)
            renderer.SetBackgroundAlpha(0.0)
            renderer.SetUseDepthPeeling(False)
            renderer.RemoveAllViewProps()
        except Exception:  # noqa: BLE001 — the window was never made
            pass
    pixels = vtk_model._resample(pixels, H, W)[..., :3].astype(float)
    return pixels.reshape(size, supersample, size, supersample, 3).mean(axis=(1, 3))


def _legend(figure, legend):
    """The scale of a picture at its right: {'bar': (colours, low, high, label)} — a colour bar, or {'signs':
    [(colour, text), …]} — patches with words."""
    if not legend:
        return
    if 'bar' in legend:
        from matplotlib.cm import ScalarMappable
        from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm

        colours, low, high, label = legend['bar']
        norm = TwoSlopeNorm(0.0, low, high) if low < 0 < high else Normalize(low, high)  # white on zero
        mappable = ScalarMappable(norm, LinearSegmentedColormap.from_list('scale', list(colours)))
        place = figure.add_axes((0.86, 0.16, 0.035, 0.66))
        bar = figure.colorbar(mappable, cax=place)
        bar.set_label(label, fontsize=10)
        bar.ax.tick_params(labelsize=9)
    else:
        from matplotlib.patches import Patch

        handles = [Patch(facecolor=c, edgecolor='#333333', label=t) for c, t in legend['signs']]
        figure.legend(handles=handles, loc='lower right', fontsize=10, frameon=False)


def _scale_text(legend):
    """What the scale on a picture says, for the answer: 'ESP, ккал/моль: −12.3 … 12.3' or '+0.05, −0.05'."""
    if not legend:
        return None
    if 'bar' in legend:
        _, low, high, label = legend['bar']
        return f'{label}: {low:.4g} … {high:.4g}'
    return ', '.join(text for _, text in legend['signs'])


RENDER_SECONDS = 120  # the child process drawing one picture


def _model_picture(path, molecule, meshes, title, view=None, opacity=OPACITY, legend=None):
    """Compass's VTK when it can draw here; the picture of matplotlib otherwise (a machine without OpenGL).

    VTK draws through OpenGL, which on macOS lives on the main thread only: an analysis of the MCP server runs in a
    thread of its own (headless_queue.start_task), and drawing there killed the whole server — every surface and ESP,
    5 times of 5 (2026-12-07, 0.356.3). Off the main thread the picture is drawn by a child Python in its main thread;
    if the child fails, only it dies and matplotlib draws instead (the reason in engine). On Windows always in a child
    (0.368.0): the software OpenGL of GitHub's Windows machines died in _draw with an access violation and took the
    tests with it — a driver that crashes kills the child only, and matplotlib draws.
    """
    try:
        if threading.current_thread() is threading.main_thread() and os.name != 'nt':
            return _render_model(path, molecule, meshes, title, view, opacity, legend=legend), 'vtk'
        return _render_in_child(path, molecule, meshes, title, view, opacity, legend), 'vtk (child process)'
    except (RuntimeError, ImportError, OSError) as exc:
        surfaces = [(m.vertices, m.triangles, m.color if m.colors is None else
                     np.asarray(m.colors, float)[m.triangles].mean(axis=1), 0.6) for m in meshes]
        return _picture_3d(path, molecule, surfaces, title, view, legend), f'matplotlib ({exc})'
