"""Single-window Qt viewer. Geometry preparation runs off the UI thread."""

from collections import deque
from pathlib import Path

import vtk
from PySide6.QtCore import QSignalBlocker, Qt, QThread, QTimer
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QMainWindow,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor

from ..geometry import Geometry
from ..io import read
from ..io.registry import FORMATS
from .controls import FileTabs, GeometryInfo, Selector, Switch, button, label
from .preview import preview
from .render import orient
from .scene import Scene, link_cameras, viewports
from .viewer_qss import STYLE

_windows = set()


class Load(QThread):
    def __init__(self, source, target=None, **options):
        super().__init__()
        self.source = source
        self.options = options
        self.target = target
        self.error = None

    def run(self):
        try:
            if isinstance(self.source, Geometry):
                self.obj = self.source
            else:
                path = Path(self.source)
                self.obj = read(path, grid=0 if path.suffix.lower() == ".vdb" else None)
            self.preview = preview(self.obj, **self.options)
        except Exception as exc:  # noqa: BLE001 - surface backend failures in the GUI
            self.error = f"{type(exc).__name__} · {exc}"


def slider(low, high, value):
    item = QSlider(Qt.Horizontal)
    item.setRange(low, high)
    item.setValue(value)
    return item


class Viewer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("geomio · 3D Viewer")
        self.setAcceptDrops(True)
        self.resize(1160, 810)
        self.setMinimumSize(780, 640)
        self.setStyleSheet(STYLE)
        self.job = None
        self.pending = deque()
        self.errors = []
        self.scenes = []
        self.visible_scenes = []
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        bar = QFrame(objectName="bar")
        header = QHBoxLayout(bar)
        header.setContentsMargins(8, 0, 14, 0)
        header.setSpacing(8)
        self.tabs = FileTabs()
        self.tabs.setExpanding(False)
        self.tabs.setElideMode(Qt.ElideMiddle)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setDrawBase(False)
        self.tabs.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        header.addWidget(self.tabs, 1)
        self.compare = button("Compare", name="toggle", symbol="compare")
        self.linked = button("Link cameras", name="toggle", symbol="link")
        for toggle in (self.compare, self.linked):
            toggle.setCheckable(True)
            header.addWidget(toggle)
        self.compare.setToolTip("Show all files side by side")
        self.linked.setToolTip(
            "Match rotation, pan, relative zoom and projection across files"
        )
        self.open_button = button("Open files", self.choose, "open", "open")
        shortcut = QKeySequence(QKeySequence.StandardKey.Open)
        self.open_button.setShortcut(shortcut)
        self.open_key = shortcut.toString(QKeySequence.SequenceFormat.NativeText)
        self.open_button.setToolTip(f"Open files ({self.open_key})")
        header.addWidget(self.open_button)
        layout.addWidget(bar)
        row = QHBoxLayout()
        row.setSpacing(0)
        layout.addLayout(row, 1)
        self.canvas = QVTKRenderWindowInteractor(root)
        row.addWidget(self.canvas, 1)
        self.empty = vtk.vtkRenderer()
        self.window = self.canvas.GetRenderWindow()
        self.window.SetMultiSamples(4)
        self.window.AddRenderer(self.empty)
        self.canvas.SetInteractorStyle(vtk.vtkInteractorStyleTrackballCamera())
        self.axes = vtk.vtkOrientationMarkerWidget()
        self.axes.SetOrientationMarker(vtk.vtkAxesActor())
        self.axes.SetInteractor(self.window.GetInteractor())
        self.axes.SetViewport(0, 0, 0.18, 0.18)
        self.hint = vtk.vtkTextActor()
        self.hint.SetInput("Drop 3D files here")
        self.hint.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        self.hint.SetPosition(0.5, 0.5)
        font = self.hint.GetTextProperty()
        font.SetFontSize(24)
        font.SetJustificationToCentered()
        font.SetColor(0.35, 0.51, 0.61)
        self.empty.AddActor2D(self.hint)
        panel = QFrame(objectName="panel")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setFixedWidth(298)
        scroll.setWidget(panel)
        row.addWidget(scroll)
        side = QVBoxLayout(panel)
        side.setContentsMargins(18, 18, 18, 16)
        side.setSpacing(8)
        self.info = GeometryInfo()
        side.addWidget(self.info)
        side.addSpacing(3)
        side.addWidget(label("Camera", "section"))
        views = QGridLayout()
        views.setSpacing(6)
        views = QGridLayout()
        for i, (key, title) in enumerate(
            [
                ("iso", "Isometric"),
                ("front", "Front"),
                ("side", "Right"),
                ("top", "Top"),
            ]
        ):
            views.addWidget(
                button(title, lambda checked=False, k=key: self.view(k), symbol=key),
                i // 2,
                i % 2,
            )
        side.addLayout(views)
        fit = button("Fit to view   (F)", self.fit, "fit", "fit")
        fit.setShortcut("F")
        side.addWidget(fit)
        self.parallel = Switch("Orthographic projection")
        side.addWidget(self.parallel)
        side.addWidget(QFrame(objectName="rule"))
        side.addWidget(label("Representation", "section"))
        self.representation = Selector()
        self.representation.activated.connect(self.change_representation)
        side.addWidget(self.representation)
        self.slice_box = QWidget()
        slice_row = QHBoxLayout(self.slice_box)
        slice_row.setContentsMargins(0, 0, 0, 0)
        self.slice_label = label("")
        self.slice_slider = slider(0, 1, 0)
        self.slice_slider.setTracking(False)
        self.slice_slider.valueChanged.connect(self.change_slice)
        slice_row.addWidget(self.slice_label)
        slice_row.addWidget(self.slice_slider, 1)
        side.addWidget(self.slice_box)
        side.addWidget(label("Display", "section"))
        self.mode = Selector()
        self.mode.addItems(["Shaded", "Shaded with edges", "Wireframe", "Vertices"])
        side.addWidget(self.mode)
        self.opacity = slider(5, 100, 100)
        self.point_size = slider(1, 16, 3)
        self.opacity_text = label("", "value")
        self.size_text = label("", "value")
        for caption, value, control in [
            ("Opacity", self.opacity_text, self.opacity),
            ("Point size", self.size_text, self.point_size),
        ]:
            line = QHBoxLayout()
            line.addWidget(label(caption), 1)
            line.addWidget(value)
            side.addLayout(line)
            side.addWidget(control)
            control.setAccessibleName(caption)
            control.valueChanged.connect(self.style_scene)
        self.mode.currentIndexChanged.connect(self.style_scene)
        self.field_box = QWidget()
        iso = QHBoxLayout(self.field_box)
        iso.setContentsMargins(0, 0, 0, 0)
        iso.addWidget(label("Isovalue"))
        self.level = QDoubleSpinBox()
        self.level.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.level.setRange(-1e30, 1e30)
        self.level.setDecimals(7)
        iso.addWidget(self.level, 1)
        iso.addWidget(button("Apply", self.update_level))
        self.field_box.hide()
        side.addWidget(self.field_box)
        side.addWidget(QFrame(objectName="rule"))
        self.dark = Switch("Dark background")
        side.addWidget(self.dark)
        side.addStretch()
        self.parallel.toggled.connect(self.style_scene)
        self.dark.toggled.connect(self.background)
        self.status = label("", "status")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(36)
        layout.addWidget(self.status)
        self.canvas.Initialize()
        self.tabs.currentChanged.connect(self.select)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.compare.toggled.connect(self.arrange)
        self.linked.toggled.connect(self.link)
        for event in (
            "LeftButtonPressEvent",
            "MiddleButtonPressEvent",
            "RightButtonPressEvent",
            "MouseWheelForwardEvent",
            "MouseWheelBackwardEvent",
        ):
            self.window.GetInteractor().AddObserver(event, self.pick_view, 1.0)
        self.select()
        self.ready()

    def ready(self):
        self.status.setText(
            "Left drag to orbit      Middle drag to pan      Scroll to zoom      "
            f"F to fit      {self.open_key} to open"
        )

    @property
    def active(self):
        index = self.tabs.currentIndex()
        return self.scenes[index] if index >= 0 else None

    def choose(self):
        suffixes = " ".join("*." + k for k, v in sorted(FORMATS.items()) if v.read)
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Open geometry", "", f"3D files ({suffixes});;All files (*)"
        )
        self.open_files(paths)

    def dragEnterEvent(self, event):
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.open_files(
            [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        )
        event.acceptProposedAction()

    def open_files(self, sources):
        if not sources:
            return
        if not self.job:
            self.errors.clear()
        self.pending.extend(sources)
        if not self.job:
            self.next_file()

    def next_file(self):
        if self.pending:
            self.start_job(Load(self.pending.popleft()))
        elif self.errors:
            self.status.setText("Failed to load " + " | ".join(self.errors)[:350])
        else:
            self.ready()

    def change_representation(self, row):
        self.refresh(mode=self.representation.itemText(row))

    def change_slice(self, index):
        self.refresh(mode=self.active.representation, index=index)

    def update_level(self):
        self.refresh(mode="Isosurface", level=self.level.value())

    def refresh(self, **options):
        scene = self.active
        if scene and scene.obj is not None and not self.job:
            self.errors.clear()
            self.start_job(Load(scene.obj, target=scene, **options))

    def start_job(self, job):
        self.job = job
        name = (
            type(job.source).__name__
            if isinstance(job.source, Geometry)
            else Path(job.source).name
        )
        self.status.setText(f"Preparing {name}...    {len(self.pending)} queued")
        self.representation.setEnabled(False)
        self.slice_box.setEnabled(False)
        self.field_box.setEnabled(False)
        job.finished.connect(self.loaded)
        job.start()

    def loaded(self):
        job, self.job = self.job, None
        self.slice_box.setEnabled(True)
        self.field_box.setEnabled(True)
        try:
            if job.error:
                raise ValueError(job.error)
            if job.target is None:
                self.add_scene(Scene.create(job.source, job.obj, job.preview))
            elif job.target in self.scenes:
                job.target.replace(job.obj, job.preview)
                job.target.renderer.ResetCameraClippingRange()
        except (TypeError, ValueError, RuntimeError, OverflowError) as exc:
            name = (
                type(job.source).__name__
                if isinstance(job.source, Geometry)
                else Path(job.source).name
            )
            self.errors.append(f"{name} ({exc})")
        if job.target is not None:
            self.select()
        else:
            self.representation.setEnabled(
                bool(self.active and len(self.active.modes) > 1)
            )
        self.next_file()

    def add_scene(self, scene):
        if self.active and self.linked.isChecked():
            link_cameras([scene], self.active, True)
        self.scenes.append(scene)
        with QSignalBlocker(self.tabs):
            index = self.tabs.addTab(scene.title.replace("&", "&&"))
            self.tabs.setTabToolTip(index, f"{scene.source}\n{scene.kind}")
            self.tabs.setCurrentIndex(index)
        self.select()

    def close_tab(self, index):
        self.scenes.pop(index)
        with QSignalBlocker(self.tabs):
            self.tabs.removeTab(index)
        self.select()

    def pick_view(self, interactor, event):
        if not self.compare.isChecked():
            return
        renderer = interactor.FindPokedRenderer(*interactor.GetEventPosition())
        for i, scene in enumerate(self.scenes):
            if renderer is scene.renderer:
                self.tabs.setCurrentIndex(i)
                break

    def select(self):
        scene = self.active
        self.info.display(scene)
        self.representation.clear()
        if scene:
            self.representation.addItems(scene.modes)
            self.representation.setCurrentText(scene.representation)
        self.representation.setEnabled(
            bool(not self.job and scene and len(scene.modes) > 1)
        )
        self.slice_box.setVisible(scene is not None and scene.index is not None)
        if scene and scene.index is not None:
            axis = "XYZ".index(scene.representation[-1])
            n = scene.obj.grid.shape[axis]
            with QSignalBlocker(self.slice_slider):
                self.slice_slider.setRange(0, n - 1)
                self.slice_slider.setValue(scene.index)
            self.slice_label.setText(f"Slice {scene.index + 1} / {n}")
        self.field_box.setVisible(scene is not None and scene.level is not None)
        if scene and scene.level is not None:
            self.level.setValue(scene.level)
        self.mode.setEnabled(bool(scene and scene.surface))
        self.parallel.setEnabled(bool(scene))
        with (
            QSignalBlocker(self.mode),
            QSignalBlocker(self.opacity),
            QSignalBlocker(self.point_size),
            QSignalBlocker(self.parallel),
        ):
            self.mode.setCurrentIndex(scene.mode if scene else 0)
            self.opacity.setValue(scene.opacity if scene else 100)
            self.point_size.setValue(scene.point_size if scene else 3)
            self.parallel.setChecked(
                bool(scene and scene.renderer.GetActiveCamera().GetParallelProjection())
            )
        self.slider_labels()
        self.arrange()

    def link(self, enabled):
        if self.active:
            link_cameras(self.scenes, self.active, enabled)
            self.window.Render()

    def arrange(self):
        tiled = self.compare.isChecked() and len(self.scenes) > 1
        visible = list(self.scenes) if tiled else ([self.active] if self.active else [])
        if visible != self.visible_scenes:
            self.axes.SetEnabled(False)
            self.window.RemoveRenderer(self.empty)
            for scene in self.visible_scenes:
                self.window.RemoveRenderer(scene.renderer)
            self.visible_scenes = visible
            if not visible:
                self.window.AddRenderer(self.empty)
            else:
                for scene, viewport in zip(visible, viewports(len(visible))):
                    scene.renderer.SetViewport(*viewport)
                    self.window.AddRenderer(scene.renderer)
                    scene.caption.SetVisibility(tiled)
                if not tiled:
                    self.axes.SetCurrentRenderer(self.active.renderer)
                    self.axes.SetEnabled(True)
                    self.axes.InteractiveOff()
        self.background()

    def background(self):
        dark = self.dark.isChecked()
        for renderer in [self.empty, *(s.renderer for s in self.visible_scenes)]:
            renderer.SetBackground(*((0.06, 0.09, 0.14) if dark else (0.8, 0.85, 0.89)))
            renderer.SetBackground2(
                *((0.14, 0.2, 0.27) if dark else (0.97, 0.98, 0.99))
            )
            renderer.GradientBackgroundOn()
        for i, scene in enumerate(self.visible_scenes, 1):
            selected = scene is self.active
            scene.caption.SetInput(f"{i}   {scene.kind}")
            prop = scene.caption.GetTextProperty()
            prop.SetBackgroundColor(
                *((0.01, 0.46, 0.44) if selected else (0.09, 0.17, 0.24))
            )
            prop.SetBackgroundOpacity(0.95 if selected else 0.72)
        self.window.Render()

    def fit(self):
        if self.active:
            self.active.renderer.ResetCamera()
            self.window.Render()

    def view(self, key):
        if self.active:
            orient(self.active.renderer, key)
            self.window.Render()

    def slider_labels(self):
        self.opacity_text.setText(f"{self.opacity.value()}%")
        self.size_text.setText(f"{self.point_size.value()} px")

    def style_scene(self):
        self.slider_labels()
        scene = self.active
        if scene:
            scene.renderer.GetActiveCamera().SetParallelProjection(
                self.parallel.isChecked()
            )
            scene.mode = self.mode.currentIndex()
            scene.opacity = self.opacity.value()
            scene.point_size = self.point_size.value()
            scene.style()
            self.window.Render()

    def closeEvent(self, event):
        if self.job is not None:
            self.job.finished.disconnect(self.loaded)
            self.job.wait()
        self.axes.SetEnabled(False)
        self.canvas.Finalize()
        super().closeEvent(event)


def show(sources, *, compare=False, link_cameras=False):
    app = QApplication.instance()
    standalone = app is None
    if standalone:
        app = QApplication(["geomio"])
    viewer = Viewer()
    viewer.setAttribute(Qt.WA_DeleteOnClose)
    viewer.show()
    viewer.compare.setChecked(compare)
    viewer.linked.setChecked(link_cameras)
    if sources:
        QTimer.singleShot(0, viewer, lambda: viewer.open_files(sources))
    if standalone:
        app.exec()
    else:
        _windows.add(viewer)
        viewer.destroyed.connect(lambda: _windows.discard(viewer))
