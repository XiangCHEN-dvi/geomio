from dataclasses import replace
from typing import get_args

import numpy as np
import open3d as o3d
import pytest

import geomio


@pytest.fixture
def splats():
    return geomio.GaussianSplat(
        positions=np.array([[0.0, 0, 1]]),
        scales=np.ones((1, 3)),
        rotations=np.array([[1.0, 0, 0, 0]]),
        opacity=np.array([0.8]),
        sh_coefficients=np.zeros((1, 4, 3)),
    )


def test_families():
    families = (geomio.Point, geomio.Mesh, geomio.CAD, geomio.Grid, geomio.Field)
    assert set(get_args(geomio.Family)) == {cls.geotype for cls in families}
    for cls in families:
        assert issubclass(cls, geomio.Geometry)
        with pytest.raises(TypeError):
            cls()


def test_open3d_bridge():
    model = o3d.geometry.TriangleMesh.create_box()
    mesh = geomio.from_open3d(model)
    assert not np.shares_memory(mesh.vertices, np.asarray(model.vertices))
    assert not hasattr(mesh, "model")
    assert isinstance(mesh, geomio.Mesh)
    assert mesh.vertices.shape == (8, 3)
    assert mesh.cells.shape == (12, 3)
    with pytest.raises(TypeError):
        geomio.PointCloud(model)
    with pytest.raises(AttributeError):
        mesh.geotype = "point"


@pytest.mark.parametrize("name", ["pointcloud", "voxel", "gaussian", "brep", "scene"])
def test_reject_non_family_targets(name):
    with pytest.raises(ValueError, match="Unknown geometry family"):
        geomio.convert(geomio.UniformGrid((1, 1, 1)), name)


def test_gaussian_attributes(splats, tmp_path):
    assert isinstance(splats, geomio.Point)
    assert splats.geotype == "point"
    assert geomio.convert(splats, "point") is splats
    with pytest.raises(ValueError, match="scales"):
        replace(splats, scales=np.ones((2, 3)))
    with pytest.raises(ValueError, match="opacity"):
        replace(splats, opacity=np.array([1.1]))
    with pytest.raises(ValueError, match="rotations"):
        replace(splats, rotations=np.zeros((1, 4)))
    splats.write(tmp_path / "splats.ply")
    assert isinstance(geomio.read(tmp_path / "splats.ply"), geomio.GaussianSplat)
    splats.write(tmp_path / "centers.pcd")
    for suffix in ["obj", "step"]:
        path = tmp_path / f"splats.{suffix}"
        with pytest.raises(NotImplementedError, match="gaussian_splat"):
            splats.write(path)
        assert not path.exists()


@pytest.mark.parametrize(
    "cls,width", [(geomio.LineMesh, 2), (geomio.VolumeMesh, 4), (geomio.VolumeMesh, 8)]
)
def test_indexed_meshes(cls, width, tmp_path):
    vertices = np.zeros((width, 3))
    cells = np.arange(width)[None, :]
    mesh = cls(vertices, cells)
    assert isinstance(mesh, geomio.Mesh)
    with pytest.raises(ValueError, match="index"):
        cls(vertices, cells + 1)
    if cls is geomio.LineMesh:
        with pytest.raises(NotImplementedError, match=mesh.representation):
            mesh.write(tmp_path / "out.stl")


@pytest.mark.parametrize("shape", [(2,), (2, 3)])
def test_nurbs(shape, tmp_path):
    data = geomio.NURBS(
        control_points=np.zeros((*shape, 3)),
        weights=np.ones(shape),
        degrees=tuple(n - 1 for n in shape),
        knots=tuple(np.repeat([0.0, 1.0], n) for n in shape),
    )
    assert isinstance(data, geomio.CAD)
    with pytest.raises(ValueError, match="weight"):
        replace(data, weights=np.zeros(shape))
    with pytest.raises(ValueError, match="knot"):
        replace(data, knots=tuple(k[:-1] for k in data.knots))
    with pytest.raises(ValueError, match="NURBS"):
        data.write(tmp_path / "out.step")


@pytest.mark.parametrize("tree,dim", [(geomio.Quadtree, 2), (geomio.Octree, 3)])
def test_sparse_tree(tree, dim, tmp_path):
    cell = (1,) + (0,) * dim
    adjacent = (2,) + (2,) * dim
    grid = tree([cell, adjacent], size=2)
    assert isinstance(grid, geomio.Grid)
    assert len(grid.leaves) == 2
    assert geomio.convert(grid, "grid") is grid
    with pytest.raises(ValueError, match="indices"):
        tree([cell[:-1]])
    with pytest.raises(ValueError, match="outside root"):
        tree([(1,) + (2,) * dim])
    with pytest.raises(ValueError, match="Overlapping"):
        tree([cell, (2,) + (1,) * dim])
    if dim == 2:
        with pytest.raises(NotImplementedError, match=grid.representation):
            grid.write(tmp_path / "grid.vox")
    else:
        path = tmp_path / "grid.vox"
        grid.write(path)
        assert len(geomio.read(path).indices) == 9


def test_sampled_field():
    grid = geomio.UniformGrid((2, 3, 4), spacing=(0.1, 0.2, 0.3))
    sdf = geomio.SampledField(grid, -np.ones(grid.shape), kind="sdf")
    velocity = geomio.SampledField(grid, np.zeros((*grid.shape, 3)), kind="vector")
    assert sdf.grid is velocity.grid is grid
    assert isinstance(sdf, geomio.Field)
    assert geomio.convert(sdf, "field") is sdf
    assert sdf.geotype != grid.geotype
    with pytest.raises(ValueError, match="spacing"):
        replace(grid, spacing=(0.1, 0, 0.1))
    with pytest.raises(ValueError, match="shape"):
        replace(sdf, kind="vector")
    with pytest.raises(ValueError, match="nonnegative"):
        replace(sdf, kind="udf")
    occupied = geomio.convert(sdf, "grid")
    assert isinstance(occupied, geomio.SparseGrid)
    assert len(occupied.indices) == np.prod(grid.shape)
    np.testing.assert_array_equal(occupied.spacing, grid.spacing)
    with pytest.raises(ValueError, match="isotropic"):
        geomio.convert(sdf, geomio.VoxelGrid)
