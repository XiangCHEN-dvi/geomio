"""Numerical and metadata invariants across conversions and file boundaries."""

from dataclasses import replace

import numpy as np
import pytest

import geomio as g

ROTATION = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]


@pytest.mark.parametrize("kind", ["sdf", "udf", "occupancy"])
@pytest.mark.parametrize("size,shift", [(1.0, 1e8), (2**-16, 1024.0)])
def test_local_raycast(kind, size, shift):
    def sample(offset):
        mesh = g.convert(g.VoxelGrid([[0, 0, 0]], size, [offset] * 3), "mesh")
        vertices = mesh.vertices.copy()
        result = g.convert(mesh, "field", voxel_size=size / 4, kind=kind)
        np.testing.assert_array_equal(vertices, mesh.vertices)
        return result

    base, moved = sample(0), sample(shift)
    np.testing.assert_array_equal(moved.grid.origin, base.grid.origin + shift)
    np.testing.assert_allclose(moved.values, base.values, atol=size * 1e-6)
    if kind == "sdf":
        assert np.count_nonzero(moved.values < 0) == 64
        assert moved.values.min() == pytest.approx(-0.375 * size)
    elif kind == "occupancy":
        assert moved.values.sum() == 64
    else:
        assert moved.values.min() == pytest.approx(size / 8)


@pytest.mark.parametrize("association", ["point", "cell"])
@pytest.mark.parametrize(
    "kind", ["sdf", "tsdf", "density", "occupancy", "scalar", "udf", "vector"]
)
def test_field_semantics(association, kind):
    grid = g.UniformGrid((3, 1, 1), origin=[1, 2, 3], association=association)
    values = np.array([-1, 1, 1]).reshape(grid.shape)
    if kind == "vector":
        values = np.stack([values] * 3, axis=-1)
    elif kind in ("udf", "occupancy"):
        values = values.clip(0)
    field = g.SampledField(grid, values, kind, "custom", metadata={"units": "mm"})
    sparse = g.convert(field, g.SparseField)
    dense = g.convert(sparse, g.SampledField)
    for current in (sparse, dense):
        assert current.kind == kind and current.name == "custom"
        assert current.association == current.grid.association == association
        assert current.metadata == field.metadata
    np.testing.assert_array_equal(dense.values, field.values)
    np.testing.assert_array_equal(dense.grid.origin, grid.origin)
    if kind == "sdf":
        np.testing.assert_array_equal(g.convert(dense, "grid").indices, [[0, 0, 0]])


def test_sparse_validation():
    grid = g.SparseGrid([[0, 0, 0]])
    with pytest.raises(ValueError, match="association"):
        replace(grid, association="vertex")
    with pytest.raises(ValueError, match="vector"):
        g.SparseField(grid, [1], kind="vector")
    with pytest.raises(ValueError, match="nonnegative"):
        g.SparseField(grid, [1], background=-1, kind="udf")
    assert g.convert(grid, g.SparseField).kind == "occupancy"


@pytest.mark.parametrize("suffix", ["vti", "vtk", "npz", "h5", "hdf5", "nc"])
@pytest.mark.parametrize("association", ["point", "cell"])
def test_field_layout(tmp_path, suffix, association):
    grid = g.UniformGrid(
        (2, 3, 4),
        [0.5, 2, 3],
        [5, 6, 7],
        np.eye(3) if suffix == "vtk" else ROTATION,
        association,
    )
    field = g.SampledField(grid, np.arange(24.0).reshape(grid.shape), "sdf", "custom")
    path = tmp_path / f"field.{suffix}"
    field.write(path)
    out = g.read(path)
    assert out.grid.dimensions == grid.dimensions
    assert out.grid.shape == grid.shape
    assert out.association == out.grid.association == association
    assert out.kind == field.kind and out.name == field.name
    for key in ("origin", "spacing", "direction"):
        np.testing.assert_allclose(getattr(out.grid, key), getattr(grid, key))
    np.testing.assert_array_equal(out.values, field.values)


def test_legacy_rotation_preserves_destination(tmp_path):
    grid = g.UniformGrid((2, 3, 4), direction=ROTATION)
    path = tmp_path / "existing.vtk"
    path.write_bytes(b"original")
    for obj in (grid, g.SampledField(grid, np.zeros(grid.shape))):
        with pytest.raises(ValueError, match="vti"):
            obj.write(path)
        assert path.read_bytes() == b"original"


def test_tree_points_ply(tmp_path):
    tree = g.Octree([[1, 0, 0, 0], [2, 2, 2, 2]], size=2)
    points = g.convert(tree, "point")
    path = tmp_path / "tree.ply"
    points.write(path)
    out = g.read(path)
    np.testing.assert_allclose(out.positions, points.positions)
    for key in ("depth", "size"):
        np.testing.assert_array_equal(out.attributes[key], points.attributes[key])


def test_ply_properties(tmp_path):
    attrs = {
        "signed": np.array([-(2**31), 2**31 - 1], "i8"),
        "unsigned": np.array([0, 2**32 - 1], "u8"),
        "red": np.array([1, 2], "u1"),
        "normals": np.eye(3)[:2],
    }
    path = tmp_path / "properties.ply"
    g.PointCloud(np.eye(3)[:2], attrs).write(path)
    out = g.read(path)
    for key, expected in attrs.items():
        np.testing.assert_array_equal(out.attributes[key], expected)
    for bad in ([-1, 2**31], [0, 2**32], [-(2**31) - 1, 0], [0, 2**64 - 1]):
        values = np.array(bad, dtype="u8" if bad[-1] >= 2**63 else "i8")
        with pytest.raises(OverflowError, match="label"):
            g.PointCloud(np.eye(3)[:2], {"label": values}).write(path)


@pytest.mark.parametrize(
    "width,kind", [(2, "line"), (3, "triangle"), (4, "tetra"), (8, "hexahedron")]
)
def test_topology_and_auto_export(tmp_path, width, kind):
    vertices = g.convert(g.VoxelGrid([[0, 0, 0]]), g.VolumeMesh).vertices
    cls = {2: g.LineMesh, 3: g.TriangleMesh}.get(width, g.VolumeMesh)
    cells = np.arange(width)[None, :]
    if width == 8:
        cells = g.convert(g.VoxelGrid([[0, 0, 0]]), g.VolumeMesh).cells
    elif width == 4:
        cells = np.array([[0, 1, 2, 4]])
    obj = cls(vertices, cells, {}, {"tag": [7]})
    block = g.convert(obj, g.UnstructuredMesh).blocks[0]
    native = g.to_meshio(obj)
    assert obj.cell_kind == block.kind == native.cells[0].type == kind
    np.testing.assert_array_equal(native.cell_data["tag"][0], block.attributes["tag"])
    if width >= 4:
        path = tmp_path / "boundary.stl"
        obj.write(path)
        assert len(g.read(path).faces) == (4 if width == 4 else 12)
        with pytest.raises(NotImplementedError):
            obj.write(tmp_path / "ambiguous.ply")


@pytest.mark.parametrize("dtype", ["i1", "i2", "i4", "i8", "u1", "u2", "u4", "u8"])
def test_index_contract(dtype):
    base = -100 if dtype.startswith("i") else 0
    ids = np.array([[base, 0, 0], [base + 200, 0, 0]], dtype=dtype)
    grid = g.SparseGrid(ids)
    voxels = g.VoxelGrid(ids)
    tree = g.convert(voxels, g.Octree)
    field = g.SparseField(grid, np.array([1, 2], dtype=dtype))
    dense = g.convert(field, g.SampledField)
    np.testing.assert_array_equal(np.flatnonzero(dense.values), [0, 200])
    np.testing.assert_array_equal(tree.leaves[:, 1], [0, 200])
    assert dense.values.dtype == dtype
    mesh = g.TriangleMesh(np.eye(3), np.array([[0, 1, 2]], dtype=dtype))
    assert all(
        a.dtype == np.int64
        for a in (grid.indices, voxels.indices, tree.leaves, mesh.cells)
    )


def test_unsigned_overflow():
    big = np.array([[1, 2**64 - 1, 0, 0]], dtype="u8")
    for cls in (g.Octree, g.Quadtree, g.SparseGrid, g.VoxelGrid):
        with pytest.raises(OverflowError):
            cls(big if cls is g.Octree else big[:, :3])
    with pytest.raises(OverflowError):
        g.CellBlock("tetra", big)


def test_topology_validation():
    for kind, width in [("tetra", 8), ("hexahedron", 4), ("triangle", 4), ("quad", 3)]:
        with pytest.raises(ValueError, match=kind):
            g.CellBlock(kind, [np.arange(width)])
    with pytest.raises(ValueError, match="index"):
        g.CellBlock("line", [[0, 1]], sets={"edge": [1]})
    with pytest.raises(ValueError, match="index"):
        g.UnstructuredMesh(np.eye(3), (), vertex_sets={"bad": [-1]})
    assert g.CellBlock("line3", [[0, 1, 2]]).indices.dtype == np.int64


def test_coordinate_and_attribute_contract():
    cloud = g.PointCloud([[0, 1, 2]], {"label": np.array([7], "u1")})
    assert cloud.positions.dtype == np.float64
    assert cloud.attributes["label"].dtype == np.uint8
    for value in [np.nan, np.inf, 2**53 + 1]:
        with pytest.raises(ValueError):
            g.PointCloud([[0, 1, value]])
    with pytest.raises(TypeError, match="metadata"):
        g.PointCloud([[0, 1, 2]], metadata=["bad"])
    with pytest.raises(TypeError, match="NUL"):
        g.PointCloud([[0, 1, 2]], {"label\x00bad": [1]})


def test_isosurface_offset_invariance():
    grid = g.UniformGrid((2, 2, 2))
    samples = np.indices(grid.shape)[0].astype(float)
    for bias in [0, 1e8, -1e8]:
        mesh = g.convert(g.SampledField(grid, samples + bias), "mesh", level=bias + 0.5)
        assert len(mesh.cells) == 2
        np.testing.assert_allclose(mesh.vertices[:, 0], 1)


@pytest.mark.parametrize("suffix", ["vti", "vtk"])
def test_vtk_metadata_namespace(tmp_path, suffix):
    path = tmp_path / f"data.{suffix}"
    grid = g.UniformGrid(
        (2, 3, 4),
        field_data={"geomio_grid_association": ["point"], "geomio_kind": ["sdf"]},
    )
    grid.write(path)
    out = g.read(path)
    assert out.shape == grid.shape and out.association == "cell"
    for name, values in grid.field_data.items():
        np.testing.assert_array_equal(out.field_data[name], values)
    with pytest.raises(ValueError, match="Reserved"):
        replace(grid, field_data={"__geomio_image_v1": [1]}).write(path)
    for name in ["", "wind speed"]:
        src = g.SampledField(
            g.UniformGrid(grid.shape, association="point"),
            np.indices(grid.shape)[0] > 0,
            "occupancy",
            name,
        )
        src.write(path)
        out = g.read(path)
        assert (out.kind, out.name, out.association) == ("occupancy", name, "point")
        assert out.values.dtype == bool
        np.testing.assert_array_equal(src.values, out.values)


def test_reject_unused_options(tmp_path):
    path = tmp_path / "field.npz"
    field = g.SampledField(g.UniformGrid((1, 1, 1)), np.zeros((1, 1, 1)), "sdf")
    with pytest.raises(TypeError, match="kind"):
        field.write(path, kind="occupancy")
    assert not path.exists()


def test_shared_field_semantics():
    grid = g.UniformGrid((1, 2, 3))
    vector = g.SampledField(grid, np.zeros((*grid.shape, 3)))
    assert vector.kind == g.convert(vector, g.SparseField).kind == "vector"
    field = g.SampledField(
        grid, np.zeros(grid.shape), "sdf", "wheel", metadata={"units": "mm"}
    )
    out = g.convert(field, "field", kind="udf")
    assert out.name == field.name and out.metadata == field.metadata
