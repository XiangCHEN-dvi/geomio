"""Prepare native VTK datasets without changing the source geometry."""

from dataclasses import dataclass

import numpy as np

from ..conversion import convert
from ..conversion.cad import nurbs_points
from ..geometry import (
    NURBS,
    AdaptiveGrid,
    BRep,
    Drawing,
    Field,
    GaussianSplat,
    Grid,
    LineMesh,
    OccupancyOctree,
    Octree,
    PointCloud,
    Quadtree,
    RhinoModel,
    SparseGrid,
    StructuredGrid,
    TriangleMesh,
    UnstructuredMesh,
    VolumeMesh,
    VoxelGrid,
)
from . import fields
from .datasets import (
    MAX_SHARED_VOXELS,
    Layer,
    all_edges,
    cells,
    gaussians,
    primitives,
    voxels,
)


@dataclass
class Preview:
    parts: list[Layer]
    modes: list[str]
    mode: str
    level: float | None = None
    index: int | None = None


def representations(obj):
    if isinstance(obj, Field):
        return fields.choices(obj)
    if isinstance(obj, GaussianSplat):
        return ["Ellipsoids", "Centers"]
    if isinstance(obj, (VoxelGrid, SparseGrid)):
        modes = ["Voxels", "Centers"]
        if getattr(obj, "association", "cell") == "point":
            modes.reverse()
        if len(obj.indices) <= MAX_SHARED_VOXELS:
            modes.append("All edges")
        return modes
    if isinstance(obj, OccupancyOctree):
        return (
            ["Occupied leaves", "All leaves", "Centers"]
            if np.any(obj.log_odds >= 0)
            else ["All leaves", "Centers"]
        )
    if isinstance(obj, (Octree, Quadtree, AdaptiveGrid)):
        return ["Leaves", "All edges", "Centers"]
    if isinstance(obj, UnstructuredMesh):
        from ..adapters._vtk_cells import supported

        if not any(len(b.indices) for b in obj.blocks) or any(
            not supported(b) for b in obj.blocks
        ):
            return ["Nodes"]
    if isinstance(obj, (Grid, VolumeMesh, UnstructuredMesh)):
        return ["Cells", "All edges", "Nodes"]
    if isinstance(obj, NURBS):
        return ["Curve" if len(obj.degrees) == 1 else "Surface", "Control net"]
    if isinstance(obj, BRep):
        return ["BRep", "Topology edges"]
    if isinstance(obj, (TriangleMesh, LineMesh)):
        return ["Surface" if isinstance(obj, TriangleMesh) else "Lines", "Vertices"]
    if isinstance(obj, (PointCloud, Drawing, RhinoModel)):
        return [type(obj).__name__]
    raise TypeError(f"Unsupported geometry: {type(obj).__name__}")


def _drawing(obj):
    from ezdxf.disassemble import recursive_decompose, to_primitives

    from ..io.formats.dxf import drawing_document

    entities = recursive_decompose(drawing_document(obj).modelspace())
    coordinates, segments, points = [], [], []
    for primitive in to_primitives(entities):
        if primitive.path is not None:
            for path in primitive.path.sub_paths():
                vertices = list(path.flattening(distance=0.01))
                start = len(coordinates)
                coordinates.extend(vertices)
                segments.extend((i, i + 1) for i in range(start, len(coordinates) - 1))
        else:
            points.extend(primitive.vertices())
    parts = []
    if segments:
        parts.append(LineMesh(np.array(coordinates), segments))
    if points:
        parts.append(PointCloud(np.array(points)))
    return [primitives(p) for p in parts]


def _brep(obj, mode):
    import cadquery as cq

    surfaces = []
    edges = []
    if isinstance(obj.model, cq.Workplane):
        if mode == "BRep" and obj.workplane().faces().size():
            surfaces.append(primitives(convert(obj, TriangleMesh)))
        if obj.workplane().edges().size():
            edges.append(primitives(convert(obj, LineMesh)))
    else:
        import rhino3dm as r

        from ..io.formats.rhino import _read_geometry

        if mode == "BRep":
            meshes = [f.GetMesh(r.MeshType.Render) for f in obj.model.Faces]
            if meshes and all(mesh is not None for mesh in meshes):
                surfaces = [primitives(_read_geometry(m)) for m in meshes]
        edges = [
            primitives(convert(_read_geometry(e), LineMesh)) for e in obj.model.Edges
        ]
    for layer in surfaces:
        layer.role = "patch"
    if surfaces:
        for layer in edges:
            layer.role = "topology"
    return surfaces + edges


def _nurbs(obj, mode):
    curve = len(obj.degrees) == 1
    if mode == "Control net":
        points = obj.control_points
        if curve:
            ids = np.arange(len(points))
            return primitives(LineMesh(points, np.column_stack((ids[:-1], ids[1:]))))
    elif curve:
        return primitives(convert(obj, LineMesh))
    else:
        points = nurbs_points(obj, resolution=32).positions.reshape(32, 32, 3)
    return cells(StructuredGrid(points[:, :, None, :]))


def _layers(obj, mode):
    if mode == "Vertices" and isinstance(obj, TriangleMesh):
        return [primitives(convert(obj, PointCloud, method="vertices"))]
    if mode in ("Vertices", "Centers"):
        return [primitives(convert(obj, PointCloud))]
    if isinstance(obj, (PointCloud, LineMesh, TriangleMesh)):
        return [primitives(obj)]
    if isinstance(obj, GaussianSplat):
        return [gaussians(obj)]
    if isinstance(obj, RhinoModel):
        return [p for item in obj.objects for p in preview(item).parts]
    if isinstance(obj, BRep):
        return _brep(obj, mode)
    if isinstance(obj, Drawing):
        return _drawing(obj)
    if isinstance(obj, NURBS):
        return [_nurbs(obj, mode)]
    if isinstance(obj, OccupancyOctree):
        occupied = convert(obj, Octree)
        tree = (
            occupied
            if mode == "Occupied leaves"
            else Octree(obj.leaves, occupied.origin, occupied.size)
        )
        return [cells(tree)]
    if isinstance(obj, (VoxelGrid, SparseGrid)):
        layer = voxels(obj)
        return [all_edges(layer) if mode == "All edges" else layer]
    if mode == "Nodes" and isinstance(obj, (VolumeMesh, UnstructuredMesh)):
        return [primitives(convert(obj, PointCloud))]
    layer = cells(obj)
    if mode == "Nodes":
        import vtk

        op = vtk.vtkMaskPoints()
        op.SetOnRatio(1)
        op.SetMaximumNumberOfPoints(layer.data.GetNumberOfPoints())
        op.GenerateVerticesOn()
        op.SingleVertexPerCellOn()
        op.SetInputData(layer.data)
        op.Update()
        return [Layer(op.GetOutput(), "points")]
    return [all_edges(layer) if mode == "All edges" else layer]


def preview(obj, mode=None, *, level=None, index=None):
    modes = representations(obj)
    mode = mode or modes[0]
    if mode not in modes:
        raise ValueError(f"Unsupported representation: {mode}")
    if isinstance(obj, Field):
        layer, level, index = fields.field_layer(obj, mode, level, index)
        parts = [layer]
    else:
        parts = _layers(obj, mode)
    if not parts or not any(p.data.GetNumberOfPoints() for p in parts):
        raise ValueError("No geometry to display")
    return Preview(parts, modes, mode, level, index)
