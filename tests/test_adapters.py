import numpy as np
import pytest

import geomio
from geomio import adapters


@pytest.mark.parametrize("backend", ["open3d", "trimesh", "meshio", "vtk"])
def test_triangle_interop(backend):
    to_native = getattr(adapters, "to_" + backend)
    from_native = getattr(adapters, "from_" + backend)
    assert to_native is getattr(geomio, "to_" + backend)
    assert from_native is getattr(geomio, "from_" + backend)
    src = geomio.TriangleMesh(np.eye(3), [[0, 1, 2]])
    out = from_native(to_native(src))
    assert isinstance(out, geomio.TriangleMesh)
    np.testing.assert_allclose(out.vertices, src.vertices)
    np.testing.assert_array_equal(out.faces, src.faces)


def test_meshio_attributes_and_ownership():
    mesh = geomio.UnstructuredMesh(
        np.eye(3),
        (
            geomio.CellBlock("line", [[0, 1]], {"id": [3]}, {"boundary": [0]}),
            geomio.CellBlock("triangle", [[0, 1, 2]], {"id": [4]}),
            geomio.CellBlock("line", [[2, 0]], {"id": [5]}, {"boundary": [0]}),
        ),
        vertex_attributes={"pressure": [1.0, 2.0, 3.0]},
        vertex_sets={"wall": [0, 1]},
        field_data={"region": [1, 2]},
    )
    native = geomio.to_meshio(mesh)
    out = geomio.from_meshio(native)
    shared = geomio.from_meshio(native, copy=False)
    native.points[0, 0] = 33
    native.cells[0].data[0, 0] = 2
    native.point_data["pressure"][0] = 17
    native.cell_data["id"][1][0] = 99
    assert shared.vertices[0, 0] == 33
    for model in (mesh, out):
        assert model.vertices[0, 0] == 1
        assert model.blocks[0].indices[0, 0] == 0
        assert model.vertex_attributes["pressure"][0] == 1
        assert [b.kind for b in model.blocks] == ["line", "triangle", "line"]
        assert [b.attributes["id"][0] for b in model.blocks] == [3, 4, 5]
        np.testing.assert_array_equal(model.blocks[0].sets["boundary"], [0])
        np.testing.assert_array_equal(model.vertex_sets["wall"], [0, 1])
        np.testing.assert_array_equal(model.field_data["region"], [1, 2])


def test_meshio_2d_points():
    import meshio

    native = meshio.Mesh([[1.0, 2.0], [3.0, 4.0]], [("line", [[0, 1]])])
    out = geomio.from_meshio(native)
    assert isinstance(out, geomio.LineMesh)
    np.testing.assert_array_equal(out.vertices, [[1, 2, 0], [3, 4, 0]])
    with pytest.raises(TypeError):
        geomio.to_meshio(geomio.PointCloud(np.eye(3)))
