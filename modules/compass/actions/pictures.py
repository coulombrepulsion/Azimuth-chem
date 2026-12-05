"""Compass: PNG snapshots and GIF animations of the model (moved from workspace.py).

Since 0.309.0 every picture goes at once into the folder of the pictures of Azimuth (azimuth/picture_folder.py,
«Документы/Azimuth/Картинки»; «Открыть папку картинок» at the foot of the menu of snapshots); with «Настройки → Снимки
→ Спрашивать, куда сохранять» the save dialog asks (azimuth.ui.ask_picture_path), as since 2026-10-22. Nothing is
written into the program folder, and a cancelled dialog writes nothing and renders no frames.
"""

from datetime import datetime
from math import radians
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu

from azimuth.ui import ask_picture_path, smooth
from azimuth.i18n import tr


class PictureTool:
    """Was the mixin PictureActions of the window; a tool of its own — it reaches the window only through the names of
    PORT (azimuth/window_port.WindowPort)."""

    PORT = (
        'preferences',
        'browsing',
        'drawer',
        'error',
        'molecule',
        'notify',
        'trajectory_tool',
        'view_tool',
        'viewer',
    )

    def __init__(self, window):
        from azimuth.window_port import WindowPort

        self.w = WindowPort(window, self.PORT)


    def picture_path(self, suffix):
        """Ask where to save a '.png' or '.gif'; None if the user cancels."""
        title = {'.png': tr('Сохранить снимок'), '.mp4': tr('Сохранить видео')}.get(suffix, tr('Сохранить GIF'))
        name = 'Azimuth-' + datetime.now().strftime('%Y%m%d-%H%M%S')
        return ask_picture_path(self.w.widget, title, name, suffix, getattr(self.w, 'preferences', None))

    def save_screenshot(self, scale=1):
        """The model as PNG (scale 1, or the ×N of «Настройки → Снимки»); returns the path, or None if cancelled or failed."""
        try:
            path = self.picture_path('.png')
            if path is None:
                return None
            self.w.viewer.scale_capture = scale
            try:
                self.w.viewer.screenshot(path)
            finally:
                self.w.viewer.scale_capture = 1
            self.w.notify(tr('Снимок сохранён: ') + str(path), 12000)
            return path
        except OSError as exc:
            self.w.error(exc)

    def snapshot_menu(self):
        from azimuth import defaults

        menu = smooth(QMenu(self.w.widget))
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint)
        menu.addAction(tr('Снимок PNG')).triggered.connect(lambda: self.save_screenshot(1))
        large = defaults.get('picture_scale')  # «Настройки → Снимки» (was ×3)
        menu.addAction(tr('Снимок высокого разрешения') + f' (×{large})').triggered.connect(
            lambda: self.save_screenshot(large))
        # vectors: the atoms, the bonds and everything over them (0.308.0, vector_model.py) — enlarged without pixels
        menu.addAction(tr('Рисунок SVG (векторный)')).triggered.connect(lambda: self.w.view_tool.save_document('.svg'))
        menu.addAction(tr('Рисунок PDF (векторный)')).triggered.connect(lambda: self.w.view_tool.save_document('.pdf'))
        raster = smooth(QMenu(tr('Модель картинкой (как на экране)'), menu))
        raster.setToolTip(tr('Атомы и связи — изображением рендера (точные пересечения сфер, мягкие тени), подписи — '
                             'векторами'))
        raster.addAction(tr('Рисунок SVG')).triggered.connect(lambda: self.w.view_tool.save_document('.svg', vector=False))
        raster.addAction(tr('Рисунок PDF')).triggered.connect(lambda: self.w.view_tool.save_document('.pdf', vector=False))
        menu.addMenu(raster)
        item = menu.addAction(tr('Прозрачный фон'))
        item.setCheckable(True)
        item.setChecked(self.w.viewer.transparent)
        item.toggled.connect(self.set_transparent_pictures)
        menu.addSeparator()
        menu.addAction(tr('GIF: вращение молекулы')).triggered.connect(self.save_rotation_gif)
        steps = [s for s in self.w.drawer.steps if s.geometry is not None] if self.w.browsing else []
        item = menu.addAction(tr('GIF: шаги оптимизации'))
        item.setEnabled(len(steps) > 1)
        item.triggered.connect(self.save_steps_gif)
        if not self.w.browsing:
            item.setToolTip(tr('Откройте шаги оптимизации (☰), чтобы записать их'))
        # 0.319.0: the steps as a video (a trajectory of GROMACS above all) — ffmpeg comes with GROMACS
        video = menu.addAction(tr('Видео MP4: шаги или траектория'))
        video.setEnabled(len(steps) > 1)
        video.triggered.connect(self.save_steps_mp4)
        menu.addSeparator()
        # the snapshots go there at once (azimuth/picture_folder.py, 0.309.0)
        folder = menu.addAction(tr('Открыть папку картинок'))
        folder.setToolTip(tr('Сюда сразу сохраняются снимки и картинки графиков; папка и формат — «Настройки → Снимки»'))
        folder.triggered.connect(self.open_pictures_folder)
        return menu

    def open_pictures_folder(self):
        """The folder of the pictures of Azimuth in Finder / Explorer (0.309.0)."""
        from azimuth import picture_folder

        try:
            return picture_folder.open_folder()
        except OSError as exc:
            self.w.error(exc)
            return None

    def set_transparent_pictures(self, on):
        """The switch of the menu and of «Настройки → Снимки» — one choice, kept until the next start."""
        from azimuth import defaults

        self.w.viewer.transparent = defaults.put('picture_transparent', on, getattr(self.w, 'preferences', None))
        return self.w.viewer.transparent

    def _frame(self):
        pixmap = self.w.viewer.render_image(1, self.w.viewer.transparent)
        return pixmap.toImage()

    def write_gif(self, path, frames, delay_ms):
        from modules.compass.view.gif import write_gif

        write_gif(path, frames, delay_ms)
        self.w.notify(tr('GIF сохранён: ') + str(path), 12000)
        return path

    def save_rotation_gif(self):
        """A full turn about the vertical axis of the screen, 36 frames of 10°."""
        if not self.w.molecule.atoms:
            return
        try:
            path = self.picture_path('.gif')
            if path is None:
                return None
            self.w.viewer.keep_camera()
            yaw = self.w.viewer.yaw
            frames = []
            for k in range(36):
                self.w.viewer.yaw = yaw + k * radians(10)
                frames.append(self._frame())
            self.w.viewer.yaw = yaw
            self.w.viewer.update()
            return self.write_gif(path, frames, 80)
        except (OSError, ValueError) as exc:
            self.w.error(exc)

    def step_frames(self):
        """One picture of each step of the drawer that has a geometry; the step shown is kept."""
        current = self.w.drawer.current
        frames = []
        for row, step in enumerate(self.w.drawer.steps):
            if step.geometry is None:
                continue
            self.w.drawer.select(row)
            self.w.trajectory_tool.show_trajectory_step(row)
            frames.append(self._frame())
        self.w.drawer.select(current)
        return frames

    def save_steps_gif(self):
        """The cycles of the open optimization, one frame each (the starting geometry as in the field)."""
        if not self.w.browsing:
            return
        try:
            path = self.picture_path('.gif')
            if path is None:
                return None
            return self.write_gif(path, self.step_frames(), 400)
        except (OSError, ValueError) as exc:
            self.w.error(exc)

    def save_steps_mp4(self, ffmpeg=None):
        """The steps of the drawer as an MP4 (modules/compass/view/mp4.py), FPS frames a second."""
        from modules.compass.view import mp4

        if not self.w.browsing:
            return None
        try:
            ffmpeg = ffmpeg or mp4.ffmpeg_program()
            if ffmpeg is None:
                raise ValueError(tr('Нет ffmpeg: он ставится вместе с GROMACS («Секстант → Установить программы»).'))
            path = self.picture_path('.mp4')
            if path is None:
                return None
            mp4.write_mp4(path, self.step_frames(), mp4.FPS, ffmpeg)
            self.w.notify(tr('Видео сохранено: ') + str(path), 12000)
            return path
        except (OSError, ValueError) as exc:
            self.w.error(exc)
            return None
