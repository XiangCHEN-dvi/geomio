"""Conversions of dense and sparse samples, distance queries and isosurfaces."""

from dataclasses import replace

import numpy as np

from ..geometry import (
    PointCloud,
    SampledField,
    SparseField,
    SparseGrid,
    TriangleMesh,
    UniformGrid,
)
from .grids import (
    as_sparse,
    as_voxels,
    check_count,
    check_size,
    lattice,
    voxelize_points,
    world,
)


def occupancy(grid):
    return SparseField(
        as_sparse(grid),
        np.ones(len(grid.indices), dtype=np.int32),
        name="occupancy",
        kind="occupancy",
    )


def dense(field, *, max_cells=16_000_000, kind=None):
    ids = field.grid.indices
    if not len(ids):
        raise ValueError("Cannot infer a dense extent from an empty grid")
    low = ids.min(axis=0)
    shape = tuple(int(b) - int(a) + 1 for a, b in zip(low, ids.max(axis=0)))
    check_count(shape, max_cells)
    samples = np.full(
        (*shape, *field.values.shape[1:]), field.background, dtype=field.values.dtype
    )
    samples[tuple((ids - low).T)] = field.values
    grid = UniformGrid(
        shape,
        field.grid.spacing,
        field.grid.origin + low * field.grid.spacing,
        association=field.association,
    )
    return SampledField(
        grid,
        samples,
        field.kind if kind is None else kind,
        field.name,
        metadata=field.metadata,
    )


def dense_occupancy(grid, *, max_cells=16_000_000):
    return dense(occupancy(grid), max_cells=max_cells)


def sparse_point_occupancy(obj, *, voxel_size=0.01, origin=None):
    return occupancy(voxelize_points(obj, voxel_size=voxel_size, origin=origin))


def point_occupancy(obj, *, voxel_size=0.01, origin=None, max_cells=16_000_000):
    return dense_occupancy(
        voxelize_points(obj, voxel_size=voxel_size, origin=origin), max_cells=max_cells
    )


def uniform_attribute(grid, *, name=None, kind=None):
    attrs = (
        grid.cell_attributes if grid.association == "cell" else grid.point_attributes
    )
    if name is None and len(attrs) == 1:
        name = next(iter(attrs))
    if name not in attrs:
        raise ValueError(f"Select an attribute with name=... Available: {list(attrs)}")
    a = attrs[name]
    values = a.reshape((*grid.shape, *a.shape[1:]), order="F")
    return SampledField(grid, values, kind, name)


def sample_points(field, *, max_cells=10_000_000):
    if isinstance(field, SparseField):
        check_count((len(field.grid.indices),), max_cells)
        xyz = field.grid.centers
        values = field.values
    else:
        check_count(field.grid.shape, max_cells)
        xyz = world(field.grid, lattice(field.grid.shape))
        values = field.values.reshape((-1, *field.values.shape[3:]), order="F")
    return PointCloud(xyz, {"values": values}, {"name": field.name})


def _aligned(grid):
    if not np.array_equal(grid.direction, np.eye(3)):
        raise ValueError(
            "Sparse grids require axis-aligned samples. Use PointCloud to retain world positions."
        )


def sparse(field, *, background=0, active_only=False):
    _aligned(field.grid)
    mask = np.ones(field.grid.shape, dtype=bool)
    if active_only:
        mask = field.values != background
        if mask.ndim == 4:
            mask = mask.any(axis=-1)
    grid = SparseGrid(
        np.argwhere(mask), field.grid.spacing, field.grid.origin, field.association
    )
    return SparseField(
        grid,
        field.values[mask],
        background,
        field.name,
        kind=field.kind,
        metadata=field.metadata,
    )


def _mask(field, threshold):
    if threshold is not None and not np.isfinite(threshold):
        raise ValueError("threshold must be finite")
    if field.kind == "vector":
        raise ValueError("Occupancy requires scalar samples")
    if field.kind in ("sdf", "tsdf", "udf"):
        return field.values <= (0 if threshold is None else threshold)
    if threshold is None:
        return field.values >= 0.5 if field.kind == "occupancy" else field.values > 0
    return field.values >= threshold


def _distance(field, threshold):
    import SimpleITK as sitk

    grid = field.grid
    if not np.allclose(grid.direction.T @ grid.direction, np.eye(3)):
        raise ValueError("Distance transform requires orthonormal directions")
    mask = _mask(field, threshold)
    if not mask.any():
        raise ValueError("Cannot compute distance to empty occupancy")
    # ITK uses z,y,x array order. Outside the sampled domain is empty.
    image = sitk.GetImageFromArray(np.pad(mask.T, 1).astype(np.uint8))
    image.SetSpacing(grid.spacing)
    result = sitk.SignedMaurerDistanceMap(
        image, insideIsPositive=False, squaredDistance=False, useImageSpacing=True
    )
    return sitk.GetArrayFromImage(result)[1:-1, 1:-1, 1:-1].T


def change_kind(field, *, kind, threshold=None, truncation=None):
    source = field.kind
    distance = kind in ("sdf", "udf", "tsdf")
    transform = distance and source in ("occupancy", "density", "scalar")
    if threshold is not None and kind != "occupancy" and not transform:
        raise ValueError("threshold requires occupancy or a distance transform")
    if truncation is not None and kind != "tsdf":
        raise ValueError("truncation is only for tsdf")
    if kind == "occupancy":
        values = _mask(field, threshold)
    elif source == kind and truncation is None:
        return field
    elif transform or (distance and source in ("sdf", "tsdf") and kind != "sdf"):
        if source in ("density", "scalar") and threshold is None:
            raise ValueError("Provide threshold for a scalar distance transform")
        if kind == "tsdf" and (
            truncation is None or not np.isfinite(truncation) or truncation <= 0
        ):
            raise ValueError("Expected a positive finite truncation distance")
        values = (
            _distance(field, threshold)
            if transform
            else field.values.astype(float, copy=False)
        )
        if kind == "udf":
            values = np.abs(values)
        elif kind == "tsdf":
            values = np.clip(values, -float(truncation), float(truncation))
    else:
        raise NotImplementedError(f"Unsupported field conversion: {source} -> {kind}")
    return replace(field, values=values, kind=kind)


def field_grid(field, *, name=None):
    grid = field.grid
    key = name or field.name or field.kind
    attr = grid.association + "_attributes"
    attrs = getattr(grid, attr)
    values = field.values.reshape((-1, *field.values.shape[3:]), order="F")
    if key in attrs:
        if np.array_equal(attrs[key], values, equal_nan=True):
            return grid
        raise ValueError(f"Grid already has a different attribute {key}")
    return replace(grid, **{attr: {**attrs, key: values}})


def uniform_sparse(grid, *, name=None, threshold=None, max_cells=16_000_000):
    check_count(grid.shape, max_cells)
    attrs = (
        grid.cell_attributes if grid.association == "cell" else grid.point_attributes
    )
    if name is not None or attrs:
        return occupied_grid(uniform_attribute(grid, name=name), threshold=threshold)
    if threshold is not None:
        raise ValueError("threshold needs a grid attribute")
    _aligned(grid)
    return SparseGrid(lattice(grid.shape), grid.spacing, grid.origin, grid.association)


def occupied_grid(field, *, threshold=None):
    _aligned(field.grid)
    return SparseGrid(
        np.argwhere(_mask(field, threshold)),
        field.grid.spacing,
        field.grid.origin,
        field.association,
    )


def occupied_voxels(field, *, threshold=None):
    return as_voxels(occupied_grid(field, threshold=threshold))


def distance_field(
    mesh, *, voxel_size=0.01, grid=None, kind="sdf", max_cells=16_000_000
):
    import open3d as o3d

    from ..utils.watertight import check_surface, native_surface

    if kind not in ("sdf", "udf", "occupancy"):
        raise ValueError("Mesh queries support sdf, udf or occupancy")
    if not len(mesh.faces):
        raise ValueError("Expected a nonempty mesh")
    if grid is None:
        check_size(voxel_size)
        xyz = mesh.vertices.astype(float, copy=False)
        shape = tuple(int(np.ceil(x / voxel_size)) + 2 for x in np.ptp(xyz, axis=0))
        check_count(shape, max_cells)
        grid = UniformGrid(shape, (voxel_size,) * 3, xyz.min(axis=0) - voxel_size)
    if not isinstance(grid, UniformGrid):
        raise TypeError("Expected a UniformGrid")
    count = check_count(grid.shape, max_cells)
    native = native_surface(mesh)
    if kind != "udf" and not check_surface(native):
        raise ValueError(
            "Signed distance and occupancy require a watertight mesh. Use kind='udf' for open surfaces."
        )
    # Raycasting uses float32. Rebase both operands before narrowing coordinates.
    offset = np.asarray(native.vertices).min(axis=0)
    native.translate(-offset)
    scene = o3d.t.geometry.RaycastingScene()
    scene.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(native))
    query = {
        "sdf": scene.compute_signed_distance,
        "udf": scene.compute_distance,
        "occupancy": scene.compute_occupancy,
    }[kind]
    values = np.empty(count, dtype=np.float32)
    for start in range(0, count, 262144):
        stop = min(start + 262144, count)
        ids = np.column_stack(np.unravel_index(np.arange(start, stop), grid.shape))
        points = world(grid, ids, relative_to=offset).astype(np.float32)
        values[start:stop] = query(o3d.core.Tensor(points)).numpy()
    return SampledField(grid, values.reshape(grid.shape), kind)


def isosurface(field, *, level=None):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, vtk_to_numpy

    if field.kind == "vector":
        raise ValueError("Isosurfaces require scalar samples")
    grid = field.grid
    inside_low = field.kind in ("sdf", "tsdf", "udf")
    if level is None:
        level = 0.5 if field.kind == "occupancy" else 0.0
    # Preserve small differences on top of a large scalar offset.
    data = field.values.astype(np.float64, copy=False)
    pad = field.kind == "occupancy"
    if pad:
        data = np.pad(data, 1)
    if min(data.shape) < 2 or not np.isfinite(data).all() or not np.isfinite(level):
        raise ValueError("Expected a finite level and a finite 3D sample lattice")
    # Extract in index coordinates so arbitrary grid directions are applied exactly once.
    image = vtk.vtkImageData()
    image.SetDimensions(*data.shape)
    image.GetPointData().SetScalars(numpy_to_vtk(data.ravel(order="F"), deep=True))
    contour = vtk.vtkFlyingEdges3D()
    contour.SetInputData(image)
    contour.SetValue(0, level)
    contour.ComputeNormalsOff()
    contour.Update()
    poly = contour.GetOutput()
    if not poly.GetNumberOfPolys():
        raise ValueError("No isosurface at the requested level")
    xyz = world(grid, vtk_to_numpy(poly.GetPoints().GetData()).astype(float) - int(pad))
    faces = vtk_to_numpy(poly.GetPolys().GetConnectivityArray()).reshape(-1, 3)
    if inside_low != (np.linalg.det(grid.direction) < 0):
        faces = faces[:, ::-1]
    return TriangleMesh(xyz, faces)


def sparse_surface(field, *, level, max_cells=16_000_000):
    if field.values.ndim != 1:
        raise ValueError("Isosurfaces require scalar samples")
    samples = dense(field, max_cells=max_cells)
    check_count(np.add(samples.grid.shape, 2), max_cells)
    values = np.pad(samples.values, 1, constant_values=field.background)
    spacing = samples.grid.spacing
    grid = UniformGrid(values.shape, spacing, samples.grid.origin - spacing)
    # The side containing the background is the exterior.
    kind = "sdf" if field.background > level else "scalar"
    return isosurface(SampledField(grid, values, kind), level=level)
