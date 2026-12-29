"""OpenVDB active samples. The native file and tree never escape this adapter."""

import numpy as np

from ...geometry import SampledField, SparseField, SparseGrid, VoxelGrid
from ...geometry.arrays import integer_cast

_SCALARS = {"float32", "float64", "int32", "int64"}


def _backend():
    try:
        import tinyvdb
    except ModuleNotFoundError as exc:
        raise ImportError(
            "OpenVDB needs Python 3.11+ and geomio[io] (tinyvdb)"
        ) from exc
    return tinyvdb


def _select(doc, grid):
    names = [doc.grid_name(i) for i in range(doc.grid_count)]
    if grid is None and len(names) == 1:
        return 0
    if isinstance(grid, str) and names.count(grid) == 1:
        return names.index(grid)
    if type(grid) is int and 0 <= grid < len(names):
        return grid
    raise ValueError(
        f"Select one VDB grid by unique name or zero-based index with grid=... Available grids: {names}"
    )


def read_vdb(path, grid=None):
    vdb = _backend()
    with vdb.open(path) as doc:
        index = _select(doc, grid)
        doc.read_grids()
        native = doc.grid(index)
        tr = native.transform
        if tr["type"] not in {
            "scale",
            "uniform_scale",
            "scale_translate",
            "uniform_scale_translate",
            "translation",
            "identity",
        }:
            raise NotImplementedError(f"Unsupported VDB transform: {tr['type']}")
        spacing = np.asarray(tr["scale"])
        # OpenVDB maps integer indices to sample positions. geomio uses corners.
        origin = np.asarray(tr["translation"]) - spacing / 2
        if not native.type_name.startswith(
            ("Tree_float_", "Tree_double_", "Tree_int32_", "Tree_int64_", "Tree_vec3s_")
        ):
            raise NotImplementedError(f"Unsupported VDB tree: {native.type_name}")
        data = native.to_sparse_typed()
        if data["count"] != native.active_voxel_count():
            raise NotImplementedError(
                "VDB active tiles cannot be represented as explicit samples"
            )
        dtype = data["dtype"]
        if dtype not in _SCALARS and dtype != "vec3f":
            raise NotImplementedError(f"Unsupported VDB type: {dtype}")
        indices = np.frombuffer(data["coords"], dtype=np.int32).reshape(-1, 3)
        values = (
            np.frombuffer(data["values"], dtype=np.float32).reshape(-1, 3)
            if dtype == "vec3f"
            else np.frombuffer(data["values"], dtype=dtype)
        )
        return SparseField(
            SparseGrid(indices, spacing, origin),
            values,
            native.tree.node(0).background,
            native.name,
            metadata=native.metadata,
        )


def _values(field):
    values = field.values
    if field.kind == "occupancy" and values.dtype == bool:
        return values.astype(np.int32)
    if field.kind == "vector":
        if values.dtype != np.float32:
            raise TypeError(
                "VDB vectors require float32. Convert explicitly before writing."
            )
    elif values.dtype.name not in _SCALARS:
        raise TypeError("VDB scalars require float32, float64, int32 or int64")
    return values.astype(values.dtype.newbyteorder("="), copy=False)


def write_vdb(obj, path):
    vdb = _backend()
    if isinstance(obj, SampledField):
        grid = obj.grid
        if not np.array_equal(grid.direction, np.eye(3)):
            raise NotImplementedError("VDB export requires axis-aligned samples")
        values = _values(obj)
        vdb.write_dense_grid(
            path,
            values,
            voxel_size=grid.spacing,
            origin=grid.origin + grid.spacing / 2,
            name=obj.name or obj.kind,
        )
        return
    if isinstance(obj, VoxelGrid):
        if obj.colors is not None:
            raise ValueError(
                "Choose occupancy or RGB explicitly with SparseField for colored voxels"
            )
        grid = obj
        spacing = obj.voxel_size
        values = np.ones(len(grid.indices), dtype=np.int32)
        name, background = "occupancy", 0
    else:
        grid = obj.grid
        spacing = grid.spacing
        values = _values(obj)
        name, background = obj.name or obj.kind, obj.background
    ids = integer_cast(grid.indices, np.int32, "VDB coordinates")
    vdb.write_sparse_grid(
        path,
        ids,
        values,
        voxel_size=spacing,
        origin=grid.origin + spacing / 2,
        name=name,
        background=background,
    )
