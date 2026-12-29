"""Lattice coordinates, sparse occupancy and point voxelization."""

from math import prod

import numpy as np

from ..geometry import (
    GaussianSplat,
    OccupancyOctree,
    Octree,
    PointCloud,
    RectilinearGrid,
    SparseGrid,
    StructuredGrid,
    UniformGrid,
    VoxelGrid,
)
from .points import gaussian_centers


def check_size(size):
    if not np.isfinite(size) or size <= 0:
        raise ValueError("voxel_size must be positive and finite")


def check_count(shape, max_cells):
    count = prod(map(int, shape))
    if count > max_cells:
        raise ValueError(
            f"Requested {count} cells exceeds max_cells={max_cells}. Increase spacing or specify a larger max_cells."
        )
    return count


def voxelize_points(obj, *, voxel_size=0.01, origin=None):
    check_size(voxel_size)
    if isinstance(obj, GaussianSplat):
        obj = gaussian_centers(obj)
    xyz = obj.positions.astype(float, copy=False)
    if not len(xyz):
        raise ValueError("Voxelization needs nonempty finite points")
    corner = (
        xyz.min(axis=0) - voxel_size / 2
        if origin is None
        else np.asarray(origin, dtype=float)
    )
    if corner.shape != (3,) or not np.isfinite(corner).all():
        raise ValueError("Expected three finite origin coordinates")
    cells = np.floor((xyz - corner) / voxel_size)
    if (np.abs(cells) >= 2**63).any():
        raise OverflowError("Grid indices exceed int64 range")
    ids, inverse, counts = np.unique(
        cells.astype(np.int64), axis=0, return_inverse=True, return_counts=True
    )
    colors = None
    if obj.colors is not None:
        colors = np.zeros((len(ids), 3))
        np.add.at(colors, inverse.ravel(), obj.colors)
        colors /= counts[:, None]
    return VoxelGrid(ids, voxel_size, corner, colors)


def voxelize_surface(obj, *, voxel_size=0.01):
    from open3d import geometry

    from ..adapters import from_open3d, to_open3d

    check_size(voxel_size)
    if not len(obj.faces):
        raise ValueError("Voxelization needs a finite surface with faces")
    result = from_open3d(
        geometry.VoxelGrid.create_from_triangle_mesh(to_open3d(obj), voxel_size)
    )
    if "colors" not in obj.vertex_attributes:
        return VoxelGrid(result.indices, result.voxel_size, result.origin)
    return result


def as_sparse(grid):
    if isinstance(grid, SparseGrid):
        return grid
    return SparseGrid(grid.indices, np.full(3, grid.voxel_size), grid.origin)


def as_voxels(grid):
    if not np.all(grid.spacing == grid.spacing[0]):
        raise ValueError(
            "VoxelGrid requires isotropic spacing. Use SparseGrid instead."
        )
    return VoxelGrid(grid.indices, grid.spacing[0], grid.origin)


def sparse_points(grid):
    colors = getattr(grid, "colors", None)
    return PointCloud(grid.centers, {} if colors is None else {"colors": colors})


def voxel_tree(grid):
    if isinstance(grid, SparseGrid):
        grid = as_voxels(grid)
    if not len(grid.indices):
        raise ValueError("Cannot infer tree bounds from empty voxels")
    low = grid.indices.min(axis=0)
    span = max(int(b) - int(a) for a, b in zip(low, grid.indices.max(axis=0)))
    depth = span.bit_length()
    if depth > 62:
        raise ValueError("Voxel bounds exceed maximum tree depth")
    ids = grid.indices - low
    return Octree(
        np.column_stack((np.full(len(ids), depth), ids)),
        grid.origin + low * grid.voxel_size,
        grid.voxel_size * (1 << depth),
    )


def point_tree(obj, *, voxel_size=0.01, origin=None):
    return voxel_tree(voxelize_points(obj, voxel_size=voxel_size, origin=origin))


def tree_voxels(tree, *, max_cells=1_000_000, depth=None, threshold=None):
    from operator import index

    if isinstance(tree, OccupancyOctree):
        tree = occupied_tree(tree, threshold=0.0 if threshold is None else threshold)
    elif threshold is not None:
        raise ValueError("threshold requires OccupancyOctree")
    if not len(tree.leaves) and depth is None:
        raise ValueError("Cannot infer voxel size from an empty octree")
    finest = int(tree.leaves[:, 0].max(initial=0))
    depth = finest if depth is None else index(depth)
    if not finest <= depth <= 62:
        raise ValueError("depth must cover the finest leaf and be at most 62")
    levels, counts = np.unique(tree.leaves[:, 0], return_counts=True)
    count = sum(int(n) * 8 ** (depth - int(level)) for level, n in zip(levels, counts))
    check_count((count,), max_cells)
    ids = np.empty((count, 3), dtype=np.int64)
    start = 0
    for level, n in zip(levels, counts):
        side = 1 << (depth - int(level))
        stop = start + int(n) * side**3
        bases = tree.leaves[tree.leaves[:, 0] == level, 1:] * side
        ids[start:stop] = (bases[:, None, :] + lattice((side,) * 3)).reshape(-1, 3)
        start = stop
    return VoxelGrid(ids, tree.size / (1 << depth), tree.origin)


def rectilinear(grid):
    if not np.array_equal(grid.direction, np.diag(np.diag(grid.direction))):
        raise ValueError("Use StructuredGrid for a rotated lattice")
    shift = 0.5 if grid.association == "point" else 0.0
    axes = tuple(
        grid.origin[i] + (np.arange(n) + shift) * grid.spacing[i] * grid.direction[i, i]
        for i, n in enumerate(grid.dimensions)
    )
    return RectilinearGrid(
        axes,
        **_attributes(grid),
    )


def tree_points(grid):
    depth = grid.leaves[:, 0]
    if isinstance(grid, OccupancyOctree):
        size = grid.resolution * 2**16
        origin = -size / 2
    else:
        size = grid.size
        origin = grid.origin
    widths = np.ldexp(size, -depth)
    centers = origin + (grid.leaves[:, 1:] + 0.5) * widths[:, None]
    if centers.shape[1] == 2:
        centers = np.column_stack((centers, np.zeros(len(centers))))
    attrs = {"depth": depth, "size": widths}
    if isinstance(grid, OccupancyOctree):
        attrs["log_odds"] = grid.log_odds
    return PointCloud(centers, attrs)


def adaptive_points(grid):
    from ..adapters import to_vtk

    native = to_vtk(grid)
    rows = []
    points = []

    def visit(cursor, node):
        if grid.mask[node]:
            return
        if grid.children[node, 0] < 0:
            point = [0.0, 0.0, 0.0]
            cursor.GetPoint(point)
            rows.append(node)
            points.append(point)
            return
        for i, child in enumerate(grid.children[node]):
            cursor.ToChild(i)
            visit(cursor, child)
            cursor.ToParent()

    for root, node in grid.roots:
        visit(native.NewNonOrientedGeometryCursor(int(root), False), node)
    return PointCloud(
        np.asarray(points).reshape(-1, 3),
        {k: v[rows] for k, v in grid.cell_attributes.items()},
    )


def lattice(shape):
    # The grid attribute arrays follow VTK's x-fastest order.
    return np.indices(shape).reshape(3, -1, order="F").T


def world(grid, indices, *, relative_to=0):
    return (grid.origin - relative_to) + (
        (indices + 0.5) * grid.spacing
    ) @ grid.direction.T


def grid_points(grid, *, max_cells=10_000_000):
    if isinstance(grid, UniformGrid):
        check_count(grid.shape, max_cells)
        attrs = (
            grid.cell_attributes
            if grid.association == "cell"
            else grid.point_attributes
        )
        return PointCloud(world(grid, lattice(grid.shape)), attrs)
    check_count(grid.dimensions, max_cells)
    if isinstance(grid, StructuredGrid):
        points = grid.points.reshape(-1, 3, order="F")
    elif isinstance(grid, RectilinearGrid):
        points = np.stack(np.meshgrid(*grid.axes, indexing="ij"), axis=-1).reshape(
            -1, 3, order="F"
        )
    return PointCloud(points, grid.point_attributes)


def structured(grid, *, max_cells=10_000_000):
    dims = grid.dimensions
    check_count(dims, max_cells)
    if isinstance(grid, UniformGrid):
        shift = 0.5 if grid.association == "point" else 0.0
        points = (
            grid.origin + ((lattice(dims) + shift) * grid.spacing) @ grid.direction.T
        )
    else:
        points = grid_points(grid, max_cells=max_cells).positions
    return StructuredGrid(
        points.reshape((*dims, 3), order="F"),
        **_attributes(grid),
    )


def _attributes(grid):
    return {
        "point_attributes": grid.point_attributes,
        "cell_attributes": grid.cell_attributes,
        "field_data": grid.field_data,
    }


def _matches(actual, expected, atol):
    if atol < 0 or not np.isfinite(atol):
        raise ValueError("Expected finite nonnegative atol")
    # Compare differences, not absolute world coordinates.
    return np.allclose(actual, expected, rtol=0, atol=atol)


def separable(grid, *, atol=1e-8):
    p = grid.points
    axes = (p[:, 0, 0, 0], p[0, :, 0, 1], p[0, 0, :, 2])
    for i, axis in enumerate(axes):
        shape = [1, 1, 1]
        shape[i] = -1
        if not _matches(p[..., i], axis.reshape(shape), atol):
            raise ValueError("Structured coordinates are not axis-separable")
    return RectilinearGrid(axes, **_attributes(grid))


def uniform(grid, *, association="cell", atol=1e-8):
    dims = np.array(grid.dimensions)
    if min(dims) < 2:
        raise ValueError("Need two nodes per axis to infer a 3D lattice")
    if isinstance(grid, RectilinearGrid):
        first = np.array([a[0] for a in grid.axes], float)
        if not all(
            _matches(np.diff(a.astype(float)), float(a[1]) - float(a[0]), atol)
            for a in grid.axes
        ):
            raise ValueError("Expected uniformly spaced axes")
        basis = np.diag([float(a[1]) - float(a[0]) for a in grid.axes])
    else:
        p = grid.points.astype(float, copy=False)
        first = p[0, 0, 0]
        basis = np.column_stack(
            [p[1, 0, 0] - first, p[0, 1, 0] - first, p[0, 0, 1] - first]
        )
        for axis in range(3):
            if not _matches(np.diff(p, axis=axis), basis[:, axis], atol):
                raise ValueError("Expected an affine structured grid")
    spacing = np.linalg.norm(basis, axis=0)
    if np.any(spacing == 0):
        raise ValueError("Zero lattice spacing")
    point = association == "point"
    return UniformGrid(
        tuple(dims if point else dims - 1),
        spacing,
        first - basis.sum(axis=1) / 2 if point else first,
        basis / spacing,
        association,
        **_attributes(grid),
    )


def occupied_tree(grid, *, threshold=0.0):
    """Select known leaves by log odds, keeping the OctoMap root frame."""
    if not np.isfinite(threshold):
        raise ValueError("Expected a finite log-odds threshold")
    size = grid.resolution * 2**16
    return Octree(grid.leaves[grid.log_odds >= threshold], np.full(3, -size / 2), size)


def adaptive(tree):
    from ..adapters._vtk_trees import _from_forest, to_htg

    return _from_forest(to_htg(tree))
