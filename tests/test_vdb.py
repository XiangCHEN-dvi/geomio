import sys
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

import geomio
from geomio.io.formats.vdb import _select


def test_multi_grid_selection():
    doc = SimpleNamespace(grid_count=2, grid_name=["smoke", "velocity"].__getitem__)
    with pytest.raises(ValueError, match="Select one"):
        _select(doc, None)
    assert _select(doc, "velocity") == 1
    assert _select(doc, 0) == 0


pytestmark = pytest.mark.skipif(
    sys.version_info < (3, 11), reason="TinyVDB wheels require Python 3.11+"
)


@pytest.mark.parametrize("dtype", ["float32", "float64", "int32", "int64"])
def test_sparse_roundtrip(tmp_path, dtype):
    import tinyvdb

    ids = np.array([[-1000000, 1, -2], [4, 5, 6], [1000000, 3, 4]])
    grid = geomio.SparseGrid(ids, [0.25, 0.5, 2], [2.0, 3.0, -1.0])
    field = geomio.SparseField(grid, np.array([7, 0, -3], dtype=dtype), 7, "density")
    path = tmp_path / "sparse.VDB"
    field.write(path)
    coords, values, spacing, origin = tinyvdb.read_sparse_grid(str(path))
    np.testing.assert_allclose(origin, grid.origin + grid.spacing / 2)
    np.testing.assert_allclose(spacing, grid.spacing)
    order = coords[:, 0].argsort()
    np.testing.assert_array_equal(coords[order], ids)
    np.testing.assert_array_equal(values[order], field.values)
    for selector in (None, 0, "density"):
        result = geomio.read(path, grid=selector)
        assert isinstance(result, geomio.SparseField)
        assert result.background == 7 and result.name == "density"
        assert result.values.dtype == dtype
        idx = result.grid.indices[:, 0].argsort()
        np.testing.assert_array_equal(result.values[idx], field.values)
        np.testing.assert_allclose(result.grid.centers[idx], grid.centers)
        assert result.values.flags.owndata and result.grid.indices.flags.owndata
    with pytest.raises(ValueError, match="density"):
        geomio.read(path, grid="missing")


def test_vector(tmp_path):
    import tinyvdb

    path = tmp_path / "velocity.vdb"
    velocity = np.array([[1.0, 0.0, -1.0]], np.float32)
    tinyvdb.write_sparse_grid(
        str(path), [[-3, 1, 5]], velocity, background=(1.0, 2.0, 3.0), name="velocity"
    )
    field = geomio.read(path)
    path.unlink()
    np.testing.assert_allclose(field.grid.centers, [[-3, 1, 5]])
    np.testing.assert_array_equal(field.background, [1.0, 2.0, 3.0])
    field.values[:] *= 2
    field.write(path)
    out = geomio.read(path)
    np.testing.assert_array_equal(out.values, velocity * 2)
    np.testing.assert_array_equal(out.background, field.background)
    with pytest.raises(TypeError, match="float32"):
        replace(field, values=velocity.astype(float)).write(path)


def test_dense(tmp_path):
    grid = geomio.UniformGrid((2, 3, 4), origin=[2, 1, -2], spacing=[1.0, 2.0, 0.5])
    field = geomio.SampledField(
        grid, np.arange(24, dtype="f4").reshape(grid.shape), "density"
    )
    path = tmp_path / "dense.vdb"
    field.write(path)
    out = geomio.read(path)
    assert out.name == "density" and len(out.values) == 24
    np.testing.assert_allclose(out.grid.spacing, grid.spacing)
    np.testing.assert_allclose(out.grid.origin, grid.origin)
    np.testing.assert_array_equal(out.values, field.values[tuple(out.grid.indices.T)])
    with pytest.raises(NotImplementedError, match="axis-aligned"):
        replace(field, grid=replace(grid, direction=np.diag([-1, 1, 1]))).write(path)


def test_occupancy(tmp_path):
    path = tmp_path / "voxels.vdb"
    voxels = geomio.VoxelGrid([[1, -1, 5]], 0.25, [3, 1, 2])
    voxels.write(path)
    out = geomio.read(path)
    np.testing.assert_allclose(out.grid.centers, voxels.centers)
    np.testing.assert_array_equal(out.values, [1])
    with pytest.raises(ValueError, match="colored"):
        replace(voxels, colors=[[1.0, 0.0, 0.0]]).write(path)


def test_vdb_errors(tmp_path):
    path = tmp_path / "bad.vdb"
    grid = geomio.SparseGrid([[0, 0, 0]])
    with pytest.raises(ValueError, match="Duplicate"):
        geomio.SparseGrid([[0, 0, 0], [0, 0, 0]])
    with pytest.raises(ValueError, match="per active"):
        geomio.SparseField(grid, [1, 2])
    with pytest.raises(TypeError, match="scalars"):
        geomio.SparseField(grid, [True]).write(path)
    with pytest.raises(OverflowError, match="32-bit"):
        geomio.SparseField(geomio.SparseGrid([[2**32, 0, 0]]), [1.0]).write(path)
    assert not path.exists()


@pytest.mark.parametrize("sparse", [True, False])
def test_boolean_occupancy(tmp_path, sparse):
    values = np.array([False, True]).reshape(2, 1, 1)
    field = geomio.SampledField(geomio.UniformGrid(values.shape), values, "occupancy")
    path = tmp_path / "occupancy.vdb"
    obj = geomio.convert(field, geomio.SparseField) if sparse else field
    obj.write(path)
    out = geomio.read(path)
    assert out.values.dtype == np.int32
    np.testing.assert_array_equal(out.values, values[tuple(out.grid.indices.T)])
