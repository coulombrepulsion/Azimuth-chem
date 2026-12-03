import cProfile, io, pstats, time
from pathlib import Path

from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'artifacts' / 'eye' / 'bigpdb.txt'


def test_tmp_bigpdb():
    from modules.compass.chemistry.formats import read_pdb
    from modules.compass.chemistry.editing import add_hydrogens
    from modules.compass.view.viewer import MoleculeView
    from modules.compass.view.bond_depth import model_scene
    from modules.compass.view import vtk_model

    app = QApplication.instance() or QApplication([])
    mol = read_pdb((ROOT / 'ACD_LABS01282513522D.pdb').read_text())
    full = add_hydrogens(mol)
    full = full[0] if isinstance(full, tuple) else full
    lines = [f'atoms: file {len(mol.atoms)}, with H {len(full.atoms)}']
    view = MoleculeView()
    view.resize(1400, 900)
    view.show()
    view.set_molecule(full)
    app.processEvents()
    def frame():
        view.yaw += 2.0
        view._paint_camera = view.camera()
        try:
            spheres, rods = model_scene(view, view.projected(), view.palette, 2.0)
        finally:
            view._paint_camera = None
        return spheres, rods
    t = time.perf_counter()
    for _ in range(10):
        spheres, rods = frame()
    lines.append(f'model_scene x10: {time.perf_counter() - t:.3f} s; spheres {len(spheres)} rods {len(rods)}')
    t = time.perf_counter()
    for _ in range(10):
        actors = vtk_model.scene_actors(spheres, rods, 1800)
        for a in actors:
            a.GetMapper().Update()
    lines.append(f'scene_actors+Update x10: {time.perf_counter() - t:.3f} s')
    from PySide6.QtGui import QImage
    t = time.perf_counter()
    for _ in range(5):
        view.yaw += 2.0
        image = QImage(2800, 1800, QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(2.0)
        view.paint_over_native(image)
    lines.append(f'paint_over_native x5: {time.perf_counter() - t:.3f} s')
    for engine in ('raster',):
        view.engine = engine
        t = time.perf_counter()
        for _ in range(5):
            view.yaw += 2.0
            view.grab()
        lines.append(f'{engine} grab x5: {time.perf_counter() - t:.3f} s')
    # where the time of a VTK frame goes (without the drawing by the graphics card)
    prof = cProfile.Profile()
    prof.enable()
    for _ in range(5):
        s, r = frame()
        for a in vtk_model.scene_actors(s, r, 1800):
            a.GetMapper().Update()
        from PySide6.QtGui import QImage
        image = QImage(2800, 1800, QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(2.0)
        view.paint_over_native(image)
    prof.disable()
    buf = io.StringIO()
    pstats.Stats(prof, stream=buf).sort_stats('cumulative').print_stats(45)
    lines.append(buf.getvalue())
    OUT.write_text('\n'.join(lines))
    view.close()
