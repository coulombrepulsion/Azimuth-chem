"""The model as a scene of POV-Ray — a picture «for the cover»: shadows, highlights and depth that a drawing of the
window does not have (as Avogadro and Chemcraft export it).

§1 PURPOSE
    «Файл → Экспорт → Сохранить рисунок → Сцена POV-Ray…»: the structure as it is seen now — the same turn, the same
    colours and sizes of the atoms, the bonds in two halves of the colours of their atoms, the edges of the cell of a
    crystal — written as a text file for POV-Ray (povray.org, free), rendered there at any size:
    «povray +W2400 +H1800 +A scene.pov».
§2 ALGORITHM
    Each position is moved to the centre of the camera of the model and turned as the model is (view(p) — the turn of
    the window: x to the right, y up, z towards the eye) and written as <x, y, −z>: POV-Ray is left-handed, its z goes
    away from the eye. An orthographic camera on −z looks at the origin; its window takes the atoms with their radii and
    a margin of 8 %, in the proportions of the picture. Two lights from the upper left front and a weak one from the
    right, a faint ambient light; the atoms and bonds with a phong highlight. Atoms: spheres of the radii given (Å);
    bonds: two cylinders from each atom to the middle, each of its atom's colour; the cell: thin grey cylinders, a, b, c
    in red, green and blue as on the model. The background — the colour given, or transparent (rgbt, «+UA» in POV-Ray).
§4 SPECIFICATION
    scene(atoms [(symbol, (x, y, z))], bonds [(i, j)], colors {symbol: '#rrggbb'}, radii [Å per atom], view(p) ->
    (x, y, z), centre=(0, 0, 0), bond_radius=0.08, cell=(), background='#ffffff' | None, size=(1600, 1200),
    title='') -> str.
§7 TESTS tests/compass/test_povray.py; the action — tests/gui/test_gui_crystal.py::test_the_model_as_a_povray_scene.
"""

GREY = '#8a97a6'
AXES = ('#d65454', '#2ca77a', '#528edf')


def _rgb(colour):
    colour = (colour or '#9aa6b8').lstrip('#')
    return tuple(int(colour[k:k + 2], 16) / 255.0 for k in (0, 2, 4))


def _vec(p):
    return '<' + ', '.join(f'{x:.5f}' for x in p) + '>'


def _pigment(colour):
    r, g, b = _rgb(colour)
    return f'pigment {{ rgb <{r:.4f}, {g:.4f}, {b:.4f}> }} finish {{ Shiny }}'


def scene(atoms, bonds, colors, radii, view, centre=(0.0, 0.0, 0.0), bond_radius=0.08, cell=(), background='#ffffff',
          size=(1600, 1200), title=''):
    def place(p):
        x, y, z = view(tuple(p[k] - centre[k] for k in range(3)))
        return (x, y, -z)

    points = [place(p) for _, p in atoms]
    edges = [(place(a), place(b)) for a, b in cell]
    reach = [abs(c) + r for (x, y, _), r in zip(points, radii) for c in (x, y)] + \
        [abs(c) for a, b in edges for q in (a, b) for c in q[:2]]
    half = max(reach + [1.0]) * 1.08
    width, height = size
    aspect = width / height
    up, right = (2 * half, 2 * half * aspect) if aspect >= 1 else (2 * half / aspect, 2 * half)
    depth = max([abs(z) + r for (_, _, z), r in zip(points, radii)] + [1.0]) + 10.0
    lines = [
        '// ' + (title or 'Azimuth') + ' — a scene of the model of Azimuth for POV-Ray (povray.org)',
        f'// render: povray +W{width} +H{height} +A0.1 scene.pov' + ('' if background else '   (+UA: a transparent '
                                                                     'background)'),
        '#version 3.7;',
        'global_settings { assumed_gamma 1.0 }',
        '#declare Shiny = finish { ambient 0.12 diffuse 0.75 specular 0.45 roughness 0.02 phong 0.35 phong_size 60 };',
        # look_at last: POV-Ray turns up and right given after it (its manual, «Camera»)
        f'camera {{ orthographic location <0, 0, {-depth:.3f}> up <0, {up:.4f}, 0> right <{right:.4f}, 0, 0> '
        f'look_at <0, 0, 0> }}',
        f'light_source {{ <{-2 * half:.3f}, {2 * half:.3f}, {-3 * depth:.3f}> color rgb 0.95 }}',
        f'light_source {{ <{3 * half:.3f}, {half:.3f}, {-2 * depth:.3f}> color rgb 0.35 shadowless }}',
    ]
    if background:
        r, g, b = _rgb(background)
        lines.append(f'background {{ rgb <{r:.4f}, {g:.4f}, {b:.4f}> }}')
    else:
        lines.append('background { rgbt <1, 1, 1, 1> }')
    for (symbol, _), p, r in zip(atoms, points, radii):
        lines.append(f'sphere {{ {_vec(p)}, {r:.4f} {_pigment(colors.get(symbol))} }}  // {symbol}')
    for i, j in bonds:
        a, b = points[i], points[j]
        if sum((a[k] - b[k]) ** 2 for k in range(3)) < 1e-8:
            continue
        middle = tuple((a[k] + b[k]) / 2 for k in range(3))
        for end, k in ((a, i), (b, j)):
            lines.append(f'cylinder {{ {_vec(end)}, {_vec(middle)}, {bond_radius:.4f} '
                         f'{_pigment(colors.get(atoms[k][0]))} }}')
    for k, (a, b) in enumerate(edges):
        ink = AXES[k] if k < 3 else GREY
        lines.append(f'cylinder {{ {_vec(a)}, {_vec(b)}, {0.035 if k < 3 else 0.022:.3f} {_pigment(ink)} }}')
    return '\n'.join(lines) + '\n'
