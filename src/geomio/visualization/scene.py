"""Independent file previews and optional camera sharing for comparison."""

from dataclasses import dataclass
from math import ceil, sqrt
from pathlib import Path

import numpy as np
import vtk

from ..geometry import Field, Geometry, Grid, SampledField, SparseField
from .render import actor, orient, style


def viewports(count):
    """Equal-sized tiles, ordered from the top left."""
    cols = ceil(sqrt(count))
    rows = ceil(count / cols)
    for i in range(count):
        y, x = divmod(i, cols)
        yield x / cols, 1 - (y + 1) / rows, (x + 1) / cols, 1 - y / rows


@dataclass(eq=False)
class Scene:
    title: str
    source: str
    kind: str
    renderer: vtk.vtkRenderer
    caption: vtk.vtkTextActor
    transform: vtk.vtkTransform
    obj: Geometry | None = None
    modes: tuple = ()
    representation: str = ""
    index: int | None = None
    items: tuple = ()
    level: float | None = None
    family: str = ""
    points: int = 0
    cells: int = 0
    limits: tuple[float, float] | None = None
    mode: int = 0
    surface: bool = False
    opacity: int = 100
    point_size: int = 3

    @classmethod
    def create(cls, source, obj, data):
        name = type(obj).__name__
        title = name if isinstance(source, Geometry) else Path(source).name
        renderer = vtk.vtkRenderer()
        caption = vtk.vtkTextActor()
        caption.SetPosition(14, 12)
        caption.GetTextProperty().SetFontSize(15)
        caption.GetTextProperty().BoldOn()
        caption.PickableOff()
        renderer.AddActor2D(caption)
        scene = cls(
            title,
            title if isinstance(source, Geometry) else str(source),
            name,
            renderer,
            caption,
            vtk.vtkTransform(),
        )
        scene.replace(obj, data)
        bounds = np.array(renderer.ComputeVisiblePropBounds()).reshape(3, 2)
        if isinstance(obj, SampledField):
            from ..conversion.grids import world
            from ..conversion.meshes import _HEX

            shift = 0.5 if obj.association == "cell" else 0.0
            points = world(obj.grid, _HEX * (np.array(obj.grid.dimensions) - 1) - shift)
            bounds = np.stack([points.min(0), points.max(0)], axis=1)
        elif isinstance(obj, SparseField):
            centers = obj.grid.centers
            bounds = np.stack(
                [
                    centers.min(0) - obj.grid.spacing / 2,
                    centers.max(0) + obj.grid.spacing / 2,
                ],
                axis=1,
            )
        # Only transform actors. A shared camera then tracks the same fraction
        # of each model even when files use different units or origins.
        diameter = np.linalg.norm(bounds[:, 1] - bounds[:, 0]) or 1.0
        scene.transform.Scale(*([1 / diameter] * 3))
        scene.transform.Translate(*(-bounds.mean(axis=1)))
        orient(renderer, "front" if bounds[2, 0] == bounds[2, 1] else "iso")
        if isinstance(obj, Field):
            # Use the entire field as the camera frame, even for a single slice.
            extent = (bounds[:, 1] - bounds[:, 0]) / (2 * diameter)
            renderer.ResetCamera(np.stack([-extent, extent], axis=1).ravel())
        return scene

    def replace(self, obj, data):
        items = tuple((actor(p), p.role, p.limits) for p in data.parts)
        for item, _, _ in items:
            item.SetUserTransform(self.transform)
        for item, _, _ in self.items:
            self.renderer.RemoveViewProp(item)
        for item, _, _ in items:
            self.renderer.AddViewProp(item)
        self.items = items
        self.modes = tuple(data.modes)
        self.representation = data.mode
        self.obj = obj if len(data.modes) > 1 else None
        self.level = data.level
        self.index = data.index
        self.points = sum(p.data.GetNumberOfPoints() for p in data.parts)
        self.cells = sum(p.data.GetNumberOfCells() for p in data.parts)
        self.family = obj.kind if isinstance(obj, Field) else obj.geotype
        self.limits = data.parts[0].limits
        self.surface = any(
            p.role in ("cells", "triangles", "patch", "boxes") for p in data.parts
        )
        if not self.surface:
            self.mode = 0
        elif (
            isinstance(obj, Grid) and self.cells < 30000
        ) or data.mode == "Control net":
            self.mode = 2 if data.mode == "Control net" else 1
        self.style()

    def style(self):
        for item, role, limits in self.items:
            style(item, role, limits, self.mode, self.opacity / 100, self.point_size)


def link_cameras(scenes, active, linked):
    """Detach into independent copies at the current pose when unlinking."""
    for scene in scenes:
        if scene is active:
            continue
        if linked:
            camera = active.renderer.GetActiveCamera()
        else:
            camera = vtk.vtkCamera()
            camera.DeepCopy(scene.renderer.GetActiveCamera())
        scene.renderer.SetActiveCamera(camera)
