from pathlib import Path
from struct import pack

import numpy as np
import pytest

import geomio

ASSETS = Path(__file__).resolve().parents[1] / "assets"


@pytest.mark.parametrize("x,scale", [(1e40, 1), (0, 1e-50), (0, 1e40)])
def test_splat_float32_range(tmp_path, x, scale):
    cloud = geomio.PointCloud([[x, 0, 0]])
    splat = geomio.convert(cloud, geomio.GaussianSplat, scale=scale)
    path = tmp_path / "range.splat"
    path.write_bytes(b"original")
    with pytest.raises(ValueError, match="float32"):
        splat.write(path)
    assert path.read_bytes() == b"original"


@pytest.mark.parametrize(
    "keys",
    [("red", "green", "blue"), ("nx", "ny", "nz"), ("opacity", "scale_0", "rot_0")],
)
def test_ply_reserved_groups(tmp_path, keys):
    path = tmp_path / "cloud.ply"
    cloud = geomio.PointCloud([[1, 2, 3]], {k: [1.0] for k in keys})
    with pytest.raises(ValueError, match="Reserved PLY"):
        cloud.write(path)
    assert not path.exists()
    single = geomio.PointCloud([[1, 2, 3]], {keys[0]: [0.25]})
    single.write(path)
    np.testing.assert_array_equal(geomio.read(path).attributes[keys[0]], [0.25])


def test_vox_chunks(tmp_path):
    path = tmp_path / "plain.vox"
    size = pack("<4s5I", b"SIZE", 12, 0, 1, 1, 1)
    data = pack("<4sIII4B", b"XYZI", 8, 0, 1, 0, 0, 0, 1)

    def save(chunks):
        path.write_bytes(
            pack("<4sI4sII", b"VOX ", 150, b"MAIN", 0, len(chunks)) + chunks
        )

    save(size + data)
    np.testing.assert_equal(geomio.read(path).colors, [[1.0, 1.0, 1.0]])
    save((size + data) * 2)
    with pytest.raises(NotImplementedError, match="single-model"):
        geomio.read(path)
    save(size + data[:-1])
    with pytest.raises(ValueError, match="chunk length"):
        geomio.read(path)


@pytest.fixture(scope="module")
def bunny():
    return geomio.read(ASSETS / "stanford_bunny.ply")


@pytest.mark.parametrize("suffix", ["stl", "obj", "PLY", "off", "gltf", "glb"])
def test_mesh_roundtrip(bunny, tmp_path, suffix):
    path = tmp_path / f"bunny.{suffix}"
    bunny.write(path)
    result = geomio.read(path)
    assert isinstance(result, geomio.TriangleMesh)
    assert (result.geotype, result.representation) == ("mesh", "triangle_mesh")
    assert len(result.faces) == len(bunny.faces)
    np.testing.assert_allclose(
        result.vertices.max(axis=0), bunny.vertices.max(axis=0), atol=1e-6
    )


@pytest.mark.parametrize("suffix", ["brep", "step", "iges"])
def test_mesh_to_cad_file(tmp_path, suffix):
    mesh = geomio.TriangleMesh([[0, 0, 0], [2, 0, 0], [0, 1, 0]], [[0, 1, 2]])
    path = tmp_path / f"facet.{suffix}"
    mesh.write(path)
    result = geomio.read(path)
    assert isinstance(result, geomio.BRep)
    assert result.workplane().val().Area() == pytest.approx(1)


@pytest.mark.parametrize("suffix", ["stp", "STEP", "brep"])
def test_brep_roundtrip(tmp_path, suffix):
    part = geomio.read(ASSETS / "nist_ctc_01.stp")
    path = tmp_path / f"nist_ctc_01.{suffix}"
    part.write(path)
    result = geomio.read(path)
    assert isinstance(result, geomio.BRep)
    assert (result.geotype, result.representation) == ("cad", "brep")
    # CTC-01 includes reference curves in addition to the solid.
    (solid,) = result.workplane().solids().vals()
    assert solid.isValid()
    assert len(solid.Faces()) == 139
    assert solid.Volume() == pytest.approx(part.workplane().solids().val().Volume())


@pytest.mark.parametrize("suffix", ["xyz", "xyzn", "xyzrgb", "pcd", "pts", "ply"])
def test_cloud_roundtrip(tmp_path, suffix):
    cloud = geomio.PointCloud(
        [[1, 2, 3], [4, 5, 6]],
        {"colors": [[1, 0, 0], [0, 1, 0]], "normals": [[0, 0, 1], [1, 0, 0]]},
    )
    path = tmp_path / f"cloud.{suffix}"
    cloud.write(path)
    result = geomio.read(path)
    assert isinstance(result, geomio.PointCloud)
    assert (result.geotype, result.representation) == ("point", "point_cloud")
    np.testing.assert_allclose(result.positions, cloud.positions)
    if suffix in ("xyzn", "ply", "pcd"):
        np.testing.assert_allclose(result.normals, cloud.normals)
    if suffix in ("xyzrgb", "ply", "pcd", "pts"):
        np.testing.assert_allclose(result.colors, cloud.colors)


def occupied(grid):
    colors = grid.colors if grid.colors is not None else np.zeros(grid.indices.shape)
    return {
        tuple(idx): tuple(np.rint(rgb * 255)) for idx, rgb in zip(grid.indices, colors)
    }


def test_vox_roundtrip(tmp_path, capsys):
    grid = geomio.read(ASSETS / "8x8x8.vox")
    assert isinstance(grid, geomio.VoxelGrid)
    assert (grid.geotype, grid.representation) == ("grid", "voxel_grid")
    assert isinstance(grid.indices, np.ndarray)
    cells = occupied(grid)
    assert len(cells) == len(grid.indices) == 8 + 12 * 6
    for xyz, color in cells.items():
        assert all(0 <= n <= 7 for n in xyz)
        free = [i for i, n in enumerate(xyz) if 0 < n < 7]
        assert len(free) <= 1
        assert color == tuple(255 if not free or i in free else 0 for i in range(3))
    path = tmp_path / "out.vox"
    grid.write(path)
    assert occupied(geomio.read(path)) == cells
    assert capsys.readouterr().out == ""


def test_vox_model_coordinates(tmp_path):
    # A translated scene node must not shift the model's local indices.
    transform = pack("<7i", 0, 0, 1, -1, -1, 1, 1) + pack(
        "<i2si5s", 2, b"_t", 5, b"4 5 6"
    )
    shape = pack("<5i", 1, 0, 1, 0, 0)
    chunks = (ASSETS / "8x8x8.vox").read_bytes()[20:]
    chunks += pack("<4sII", b"nTRN", len(transform), 0) + transform
    chunks += pack("<4sII", b"nSHP", len(shape), 0) + shape
    path = tmp_path / "scene.vox"
    path.write_bytes(pack("<4sI4sII", b"VOX ", 150, b"MAIN", 0, len(chunks)) + chunks)
    assert occupied(geomio.read(path)) == occupied(geomio.read(ASSETS / "8x8x8.vox"))


def test_conversions(bunny, tmp_path):
    grid = geomio.convert(bunny, "grid", voxel_size=0.005)
    path = tmp_path / "bunny.vox"
    bunny.write(path, voxel_size=0.005)
    assert occupied(geomio.read(path)) == occupied(grid)
    path = tmp_path / "bunny.pcd"
    bunny.write(path, number_of_points=512)
    points = geomio.read(path)
    assert len(points.positions) == 512
    assert len(geomio.convert(points, "grid").indices)


def test_reconstruction():
    cloud = np.random.default_rng(2).random((100, 3))
    mesh = geomio.convert(geomio.PointCloud(cloud), "mesh", alpha=0.5)
    assert len(mesh.faces)


def test_errors(bunny, tmp_path):
    with pytest.raises(ValueError, match="Unsupported format"):
        bunny.write(tmp_path / "out.unknown")
    with pytest.raises(FileNotFoundError):
        geomio.read(tmp_path / "missing.obj")
    with pytest.raises(NotImplementedError, match="mesh -> cad"):
        geomio.UnstructuredMesh(np.eye(3), ()).write(tmp_path / "out.step")
    with pytest.raises(ValueError, match="voxel_size"):
        bunny.write(tmp_path / "out.vox", voxel_size=0)
    with pytest.raises(OSError):
        bunny.write(tmp_path / "missing" / "out.obj")


def test_reject_gaussian_ply(tmp_path):
    path = tmp_path / "gaussian.ply"
    path.write_text(
        "ply\nformat ascii 1.0\nelement vertex 1\nproperty float opacity\n"
        "property float scale_0\nproperty float rot_0\nend_header\n"
    )
    with pytest.raises(NotImplementedError, match="Gaussian"):
        geomio.read(path)


@pytest.mark.parametrize("suffix", ["xyzn", "xyzrgb"])
def test_missing_attributes(tmp_path, suffix):
    cloud = [[0, 0, 0]]
    with pytest.raises(ValueError, match="requires"):
        geomio.PointCloud(cloud).write(tmp_path / f"points.{suffix}")


def test_vox_limits(tmp_path):
    ids = np.array([[x, 0, 0] for x in range(256)])
    grid = geomio.VoxelGrid(ids, colors=ids / 255)
    path = tmp_path / "limits.vox"
    with pytest.raises(ValueError, match="255 distinct colors"):
        grid.write(path)
    grid = geomio.VoxelGrid([[256, 0, 0]])
    with pytest.raises(ValueError, match="indices"):
        grid.write(path)
    assert not path.exists()


def test_import_without_backends():
    import subprocess
    import sys

    check_imports = (
        "import sys, geomio\n"
        "assert not {'cadquery', 'midvoxio', 'open3d', 'trimesh'} & sys.modules.keys()"
    )
    subprocess.run([sys.executable, "-c", check_imports], check=True)
