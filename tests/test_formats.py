from dataclasses import replace

import numpy as np
import open3d as o3d
import pytest

import geomio


def roundtrip(tmp_path, obj, ext):
    path = tmp_path / ("data." + ext)
    obj.write(path)
    return geomio.read(path)


@pytest.mark.parametrize("ext", ["las", "laz", "e57", "vtp", "vtk", "ply"])
def test_scan(tmp_path, ext):
    source = geomio.PointCloud(
        [[0.02345, 1, 2], [1.2356, 3, 4], [0, 0, 0]],
        {"colors": np.eye(3), "intensity": np.array([10, 20, 30], dtype=np.uint16)},
    )
    out = roundtrip(tmp_path, source, ext)
    np.testing.assert_allclose(out.positions, source.positions, atol=1e-6)
    np.testing.assert_allclose(out.colors, source.colors, atol=1e-6)
    np.testing.assert_allclose(
        out.attributes["intensity"], source.attributes["intensity"]
    )


@pytest.mark.parametrize("ext", ["ply", "splat"])
def test_gaussian(tmp_path, ext):
    n = 3
    sh = np.random.default_rng(12).random((n, 4, 3)) - 0.5
    src = geomio.GaussianSplat(
        np.eye(3),
        np.full((3, 3), 0.25),
        np.tile([1.0, 0, 0, 0], (n, 1)),
        np.array([0.1, 0.7, 0.9]),
        sh,
    )
    if ext == "splat":
        with pytest.raises(ValueError, match="DC"):
            src.write(tmp_path / "lossy.splat")
        src = replace(src, sh_coefficients=sh[:, :1])
    out = roundtrip(tmp_path, src, ext)
    for key in ("positions", "rotations", "scales", "opacity", "sh_coefficients"):
        np.testing.assert_allclose(
            getattr(out, key), getattr(src, key), atol=0.008 if ext == "splat" else 1e-6
        )


@pytest.mark.parametrize("ext", ["ply", "vtp", "vtk"])
def test_line(tmp_path, ext):
    src = geomio.LineMesh(np.eye(3), np.array([[0, 2], [2, 1]]))
    out = roundtrip(tmp_path, src, ext)
    np.testing.assert_array_equal(src.cells, out.cells)


@pytest.mark.parametrize(
    "ext", ["3mf", "dae", "usd", "usda", "usdc", "usdz", "vtk", "vtp", "amf"]
)
def test_surface(tmp_path, ext):
    mesh = geomio.from_open3d(o3d.geometry.TriangleMesh.create_box(1, 2, 3))
    out = roundtrip(tmp_path, mesh, ext)
    assert len(out.cells) == 12
    np.testing.assert_allclose(
        np.sort(np.ptp(out.vertices, axis=0)), [1, 2, 3], atol=1e-6
    )


@pytest.mark.parametrize(
    "ext", ["msh", "inp", "bdf", "nas", "mesh", "meshb", "xdmf", "xmf", "vtu", "vtk"]
)
def test_volume(tmp_path, ext):
    obj = geomio.VolumeMesh(
        np.vstack([np.zeros(3), np.eye(3)]), np.array([[0, 1, 2, 3]])
    )
    out = roundtrip(tmp_path, obj, ext)
    np.testing.assert_allclose(out.vertices, obj.vertices)
    np.testing.assert_array_equal(
        next(b.indices for b in out.blocks if b.kind == "tetra")
        if isinstance(out, geomio.UnstructuredMesh)
        else out.cells,
        obj.cells,
    )


@pytest.mark.parametrize("ext", ["step", "igs", "iges"])
def test_iges(tmp_path, ext):
    import cadquery as cq

    src = geomio.BRep(cq.Workplane().box(1, 2, 3))
    out = roundtrip(tmp_path, src, ext)
    assert out.model.val().BoundingBox().zlen == pytest.approx(3)


def test_dxf(tmp_path):
    src = geomio.LineMesh(np.eye(3), np.array([[0, 2], [2, 1]]))
    doc = roundtrip(tmp_path, src, "dxf")
    out = roundtrip(tmp_path, doc, "dxf")
    assert [e.kind for e in out.entities] == ["LINE", "LINE"]
    np.testing.assert_allclose(out.entities[0].group(10)[0], src.vertices[0])


@pytest.mark.parametrize("shape", [(3,), (2, 3)])
def test_3dm(tmp_path, shape):
    data = geomio.NURBS(
        np.random.default_rng(1).random((*shape, 3)),
        np.linspace(1, 2, np.prod(shape)).reshape(shape),
        tuple(n - 1 for n in shape),
        tuple(np.repeat([0.0, 1.0], n) for n in shape),
    )
    out = roundtrip(tmp_path, data, "3dm")
    np.testing.assert_allclose(out.control_points, data.control_points)
    np.testing.assert_allclose(out.weights, data.weights)


@pytest.mark.parametrize(
    "cls,leaves",
    [
        (geomio.Quadtree, {(1, 1, 1), (2, 0, 1)}),
        (geomio.Octree, {(1, 1, 1, 1), (2, 0, 1, 1)}),
    ],
)
def test_htg(tmp_path, cls, leaves):
    grid = cls(sorted(leaves), size=3.5)
    out = roundtrip(tmp_path, grid, "htg")
    assert isinstance(out, cls) and out.size == grid.size
    np.testing.assert_array_equal(out.leaves, grid.leaves)


@pytest.mark.parametrize("ext", ["bt", "ot"])
def test_octomap(tmp_path, ext):
    tree = geomio.OccupancyOctree(
        [[16, 32768, 32773, 32778], [4, 1, 2, 3]], [0.85, -0.3], 0.2
    )
    out = roundtrip(tmp_path, tree, ext)
    order = out.leaves[:, 0].argsort()[::-1]
    np.testing.assert_array_equal(out.leaves[order], tree.leaves)
    np.testing.assert_array_equal(out.log_odds[order] > 0, tree.log_odds > 0)
    if ext == "ot":
        np.testing.assert_allclose(out.log_odds[order], tree.log_odds)
    assert out.resolution == pytest.approx(0.2)


def test_binvox(tmp_path):
    grid = geomio.VoxelGrid([[1, 2, 3]], 0.5, [0, 1, 2])
    out = roundtrip(tmp_path, grid, "binvox")
    np.testing.assert_array_equal(out.indices, grid.indices)
    np.testing.assert_allclose(out.origin, grid.origin)
    assert out.voxel_size == 0.5


def test_sparse_binvox(tmp_path):
    cells = {(0, 0, 0), (0, 1, 0), (75, 75, 75), *((x, 4, 7) for x in range(75))}
    out = roundtrip(tmp_path, geomio.VoxelGrid(sorted(cells), 0.25), "binvox")
    assert set(map(tuple, out.indices)) == cells


@pytest.mark.parametrize(
    "ext",
    [
        "vti",
        "vtk",
        "npy",
        "npz",
        "h5",
        "hdf5",
        "nc",
        "nrrd",
        "nhdr",
        "mha",
        "mhd",
        "nii",
        "nii.gz",
        "tif",
        "tiff",
    ],
)
def test_fields(tmp_path, ext):
    grid = geomio.UniformGrid(
        (4, 5, 6), origin=(-1.0, 3.0, 0.0), spacing=(0.2, 0.3, 0.4)
    )
    obj = geomio.SampledField(
        grid, np.arange(120, dtype=np.uint16).reshape(grid.shape), kind="density"
    )
    out = roundtrip(tmp_path, obj, ext)
    np.testing.assert_array_equal(out.values, obj.values)
    if ext not in ("npy", "tif", "tiff"):
        np.testing.assert_allclose(out.grid.spacing, obj.grid.spacing, atol=1e-6)
        np.testing.assert_allclose(out.grid.origin, grid.origin, atol=1e-6)


@pytest.mark.parametrize("ext", ["vti", "npz", "nrrd", "mha", "nii.gz"])
def test_vector_field(tmp_path, ext):
    grid = geomio.UniformGrid(
        (4, 5, 6), origin=(3.0, 2.0, 1.0), spacing=(0.5, 1.0, 1.5), association="point"
    )
    values = np.arange(360, dtype=np.float32).reshape((*grid.shape, 3))
    out = roundtrip(tmp_path, geomio.SampledField(grid, values, "vector"), ext)
    np.testing.assert_array_equal(out.values, values)
    assert out.kind == "vector"
    np.testing.assert_allclose(out.grid.origin, grid.origin)


@pytest.mark.parametrize("ext", ["vtr", "vts"])
def test_structured(tmp_path, ext):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk

    if ext == "vtr":
        native = vtk.vtkRectilinearGrid()
        for axis in "XYZ":
            getattr(native, f"Set{axis}Coordinates")(
                numpy_to_vtk(np.arange(3.0), deep=True)
            )
    else:
        native = vtk.vtkStructuredGrid()
        points = vtk.vtkPoints()
        points.SetData(
            numpy_to_vtk(
                np.indices((3, 3, 3)).reshape(3, -1).T.astype(float), deep=True
            )
        )
        native.SetPoints(points)
    native.SetDimensions(3, 3, 3)
    out = roundtrip(tmp_path, geomio.from_vtk(native), ext)
    assert geomio.to_vtk(out).GetNumberOfCells() == 8


def test_uniform(tmp_path):
    grid = geomio.UniformGrid((3, 4, 5), spacing=(1, 2, 3), origin=(-1, 0, 3))
    out = roundtrip(tmp_path, grid, "vti")
    assert out.shape == grid.shape
    np.testing.assert_array_equal(out.spacing, grid.spacing)
    np.testing.assert_array_equal(out.origin, grid.origin)


def test_mixed_cells(tmp_path):
    xyz = np.vstack([np.zeros(3), np.eye(3)])
    mesh = geomio.UnstructuredMesh(
        xyz,
        [
            geomio.CellBlock("tetra", [[0, 1, 2, 3]]),
            geomio.CellBlock("triangle", [[0, 1, 2]]),
        ],
        {"pressure": np.arange(4.0)},
    )
    out = roundtrip(tmp_path, mesh, "vtu")
    assert [b.kind for b in out.blocks] == ["tetra", "triangle"]
    np.testing.assert_array_equal(out.vertex_attributes["pressure"], np.arange(4.0))


def test_las_extra(tmp_path):
    from pyproj import CRS

    cloud = np.eye(3)
    confidence = np.array([0.5, 0.8, 0.6], dtype="f4")
    data = geomio.PointCloud(
        cloud, {"confidence": confidence}, metadata={"crs": "EPSG:4326"}
    )
    out = roundtrip(tmp_path, data, "laz")
    assert CRS.from_wkt(out.metadata["crs"]).to_epsg() == 4326
    np.testing.assert_array_equal(out.attributes["confidence"], confidence)


@pytest.mark.parametrize("ext", ["npz", "vti", "mha", "nrrd", "nii.gz", "h5", "nc"])
def test_oriented_field(tmp_path, ext):
    direction = (0.0, -1.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)
    grid = geomio.UniformGrid((2, 3, 4), origin=(1.0, -3.0, 4.0), direction=direction)
    src = geomio.SampledField(
        grid, np.arange(24, dtype="f4").reshape(grid.shape), "sdf"
    )
    out = roundtrip(tmp_path, src, ext)
    np.testing.assert_allclose(out.grid.direction, grid.direction, atol=1e-6)
    np.testing.assert_allclose(out.grid.origin, grid.origin, atol=1e-6)
    np.testing.assert_array_equal(src.values, out.values)
