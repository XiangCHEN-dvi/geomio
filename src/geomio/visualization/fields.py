"""Slice sample lattices in index space and render in world coordinates."""

import numpy as np

from ..conversion import convert
from ..conversion.grids import lattice, world
from ..geometry import (
    PointCloud,
    SampledField,
    SparseField,
    StructuredGrid,
    TriangleMesh,
)
from .datasets import Layer, cells, named, primitives, scalars, voxels


def choices(field):
    modes = []
    if isinstance(field, SampledField):
        axes = sorted(range(3), key=lambda i: field.grid.shape[i])
        modes.extend(
            "Slice " + "XYZ"[i]
            for i in axes
            if min(np.delete(field.grid.dimensions, i)) > 1
        )
    elif field.association == "cell":
        modes.append("Active cells")
    else:
        modes.append("Samples")
    if field.kind == "vector":
        modes.insert(0, "Vectors")
    else:
        if isinstance(field, SampledField) and min(field.grid.shape) > 1:
            modes.append("Volume")
        if (
            isinstance(field, SparseField)
            or min(field.grid.shape) > 1
            or field.kind == "occupancy"
        ):
            modes.append("Isosurface")
    return modes if "Samples" in modes else modes + ["Samples"]


def value_range(field):
    values = field.values
    if field.kind == "vector":
        values = np.linalg.norm(values.astype(float), axis=-1)
    if not np.isfinite(values).all():
        values = values[np.isfinite(values)]
    if not values.size:
        raise ValueError("No finite field samples")
    low, high = float(values.min()), float(values.max())
    if isinstance(field, SparseField) and field.kind != "vector":
        low, high = min(low, field.background), max(high, field.background)
    return low, high


def _slice(field, axis, index, limits):
    grid = field.grid
    shape = list(grid.dimensions)
    shape[axis] = 1
    ijk = lattice(shape).astype(float)
    if field.association == "cell":
        ijk -= 0.5
    ijk[:, axis] = index
    points = world(grid, ijk).reshape((*shape, 3), order="F")
    layer = cells(StructuredGrid(points))
    values = np.take(field.values, index, axis=axis)
    if field.kind == "vector":
        values = np.linalg.norm(values.astype(float), axis=-1)
    return scalars(
        layer, values.ravel(order="F"), cells=field.association == "cell", limits=limits
    )


def _samples(field, arrows, limits):
    maximum = 30000 if arrows else 500000
    grid = field.grid
    if isinstance(field, SampledField):
        count = int(np.prod(grid.shape))
        step = max(1, (count + maximum - 1) // maximum)
        ids = np.arange(0, count, step)
        ijk = np.column_stack(np.unravel_index(ids, grid.shape))
        xyz = world(grid, ijk)
        values = field.values[tuple(ijk.T)]
    else:
        step = max(1, (len(grid.indices) + maximum - 1) // maximum)
        xyz = grid.origin + (grid.indices[::step] + 0.5) * grid.spacing
        values = field.values[::step]
    magnitude = (
        np.linalg.norm(values.astype(float), axis=-1)
        if field.kind == "vector"
        else values
    )
    valid = np.isfinite(magnitude)
    layer = primitives(PointCloud(xyz[valid]))
    if arrows and limits[1] > 0:
        layer.role = "arrows"
        vectors = values[valid].astype(float)
        length = min(grid.spacing) * step ** (1 / 3)
        layer.data.GetPointData().AddArray(
            named(vectors * length / limits[1], "direction")
        )
    return scalars(layer, magnitude[valid], limits=limits)


def field_layer(field, mode, level, index):
    limits = value_range(field)
    if mode.startswith("Slice "):
        axis = "XYZ".index(mode[-1])
        size = field.grid.shape[axis]
        index = size // 2 if index is None else index
        if not 0 <= index < size:
            raise ValueError("Slice outside grid")
        return _slice(field, axis, index, limits), None, index
    if mode == "Isosurface":
        if level is None:
            if field.kind == "occupancy":
                level = 0.5
            elif field.kind in ("sdf", "tsdf"):
                level = 0.0
            else:
                level = sum(limits) / 2
        layer = primitives(convert(field, TriangleMesh, level=level))
        layer.role = "iso"
        return layer, level, None
    if mode == "Volume":
        # Render the samples at their physical positions, including cell centers.
        from ..adapters import to_vtk
        from ..geometry import UniformGrid

        grid = field.grid
        image = to_vtk(
            UniformGrid(grid.shape, grid.spacing, grid.origin, grid.direction, "point")
        )
        image.GetPointData().SetScalars(
            named(field.values.astype("f4").ravel(order="F"), "values")
        )
        role = "distance_volume" if field.kind in ("sdf", "tsdf", "udf") else "volume"
        return Layer(image, role, limits), None, None
    if mode == "Active cells":
        layer = voxels(field.grid)
        values = field.values
        if field.kind == "vector":
            values = np.linalg.norm(values.astype(float), axis=1)
        return (
            scalars(layer, values, cells=layer.role == "cells", limits=limits),
            None,
            None,
        )
    return _samples(field, mode == "Vectors", limits), None, None
