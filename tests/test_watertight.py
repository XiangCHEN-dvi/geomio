from pathlib import Path

import numpy as np
import pytest

import geomio as g

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def cube():
    return g.convert(g.VoxelGrid([[0, 0, 0]]), g.TriangleMesh)


def test_reference_surfaces():
    assert not g.read(ASSETS / "stanford_bunny.ply").is_watertight()
    assert g.read(ASSETS / "stanford_armadillo.ply").is_watertight()


def test_triangle_soup_and_open_face():
    box = cube()
    xyz = box.vertices[box.faces].reshape(-1, 3)
    ids = np.arange(len(xyz)).reshape(-1, 3)
    soup = g.TriangleMesh(xyz, ids)
    assert soup.is_watertight()
    assert len(soup.vertices) == 36
    assert g.convert(soup, "field", kind="occupancy", voxel_size=0.25).values.any()
    opened = g.TriangleMesh(xyz, ids[:-1])
    assert not opened.is_watertight()
    for kind in ("sdf", "occupancy"):
        with pytest.raises(ValueError, match="watertight"):
            g.convert(opened, "field", kind=kind, voxel_size=0.25)


def test_invalid_faces():
    mesh = cube()
    assert not g.TriangleMesh(mesh.vertices, mesh.faces[:0]).is_watertight()
    assert not g.TriangleMesh(mesh.vertices, [[0, 1, 2], [2, 1, 0]]).is_watertight()
    assert not g.TriangleMesh(
        mesh.vertices, np.vstack((mesh.faces, mesh.faces[0]))
    ).is_watertight()
    flat = g.TriangleMesh(
        [[0, 0, 0], [1, 0, 0], [2, 0, 0], [0, 0, 1]],
        [[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]],
    )
    assert not flat.is_watertight()


@pytest.mark.parametrize("offset,expected", [(1, False), (0.4, False), (2, True)])
def test_pair_of_shells(offset, expected):
    box = cube()
    mesh = g.TriangleMesh(
        np.vstack((box.vertices, box.vertices + offset)),
        np.vstack((box.faces, box.faces + len(box.vertices))),
    )
    assert mesh.is_watertight() is expected


def test_partitioned_intersection():
    box = cube()
    offsets = np.zeros((64, 3))
    offsets[:, 0] = np.arange(64) * 2
    faces = (box.faces + np.arange(64)[:, None, None] * 8).reshape(-1, 3)
    for shift, expected in [(0, True), (1.5, False)]:
        offsets[31] = [62 + shift, shift / 4, shift / 4]
        points = (box.vertices + offsets[:, None, :]).reshape(-1, 3)
        assert g.TriangleMesh(points, faces).is_watertight() is expected


def test_volume_boundaries():
    for other, expected in [([1, 0, 0], True), ([1, 1, 0], False), ([1, 1, 1], False)]:
        volume = g.convert(g.VoxelGrid([[0, 0, 0], other]), g.VolumeMesh)
        assert volume.is_watertight() is expected
        assert g.convert(volume, g.UnstructuredMesh).is_watertight() is expected
    nonmanifold = g.VolumeMesh(
        np.vstack((np.eye(3), -np.eye(3))), [[0, 1, 2, 3], [0, 1, 2, 4], [0, 1, 2, 5]]
    )
    assert not nonmanifold.is_watertight()


def test_unstructured():
    box = cube()
    assert g.convert(box, g.UnstructuredMesh).is_watertight()
    assert not g.UnstructuredMesh(box.vertices, ()).is_watertight()
    line = g.CellBlock("line", [[0, 1]])
    assert not g.UnstructuredMesh(box.vertices, [line]).is_watertight()
    pyramid = g.CellBlock("pyramid", [[0, 1, 2, 3, 4]])
    quad = g.CellBlock("quad", [[0, 1, 2, 3]])
    points = [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0.5, 0.5, 1]]
    sides = g.CellBlock("triangle", [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
    assert g.UnstructuredMesh(points, [quad, sides]).is_watertight()
    assert g.UnstructuredMesh(points, [pyramid, quad, line]).is_watertight()
    with pytest.raises(NotImplementedError):
        g.UnstructuredMesh(
            points, [g.CellBlock("polygon", [[0, 1, 2, 3]])]
        ).is_watertight()


def test_cad_shells():
    import cadquery as cq

    box = cq.Workplane().box(1, 1, 1)
    assert g.BRep(box).is_watertight()
    assert g.BRep(box.shells()).is_watertight()
    assert g.BRep(box.faces()).is_watertight()
    assert g.BRep(cq.Workplane().sphere(1)).is_watertight()
    assert not g.BRep(box.faces().first()).is_watertight()
    assert not g.BRep(box.edges()).is_watertight()
    assert not g.BRep(cq.Workplane()).is_watertight()
    assert g.convert(cube(), g.BRep).is_watertight()
    assert not g.BRep(
        box.newObject([box.val(), box.faces().first().val()])
    ).is_watertight()


def test_rhino_brep():
    import rhino3dm as r

    sphere = r.Sphere(r.Point3d(0, 0, 0), 1)
    assert g.BRep(r.Brep.CreateFromSphere(sphere)).is_watertight()
    assert not g.BRep(
        r.Brep.CreateFromCylinder(r.Cylinder(r.Circle(1), 1), False, False)
    ).is_watertight()
