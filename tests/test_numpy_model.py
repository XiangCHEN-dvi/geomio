"""Regression tests for the in-memory API and adapter boundaries."""

import pickle
import subprocess
import sys
from dataclasses import fields, is_dataclass

import numpy as np
import pytest

import geomio


def assert_detached(item):
    if isinstance(item, np.ndarray):
        assert type(item) is np.ndarray and not item.dtype.hasobject
        assert item.flags.owndata and item.flags.writeable
    elif is_dataclass(item):
        assert type(item).__module__.startswith("geomio.geometry.")
        assert not hasattr(item, "model")
        for f in fields(item):
            assert_detached(getattr(item, f.name))
    elif type(item) is dict:
        for key, value in item.items():
            assert type(key) is str
            assert_detached(value)
    elif type(item) is tuple:
        for value in item:
            assert_detached(value)
    else:
        assert type(item) in (str, float, int, bytes, bool, type(None))


def test_core_without_backends(tmp_path):
    grid = geomio.UniformGrid((2, 3, 4))
    items = [
        geomio.PointCloud(np.eye(3)),
        geomio.TriangleMesh(np.eye(3), [[0, 1, 2]]),
        geomio.NURBS([[0, 0, 0], [1, 1, 1]], [1, 1], (1,), ([0, 0, 1, 1],)),
        geomio.VoxelGrid([[2, 3, 4]], 0.5),
        geomio.SampledField(grid, np.ones(grid.shape)),
    ]
    path = tmp_path / "core.pkl"
    path.write_bytes(pickle.dumps(items))
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys, pickle
from pathlib import Path
class BlockBackends:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'cadquery','OCP','rhino3dm','ezdxf','open3d','trimesh','vtk','vtkmodules','meshio','octomap','laspy','pyproj','plyfile','h5py','netCDF4','SimpleITK','gaussforge','pye57','midvoxio'}:
            raise AssertionError(fullname)
sys.meta_path.insert(0,BlockBackends())
import numpy as np
import geomio
path=Path(sys.argv[1])
cloud,mesh,curve,vox,field=pickle.loads(path.read_bytes())
assert np.array_equal(cloud.positions,mesh.vertices[mesh.faces[0]])
assert np.array_equal(vox.centers,[[1.25,1.75,2.25]])
assert curve.weights.sum()==2
mesh.vertices[0,0]=42
assert geomio.PointCloud(mesh.vertices).positions[0,0]==42
sampled=geomio.convert(mesh,'point',number_of_points=100,seed=1)
occupied=geomio.convert(sampled,'grid',voxel_size=.25)
assert len(geomio.convert(occupied,'mesh').faces)>0
assert geomio.convert(occupied,'field').kind=='occupancy'
field.write(path.with_suffix('.npz'))
assert geomio.read(path.with_suffix('.npz')).values.sum()==24
""",
            str(path),
        ],
        check=True,
    )


def test_numpy_contract():
    with pytest.raises(ValueError, match="one row"):
        geomio.PointCloud(np.eye(3), {"intensity": [1]})
    with pytest.raises(TypeError, match="metadata"):
        geomio.PointCloud(np.eye(3), metadata={"header": [object()]})
    with pytest.raises(TypeError, match="dtype"):
        geomio.PointCloud(np.eye(3), {"opaque": np.empty(3, dtype=object)})
    with pytest.raises(ValueError, match="index"):
        geomio.TriangleMesh(np.eye(3), [[0, 1, 3]])
    with pytest.raises(ValueError, match="Duplicate"):
        geomio.VoxelGrid([[0, 0, 0], [0, 0, 0]])


def test_open3d_mesh_attributes():
    src = geomio.TriangleMesh(
        np.eye(3),
        [[0, 1, 2]],
        {"colors": np.eye(3), "normals": np.eye(3)},
        {
            "normals": [[0.0, 0.0, 1.0]],
            "uv": np.arange(6.0).reshape(1, 3, 2),
            "material_ids": [0],
        },
        {"textures": (np.ones((2, 2, 3), dtype=np.uint8),)},
    )
    native = geomio.to_open3d(src)
    out = geomio.from_open3d(native)
    assert_detached(out)
    np.asarray(native.vertices)[:] = 0
    np.testing.assert_array_equal(out.vertices, src.vertices)
    for attrs in ("face_attributes", "vertex_attributes"):
        for name, values in getattr(src, attrs).items():
            np.testing.assert_array_equal(getattr(out, attrs)[name], values)
    np.testing.assert_array_equal(
        out.metadata["textures"][0], src.metadata["textures"][0]
    )


def test_multi_array_image(tmp_path):
    grid = geomio.UniformGrid(
        (2, 3, 4),
        origin=[1, 2, 3],
        cell_attributes={"pressure": np.arange(24.0)},
        point_attributes={"vector": np.eye(60, 3)},
        field_data={"source": ["test"]},
    )
    path = tmp_path / "grid.vti"
    grid.write(path)
    out = geomio.read(path)
    assert_detached(out)
    assert isinstance(out, geomio.UniformGrid)
    np.testing.assert_array_equal(out.cell_attributes["pressure"], np.arange(24.0))
    np.testing.assert_array_equal(out.point_attributes["vector"], np.eye(60, 3))
    np.testing.assert_array_equal(out.field_data["source"], ["test"])


def test_forest_roundtrip(tmp_path):
    forest = geomio.AdaptiveGrid(
        ([0.0, 1.0, 3.0], [0.0, 2.0], [0.0]),
        [[0, 0], [1, 5]],
        [[1, 2, 3, 4]] + [[-1] * 4] * 5,
        [0, 1, 0, 0, 0, 0],
        2,
        cell_attributes={"temp": np.arange(6.0)},
    )
    path = tmp_path / "tree.htg"
    forest.write(path)
    out = geomio.read(path)
    assert_detached(out)
    for name in ("roots", "children", "mask"):
        np.testing.assert_array_equal(getattr(out, name), getattr(forest, name))
    np.testing.assert_array_equal(out.cell_attributes["temp"], np.arange(6.0))


def test_3dm_collection(tmp_path):
    attrs = {"colors": np.eye(3), "normals": np.eye(3)}
    mesh = geomio.TriangleMesh(np.eye(3), [[0, 1, 2]], attrs)
    doc = geomio.RhinoModel(
        (mesh, geomio.PointCloud(np.eye(3), attrs)), ["tri", "points"]
    )
    path = tmp_path / "objects.3dm"
    doc.write(path)
    out = geomio.read(path)
    assert_detached(out)
    np.testing.assert_array_equal(out.names, doc.names)
    np.testing.assert_array_equal(out.objects[0].faces, mesh.faces)
    for name, value in attrs.items():
        np.testing.assert_allclose(out.objects[0].vertex_attributes[name], value)
        np.testing.assert_allclose(out.objects[1].attributes[name], value)


def test_3dm_brep(tmp_path):
    import rhino3dm as r

    brep = geomio.BRep(r.Brep.CreateFromSphere(r.Sphere(r.Point3d(0, 0, 0), 1.0)))
    path = tmp_path / "sphere.3dm"
    brep.write(path)
    out = geomio.read(path)
    assert isinstance(out, geomio.BRep) and out.model.IsSolid
    with pytest.raises(TypeError, match="CadQuery"):
        out.write(tmp_path / "sphere.step")


@pytest.mark.parametrize("ext", ["las", "ply", "pcd", "vtp"])
def test_point_read_detached(tmp_path, ext):
    path = tmp_path / ("data." + ext)
    geomio.PointCloud(np.eye(3), {"colors": np.eye(3)}).write(path)
    out = geomio.read(path)
    assert_detached(out)
    np.testing.assert_allclose(out.colors, np.eye(3))


def test_repeated_cell_blocks(tmp_path):
    src = geomio.UnstructuredMesh(
        np.eye(3),
        [
            geomio.CellBlock(kind, [ids], {"label": [i]})
            for i, (kind, ids) in enumerate(
                [("line", [0, 1]), ("triangle", [0, 1, 2]), ("line", [1, 2])]
            )
        ],
    )
    path = tmp_path / "blocks.vtu"
    src.write(path)
    out = geomio.read(path)
    assert_detached(out)
    assert [b.kind for b in out.blocks] == ["line", "triangle", "line"]
    assert [b.attributes["label"][0] for b in out.blocks] == [0, 1, 2]


@pytest.mark.parametrize("association", ["point", "cell"])
def test_grid_single_array(association, tmp_path):
    attrs = {association + "_attributes": {"a": np.arange(24.0)}}
    grid = geomio.UniformGrid((2, 3, 4), association=association, **attrs)
    path = tmp_path / "grid.vti"
    grid.write(path)
    out = geomio.read(path)
    assert isinstance(out, geomio.UniformGrid) and out.association == association
    assert out.shape == grid.shape
    np.testing.assert_allclose(out.origin, grid.origin)
    np.testing.assert_array_equal(
        getattr(out, association + "_attributes")["a"], np.arange(24.0)
    )


def test_trimesh_bridge():
    src = geomio.TriangleMesh(np.eye(3), [[0, 1, 2]], {"colors": np.eye(3)})
    native = geomio.to_trimesh(src)
    out = geomio.from_trimesh(native)
    assert_detached(out)
    native.vertices[:] = 0
    np.testing.assert_allclose(out.vertices, src.vertices)
    np.testing.assert_array_equal(out.vertex_attributes["colors"], np.eye(3))
