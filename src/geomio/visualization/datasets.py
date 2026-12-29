"""Native VTK data for the viewer. Keep connectivity and attribute association."""

from dataclasses import dataclass

import numpy as np
import vtk

from ..adapters import to_vtk
from ..adapters._vtk_arrays import as_vtk
from ..adapters._vtk_cells import unstructured
from ..conversion import convert
from ..conversion.meshes import _HEX
from ..geometry import (
    AdaptiveGrid,
    CellBlock,
    LineMesh,
    Octree,
    PointCloud,
    Quadtree,
    UnstructuredMesh,
    VolumeMesh,
    VoxelGrid,
)

MAX_SHARED_VOXELS = 250_000


@dataclass
class Layer:
    data: vtk.vtkDataSet
    role: str = "cells"
    limits: tuple[float, float] | None = None


def colors(attrs, rgb):
    if rgb is not None and rgb.shape == (len(rgb), 3):
        array = as_vtk(np.rint(np.clip(rgb, 0, 1) * 255).astype("u1"))
        array.SetName("RGB")
        attrs.SetScalars(array)


def scalars(layer, values, *, cells=False, limits=None):
    attrs = layer.data.GetCellData() if cells else layer.data.GetPointData()
    array = as_vtk(np.asarray(values, dtype=float))
    array.SetName("values")
    attrs.SetScalars(array)
    layer.limits = limits or array.GetRange()
    return layer


def primitives(obj):
    cloud = isinstance(obj, PointCloud)
    attrs = obj.attributes if cloud else obj.vertex_attributes
    xyz = obj.positions if cloud else obj.vertices
    # Unrelated attributes (e.g. tensors) need not fit VTK scalar columns.
    data = to_vtk(PointCloud(xyz) if cloud else type(obj)(xyz, obj.cells))
    colors(data.GetPointData(), attrs.get("colors"))
    if not cloud:
        colors(data.GetCellData(), obj.cell_attributes.get("colors"))
    return Layer(
        data,
        "points" if cloud else "lines" if isinstance(obj, LineMesh) else "triangles",
    )


def cells(obj):
    if isinstance(obj, VolumeMesh):
        obj = convert(obj, UnstructuredMesh)
    if isinstance(obj, UnstructuredMesh):
        data = unstructured(obj, obj.blocks)
        for attrs in (data.GetPointData(), data.GetCellData()):
            rgb = attrs.GetArray("colors")
            if rgb is not None and rgb.GetNumberOfComponents() == 3:
                from vtk.util.numpy_support import vtk_to_numpy

                colors(attrs, vtk_to_numpy(rgb))
        return Layer(data)
    if isinstance(obj, AdaptiveGrid):
        op = vtk.vtkHyperTreeGridToUnstructuredGrid()
        op.SetInputData(to_vtk(obj))
        op.AddOriginalIdsOff()
        op.Update()
        return Layer(op.GetOutput())
    if isinstance(obj, (Octree, Quadtree)):
        # Preserve leaves, including hanging nodes. Do not fill the finest lattice.
        dim = obj.dimension
        widths = np.ldexp(obj.size, -obj.leaves[:, 0])
        offsets = _HEX[: 2**dim, :dim]
        corners = (
            obj.origin + (obj.leaves[:, None, 1:] + offsets) * widths[:, None, None]
        )
        xyz, ids = np.unique(corners.reshape(-1, dim), axis=0, return_inverse=True)
        block = CellBlock(
            "quad" if dim == 2 else "hexahedron", ids.reshape(-1, len(offsets))
        )
        return cells(UnstructuredMesh(xyz, [block]))
    return Layer(to_vtk(obj))


def voxels(grid):
    if len(grid.indices) <= MAX_SHARED_VOXELS:
        return cells(convert(grid, VolumeMesh))
    # Instancing keeps memory proportional to occupied sites for large grids.
    layer = primitives(convert(grid, PointCloud))
    layer.role = "boxes"
    spacing = (
        np.repeat(grid.voxel_size, 3) if isinstance(grid, VoxelGrid) else grid.spacing
    )
    layer.data.GetPointData().AddArray(
        named(np.broadcast_to(spacing, (len(grid.indices), 3)), "scale")
    )
    return layer


def named(values, name):
    array = as_vtk(values)
    array.SetName(name)
    return array


def gaussians(obj):
    cloud = convert(obj, PointCloud)
    layer = primitives(cloud)
    layer.role = "ellipsoids"
    attrs = layer.data.GetPointData()
    attrs.AddArray(named(obj.scales.astype(float), "scale"))
    attrs.AddArray(named(obj.rotations.astype(float), "rotation"))
    rgba = np.column_stack((cloud.colors, obj.opacity))
    attrs.SetScalars(named(np.rint(255 * rgba).astype("u1"), "RGBA"))
    return layer


def all_edges(layer):
    op = vtk.vtkExtractEdges()
    op.SetInputData(layer.data)
    op.UseAllPointsOn()
    op.Update()
    return Layer(op.GetOutput(), "lines")
