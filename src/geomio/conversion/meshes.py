"""Connectivity operations for linear cells."""

import numpy as np

from ..geometry import (
    CellBlock,
    LineMesh,
    Quadtree,
    SparseGrid,
    StructuredGrid,
    TriangleMesh,
    UnstructuredMesh,
    VolumeMesh,
    VoxelGrid,
)
from .grids import check_count, lattice, structured

_HEX = np.array(
    [
        [0, 0, 0],
        [1, 0, 0],
        [1, 1, 0],
        [0, 1, 0],
        [0, 0, 1],
        [1, 0, 1],
        [1, 1, 1],
        [0, 1, 1],
    ]
)
_FACES = {
    4: np.array([[0, 1, 2], [0, 3, 1], [0, 2, 3], [1, 3, 2]]),
    8: np.array(
        [
            [0, 1, 2, 3],
            [4, 5, 6, 7],
            [0, 1, 5, 4],
            [1, 2, 6, 5],
            [2, 3, 7, 6],
            [3, 0, 4, 7],
        ]
    ),
}


def _edges(vertices, cells, pattern, attrs=None):
    pairs = cells[:, pattern].reshape(-1, 2)
    return LineMesh(vertices, np.unique(np.sort(pairs, axis=1), axis=0), attrs or {})


def edges(mesh):
    width = mesh.cells.shape[1]
    if width == 3:
        pattern = [[0, 1], [1, 2], [2, 0]]
    else:
        faces = _FACES[width]
        pairs = np.stack([faces, np.roll(faces, 1, axis=1)], axis=-1).reshape(-1, 2)
        pattern = np.unique(np.sort(pairs, axis=1), axis=0)
    return _edges(mesh.vertices, mesh.cells, pattern, mesh.vertex_attributes)


def grid_edges(grid, *, max_cells=1_000_000):
    return edges(volume(grid, max_cells=max_cells))


def tree_edges(tree, *, max_cells=1_000_000):
    check_count((len(tree.leaves),), max_cells)
    quad = isinstance(tree, Quadtree)
    corners = _HEX[:4, :2] if quad else _HEX
    widths = np.ldexp(tree.size, -tree.leaves[:, 0])
    points = tree.origin + (tree.leaves[:, None, 1:] + corners) * widths[:, None, None]
    unique, ids = np.unique(
        points.reshape(-1, tree.dimension), axis=0, return_inverse=True
    )
    if quad:
        xyz = np.column_stack((unique, np.zeros(len(unique))))
        return _edges(xyz, ids.reshape(-1, 4), [[0, 1], [1, 2], [2, 3], [3, 0]])
    return edges(VolumeMesh(unique, ids.reshape(-1, 8)))


def unstructured(mesh):
    return UnstructuredMesh(
        mesh.vertices,
        (CellBlock(mesh.cell_kind, mesh.cells, mesh.cell_attributes),),
        mesh.vertex_attributes,
    )


def indexed(cls, mesh, /, *, method="indexed"):
    if method != "indexed":
        from .extraction import extract

        if (cls, method) not in ((TriangleMesh, "boundary"), (LineMesh, "edges")):
            raise ValueError("Use indexed, boundary for triangles or edges for lines")
        return extract(cls, mesh)
    kinds = {b.kind for b in mesh.blocks}
    if len(kinds) != 1 or not kinds.issubset(cls.cell_types.values()):
        raise ValueError(f"Expected homogeneous cells for {cls.__name__}")
    keys = mesh.blocks[0].attributes.keys()
    if any(b.attributes.keys() != keys for b in mesh.blocks):
        raise ValueError("Inconsistent cell attributes across blocks")
    attrs = {k: np.concatenate([b.attributes[k] for b in mesh.blocks]) for k in keys}
    xyz = mesh.vertices
    if xyz.shape[1] == 2:
        xyz = np.column_stack((xyz, np.zeros(len(xyz))))
    return cls(
        xyz,
        np.concatenate([b.indices for b in mesh.blocks]),
        mesh.vertex_attributes,
        attrs,
    )


def volume(grid, *, max_cells=1_000_000):
    if isinstance(grid, (VoxelGrid, SparseGrid)):
        check_count((len(grid.indices),), max_cells)
        if grid.indices.size and int(grid.indices.max()) >= 2**63 - 1:
            raise OverflowError("Voxel corners exceed signed 64-bit range")
        corners = grid.indices[:, None, :] + _HEX
        unique, ids = np.unique(corners.reshape(-1, 3), axis=0, return_inverse=True)
        spacing = grid.voxel_size if isinstance(grid, VoxelGrid) else grid.spacing
        attrs = (
            {"colors": grid.colors}
            if isinstance(grid, VoxelGrid) and grid.colors is not None
            else {}
        )
        return VolumeMesh(
            grid.origin + unique * spacing, ids.reshape(-1, 8), cell_attributes=attrs
        )
    dims = grid.dimensions
    if min(dims) < 2:
        raise ValueError("A volume requires at least two grid points per axis")
    check_count(np.subtract(dims, 1), max_cells)
    if not isinstance(grid, StructuredGrid):
        grid = structured(grid, max_cells=8 * max_cells)
    strides = np.array([1, dims[0], dims[0] * dims[1]])
    starts = lattice(np.subtract(dims, 1)) @ strides
    cells = starts[:, None] + _HEX @ strides
    return VolumeMesh(
        grid.points.reshape(-1, 3, order="F"),
        cells,
        grid.point_attributes,
        grid.cell_attributes,
    )


class NonManifoldFace(ValueError):
    """More than two volume cells meet at one face."""


def boundary(mesh):
    pattern = _FACES[mesh.cells.shape[1]]
    faces = mesh.cells[:, pattern].reshape(-1, pattern.shape[1])
    _, first, count = np.unique(
        np.sort(faces, axis=1), axis=0, return_index=True, return_counts=True
    )
    if (count > 2).any():
        raise NonManifoldFace("A face belongs to more than two volume cells")
    keep = first[count == 1]
    owners = keep // len(pattern)
    faces = faces[keep]
    # Orient the boundary outwards even if input cell winding varies.
    coords = mesh.vertices.astype(float, copy=False)
    a, b, c = coords[faces[:, :3]].transpose(1, 0, 2)
    inward = coords[mesh.cells].mean(axis=1)[owners] - a
    flip = np.einsum("ij,ij->i", np.cross(b - a, c - a), inward) > 0
    faces[flip] = faces[flip, ::-1]
    if faces.shape[1] == 4:
        faces = faces[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3)
        owners = np.repeat(owners, 2)
    used, ids = np.unique(faces.ravel(), return_inverse=True)
    return TriangleMesh(
        mesh.vertices[used],
        ids.reshape(-1, 3),
        {k: v[used] for k, v in mesh.vertex_attributes.items()},
        {k: v[owners] for k, v in mesh.cell_attributes.items()},
    )


def voxel_surface(grid, *, max_cells=1_000_000):
    return boundary(volume(grid, max_cells=max_cells))


def quadtree_surface(tree):
    width = np.ldexp(tree.size, -tree.leaves[:, 0])
    xy = tree.origin + (tree.leaves[:, None, 1:] + _HEX[:4, :2]) * width[:, None, None]
    unique, ids = np.unique(xy.reshape(-1, 2), axis=0, return_inverse=True)
    faces = ids.reshape(-1, 4)[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3)
    return TriangleMesh(np.column_stack((unique, np.zeros(len(unique)))), faces)
