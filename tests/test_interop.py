"""Small independent fixtures for formats with read-only adapters."""

from struct import pack

import numpy as np
import pytest

import geomio


def _chunk(kind, payload):
    return pack("<HI", kind, len(payload) + 6) + payload


def test_3ds(tmp_path):
    vertices = _chunk(0x4110, pack("<H9f", 3, 0, 0, 0, 1, 0, 0, 0, 1, 0))
    faces = _chunk(0x4120, pack("<5H", 1, 0, 1, 2, 7))
    mesh = _chunk(0x4100, vertices + faces)
    path = tmp_path / "triangle.3ds"
    path.write_bytes(_chunk(0x4D4D, _chunk(0x3D3D, _chunk(0x4000, b"tri\0" + mesh))))
    assert len(geomio.read(path).cells) == 1


def test_amf(tmp_path):
    vertices = "".join(
        f"<vertex><coordinates><x>{x}</x><y>{y}</y><z>{z}</z></coordinates></vertex>"
        for x, y, z in np.eye(3)
    )
    path = tmp_path / "triangle.amf"
    path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?><amf unit="millimeter">'
        f'<object id="0"><mesh><vertices>{vertices}</vertices>'
        "<volume><triangle><v1>0</v1><v2>1</v2><v3>2</v3></triangle>"
        "</volume></mesh></object></amf>",
        encoding="utf-8",
    )
    assert len(geomio.read(path).cells) == 1


def test_fbx(tmp_path):
    path = tmp_path / "triangle.fbx"
    path.write_text(
        """; FBX 7.4.0 project file
FBXHeaderExtension:  {
    FBXHeaderVersion: 1003
    FBXVersion: 7400
}
Objects:  {
    Geometry: 100, "Geometry::Triangle", "Mesh" {
        Vertices: *9 { a: 0,0,0,1,0,0,0,1,0 }
        PolygonVertexIndex: *3 { a: 0,1,-3 }
    }
    Model: 200, "Model::Triangle", "Mesh" {
        Version: 232
    }
}
Connections:  {
    C: "OO",100,200
    C: "OO",200,0
}
""",
        encoding="ascii",
    )
    assert len(geomio.read(path).cells) == 1


@pytest.mark.parametrize("ext", ["spz", "ksplat"])
def test_compressed(tmp_path, ext):
    pytest.importorskip("gaussforge")
    rng = np.random.default_rng(14)
    n = 24
    q = rng.random((n, 4)) - 0.5
    q /= np.linalg.norm(q, axis=1)[:, None]
    a = geomio.GaussianSplat(
        rng.random((n, 3)),
        rng.random((n, 3)) * 0.8 + 0.1,
        q,
        rng.random(n),
        rng.random((n, 4, 3)) - 0.5,
    )
    path = tmp_path / f"compressed.{ext}"
    a.write(path)
    b = geomio.read(path)
    np.testing.assert_allclose(b.positions, a.positions, atol=0.001)
    np.testing.assert_allclose(b.scales, a.scales, rtol=0.04)
    np.testing.assert_allclose(b.opacity, a.opacity, atol=0.005)
    np.testing.assert_allclose(
        np.abs((a.rotations * b.rotations).sum(axis=1)), 1, atol=0.001
    )
    np.testing.assert_allclose(b.sh_coefficients, a.sh_coefficients, atol=0.075)


def test_crs(tmp_path):
    import laspy
    from pyproj import CRS

    las = laspy.create(point_format=7, file_version="1.4")
    las.header.add_crs(CRS.from_epsg(32630))
    las.xyz = np.array([[455100.67, 345622.5, 27.0], [455110.1, 345624.0, 26.0]])
    las.classification = [1, 2]
    las.write(tmp_path / "survey.laz")
    cloud = geomio.read(tmp_path / "survey.laz")
    cloud.write(tmp_path / "survey.las")
    out = laspy.read(tmp_path / "survey.las")
    assert out.header.parse_crs().to_epsg() == 32630
    np.testing.assert_array_equal(out.classification, [1, 2])
    np.testing.assert_allclose(las.xyz, out.xyz, rtol=0, atol=1e-6)


def test_polydata_edges_read_only_target(tmp_path):
    lines = geomio.LineMesh(np.eye(3), np.array([[0, 1]]))
    with pytest.raises(NotImplementedError, match="Read-only"):
        lines.write(tmp_path / "new.fbx")


def test_npy_no_pickle(tmp_path):
    path = tmp_path / "obj.npy"
    np.save(path, np.array([{}], dtype=object))
    with pytest.raises(ValueError):
        geomio.read(path)
