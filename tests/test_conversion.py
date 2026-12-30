import numpy as np
import pytest

import geomio


def test_sparse_point_limit():
    field = geomio.SparseField(geomio.SparseGrid([[0, 0, 0], [100, 0, 0]]), [1, 2])
    with pytest.raises(ValueError, match="max_cells=1"):
        geomio.convert(field, geomio.PointCloud, max_cells=1)
    assert len(geomio.convert(field, geomio.PointCloud, max_cells=2).positions) == 2


def signed_volume(mesh):
    a, b, c = mesh.vertices[mesh.faces].transpose(1, 0, 2)
    return (np.cross(a, b) * c).sum() / 6


def test_points_and_gaussians():
    obj = geomio.PointCloud(
        [[-0.1, 0, 0], [0.1, 0, 0], [0.2, 0, 0]], {"colors": np.eye(3)}
    )
    splats = geomio.convert(obj, geomio.GaussianSplat, scale=0.3, opacity=0.4)
    assert geomio.convert(splats, "point") is splats
    cloud = geomio.convert(splats, geomio.PointCloud)
    np.testing.assert_allclose(cloud.colors, obj.colors, atol=1e-7)
    np.testing.assert_allclose(cloud.attributes["opacity"], 0.4)
    for source in (obj, splats):
        opts = {"voxel_size": 1, "origin": [0, 0, 0]}
        vox = geomio.convert(source, "grid", **opts)
        np.testing.assert_array_equal(vox.indices, [[-1, 0, 0], [0, 0, 0]])
        np.testing.assert_allclose(vox.colors, [[1, 0, 0], [0, 0.5, 0.5]], atol=1e-7)
        np.testing.assert_allclose(geomio.convert(vox, "point").positions, vox.centers)
        assert geomio.convert(source, "field", **opts).values.sum() == 2
        assert len(geomio.convert(source, geomio.SparseField, **opts).values) == 2
        assert len(geomio.convert(source, geomio.Octree, **opts).leaves) == 2


def test_sampling():
    mesh = geomio.TriangleMesh(
        [[0, 0, 0], [1, 0, 0], [0, 1, 0], [2, 0, 0], [5, 0, 0], [2, 1, 0]],
        [[0, 1, 2], [3, 4, 5]],
        {
            "colors": np.vstack((np.eye(3), np.eye(3))),
            "normals": np.tile([0, 0, 2], (6, 1)),
        },
    )
    obj = geomio.convert(mesh, "point", number_of_points=5000, seed=1)
    assert obj.positions.shape == (5000, 3)
    assert (obj.positions[:, 0] >= 2).mean() == pytest.approx(0.75, abs=0.025)
    np.testing.assert_allclose(obj.colors.sum(axis=1), 1.0)
    np.testing.assert_allclose(obj.normals[:, 2], 1.0)
    np.testing.assert_allclose(
        obj.positions,
        geomio.convert(
            mesh, geomio.PointCloud, number_of_points=5000, seed=1
        ).positions,
    )
    np.testing.assert_array_equal(
        geomio.convert(mesh, "point", method="vertices").positions, mesh.vertices
    )
    with pytest.raises(ValueError, match="area"):
        geomio.convert(geomio.TriangleMesh(np.zeros((3, 3)), [[0, 1, 2]]), "point")


def test_target_and_threshold_validation():
    grid = geomio.UniformGrid((1, 1, 3))
    field = geomio.SampledField(grid, np.array([[[-1.0, 0.0, 1.0]]]), "sdf")
    assert geomio.convert(field, geomio.SampledField) is field
    with pytest.raises(TypeError, match="concrete"):
        geomio.convert(field, geomio.Grid)
    with pytest.raises(ValueError, match="threshold"):
        geomio.convert(field, "grid", threshold=np.nan)
    np.testing.assert_array_equal(
        geomio.convert(field, "grid", threshold=-0.1).indices, [[0, 0, 0]]
    )


def test_voxels_to_mesh_and_field():
    vox = geomio.VoxelGrid(
        [[-1, 0, 0], [0, 0, 0]], 0.5, [2, 4, 6], [[1, 0, 0], [0, 1, 0]]
    )
    volume = geomio.convert(vox, geomio.VolumeMesh)
    assert volume.vertices.shape == (12, 3)
    mesh = geomio.convert(vox, "mesh")
    assert len(mesh.faces) == 20
    assert len(mesh.face_attributes["colors"]) == 20
    assert signed_volume(mesh) == pytest.approx(0.25)
    assert signed_volume(geomio.convert(volume, geomio.TriangleMesh)) == pytest.approx(
        0.25
    )
    occ = geomio.convert(vox, "field")
    assert occ.kind == "occupancy"
    np.testing.assert_allclose(geomio.convert(occ, "grid").centers, vox.centers)
    sparse = geomio.convert(vox, geomio.SparseGrid)
    np.testing.assert_allclose(
        geomio.convert(sparse, geomio.VoxelGrid).centers, vox.centers
    )
    assert isinstance(geomio.convert(sparse, "field"), geomio.SparseField)
    assert len(geomio.convert(sparse, "mesh").faces) == 20
    octree = geomio.convert(vox, geomio.Octree)
    np.testing.assert_allclose(
        geomio.convert(octree, geomio.VoxelGrid).centers, vox.centers
    )


def test_trees():
    tree = geomio.Octree([[1, 0, 0, 0], [2, 3, 3, 3]], size=4)
    np.testing.assert_allclose(
        geomio.convert(tree, "point").positions, [[1, 1, 1], [3.5, 3.5, 3.5]]
    )
    assert len(geomio.convert(tree, geomio.VoxelGrid).indices) == 9
    assert signed_volume(geomio.convert(tree, "mesh")) == pytest.approx(9)
    assert len(geomio.convert(tree, geomio.VolumeMesh).cells) == 9
    with pytest.raises(ValueError, match="max_cells"):
        geomio.convert(tree, geomio.VoxelGrid, max_cells=8)
    quad = geomio.Quadtree([[1, 1, 0]], size=2)
    assert len(geomio.convert(quad, "mesh").faces) == 2
    np.testing.assert_allclose(geomio.convert(quad, "point").positions, [[1.5, 0.5, 0]])
    occ = geomio.OccupancyOctree([[16, 32768, 32768, 32768]], [-1.0], 0.25)
    cloud = geomio.convert(occ, "point")
    np.testing.assert_allclose(cloud.positions, [[0.125] * 3])
    assert cloud.attributes["log_odds"][0] == -1


def test_adaptive_points():
    grid = geomio.AdaptiveGrid(
        ([0.0, 1.0, 3.0], [0.0, 2.0], [0.0]),
        [[0, 0], [1, 5]],
        [[1, 2, 3, 4]] + [[-1] * 4] * 5,
        [0, 1, 0, 0, 0, 0],
        2,
        cell_attributes={"temp": np.arange(6.0)},
    )
    cloud = geomio.convert(grid, "point")
    np.testing.assert_allclose(
        cloud.positions, [[0.75, 0.5, 0], [0.25, 1.5, 0], [0.75, 1.5, 0], [2, 1, 0]]
    )
    np.testing.assert_array_equal(cloud.attributes["temp"], [2, 3, 4, 5])


def test_sparse_surface():
    grid = geomio.SparseGrid([[-5, 3, 4]], [1.0, 2.0, 3.0])
    field = geomio.SparseField(grid, [1.0])
    mesh = geomio.convert(field, "mesh", level=0.5)
    np.testing.assert_allclose(mesh.vertices.mean(axis=0), grid.centers[0])
    np.testing.assert_allclose(np.ptp(mesh.vertices, axis=0), grid.spacing)
    assert signed_volume(mesh) > 0


def test_indexed():
    tet = geomio.VolumeMesh(
        np.vstack((np.zeros(3), np.eye(3))),
        [[1, 0, 2, 3]],
        cell_attributes={"region": [8]},
    )
    surface = geomio.convert(tet, geomio.TriangleMesh)
    assert signed_volume(surface) == pytest.approx(1 / 6)
    np.testing.assert_array_equal(surface.face_attributes["region"], [8] * 4)
    edges = geomio.convert(surface, geomio.LineMesh)
    assert len(edges.cells) == 6
    for src in (edges, surface, tet):
        mesh = geomio.convert(src, geomio.UnstructuredMesh)
        restored = geomio.convert(mesh, type(src))
        np.testing.assert_array_equal(src.cells, restored.cells)
        np.testing.assert_allclose(
            geomio.convert(mesh, "point").positions, src.vertices
        )


def test_structured():
    grid = geomio.UniformGrid(
        (2, 3, 4), [1, 2, 3], [10, 20, 30], cell_attributes={"temp": np.arange(24.0)}
    )
    points = geomio.convert(grid, "point")
    np.testing.assert_allclose(
        points.positions[:3], [[10.5, 21, 31.5], [11.5, 21, 31.5], [10.5, 23, 31.5]]
    )
    field = geomio.convert(grid, "field")
    assert field.values[1, 1, 0] == 3
    assert geomio.convert(field, geomio.UniformGrid) is grid
    rect = geomio.convert(grid, geomio.RectilinearGrid)
    curved = geomio.convert(rect, geomio.StructuredGrid)
    for obj in (grid, rect, curved):
        mesh = geomio.convert(obj, "mesh")
        assert mesh.cells.shape == (24, 8)
        np.testing.assert_allclose(
            mesh.vertices[mesh.cells].mean(axis=1), points.positions
        )
        np.testing.assert_array_equal(mesh.cell_attributes["temp"], np.arange(24.0))
    np.testing.assert_allclose(
        geomio.convert(curved, "point").positions,
        geomio.convert(rect, "point").positions,
    )


def test_dense_sparse():
    grid = geomio.SparseGrid([[-1, 0, 0], [2, 0, 0]], [0.5, 1, 2])
    sparse = geomio.SparseField(
        grid, [[1.0, 2, 3], [4.0, 5, 6]], background=[-1.0, -2, -3]
    )
    dense = geomio.convert(sparse, geomio.SampledField)
    assert dense.kind == "vector"
    np.testing.assert_allclose(dense.values[1, 0, 0], sparse.background)
    restored = geomio.convert(
        dense, geomio.SparseField, background=sparse.background, active_only=True
    )
    np.testing.assert_allclose(restored.values, sparse.values)
    np.testing.assert_allclose(restored.grid.centers, grid.centers)
    with pytest.raises(ValueError, match="max_cells"):
        geomio.convert(sparse, geomio.SampledField, max_cells=3)
    with pytest.raises(ValueError, match="scalar"):
        geomio.convert(dense, "grid")


def test_field_rotation_and_level():
    grid = geomio.UniformGrid(
        (3, 4, 5),
        spacing=[2, 3, 4],
        origin=[10, 20, 30],
        direction=[[0, -1, 0], [1, 0, 0], [0, 0, 1]],
    )
    sdf = geomio.SampledField(grid, np.indices(grid.shape)[0] - 0.5, "sdf")
    occ = geomio.convert(sdf, "field", kind="occupancy")
    udf = geomio.convert(sdf, geomio.SampledField, kind="udf")
    np.testing.assert_allclose(udf.values, np.abs(sdf.values))
    tsdf = geomio.convert(sdf, "field", kind="tsdf", truncation=0.75)
    np.testing.assert_allclose(tsdf.values, np.clip(sdf.values, -0.75, 0.75))
    with pytest.raises(ValueError, match="truncation"):
        geomio.convert(sdf, "field", kind="tsdf")
    assert occ.grid is grid and occ.values.sum() == 20
    points = geomio.convert(sdf, "point")
    np.testing.assert_allclose(points.positions[0], [8.5, 21, 32])
    np.testing.assert_allclose(points.attributes["values"][:3], [-0.5, 0.5, 1.5])
    surface = geomio.convert(sdf, "mesh")
    np.testing.assert_allclose(surface.vertices[:, 1], 22)
    with pytest.raises(ValueError, match="axis-aligned"):
        geomio.convert(sdf, "grid")
    with pytest.raises(ValueError, match="No isosurface"):
        geomio.convert(sdf, "mesh", level=42)


def test_open_mesh_to_faceted_brep():
    mesh = geomio.TriangleMesh(
        [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], [[0, 1, 2], [0, 2, 3]]
    )
    brep = geomio.convert(mesh, "cad")
    assert isinstance(brep, geomio.BRep)
    shape = brep.workplane().val()
    assert shape.isValid() and shape.Area() == pytest.approx(1)
    assert len(shape.Faces()) == 2 and len(shape.Edges()) == 5
    assert len(shape.Vertices()) == 4
    assert all(face.geomType() == "PLANE" for face in shape.Faces())
    restored = geomio.convert(brep, geomio.TriangleMesh)
    assert len(restored.cells) == 2
    np.testing.assert_allclose(np.ptp(restored.vertices, axis=0), [1, 1, 0])


def test_closed_mesh_to_faceted_brep():
    cube = geomio.convert(geomio.VoxelGrid([[0, 0, 0]]), "mesh")
    shape = geomio.convert(cube, geomio.BRep).workplane().val()
    assert shape.isValid() and shape.Area() == pytest.approx(6)
    assert len(shape.Faces()) == 12 and len(shape.Edges()) == 18
    assert not shape.Solids()


@pytest.mark.parametrize("height", [0, 1e-10])
def test_degenerate_mesh_to_brep(height):
    mesh = geomio.TriangleMesh([[0, 0, 0], [1, 0, 0], [2, height, 0]], [[0, 1, 2]])
    with pytest.raises(ValueError, match="Degenerate"):
        geomio.convert(mesh, geomio.BRep)


def test_empty_mesh_to_brep():
    mesh = geomio.TriangleMesh(np.empty((0, 3)), np.empty((0, 3), dtype=int))
    with pytest.raises(ValueError, match="at least one triangle"):
        geomio.convert(mesh, "cad")


def test_brep_to_distance_and_back():
    import cadquery as cq

    brep = geomio.BRep(cq.Workplane().box(1, 1, 1))
    mesh = geomio.convert(brep, "mesh")
    assert signed_volume(mesh) == pytest.approx(1)
    assert (
        len(geomio.convert(brep, "point", number_of_points=32, seed=0).positions) == 32
    )
    sdf = geomio.convert(mesh, "field", voxel_size=0.25)
    assert sdf.kind == "sdf" and sdf.grid.shape == (6, 6, 6)
    assert sdf.values[2, 2, 2] == pytest.approx(-0.375)
    assert sdf.values[0, 2, 2] == pytest.approx(0.125)
    soup = geomio.TriangleMesh(
        mesh.vertices[mesh.faces].reshape(-1, 3),
        np.arange(mesh.faces.size).reshape(-1, 3),
    )
    np.testing.assert_allclose(
        geomio.convert(soup, "field", grid=sdf.grid).values, sdf.values, atol=1e-6
    )
    occ = geomio.convert(mesh, geomio.SampledField, kind="occupancy", grid=sdf.grid)
    np.testing.assert_array_equal(occ.values, sdf.values <= 0)
    for src in (occ, sdf):
        surface = geomio.convert(src, "mesh")
        assert 0.8 < signed_volume(surface) < 1.1
    tri = geomio.TriangleMesh(np.eye(3), [[0, 1, 2]])
    with pytest.raises(ValueError, match="watertight"):
        geomio.convert(tri, "field", grid=sdf.grid)
    assert geomio.convert(tri, "field", kind="udf", grid=sdf.grid).values.min() >= 0


def test_cad_sampling(tmp_path):
    curve = geomio.NURBS(
        [[0, 0, 0], [1, 1, 0], [2, 0, 0]], [1, 2, 1], (2,), ([0, 0, 0, 1, 1, 1],)
    )
    line = geomio.convert(curve, "mesh", resolution=3)
    np.testing.assert_allclose(line.vertices[1], [1, 2 / 3, 0])
    assert len(line.cells) == 2
    line.write(tmp_path / "line.dxf")
    assert len(geomio.convert(geomio.read(tmp_path / "line.dxf"), "mesh").cells) == 2
    surf = geomio.NURBS(
        [[[0, 0, 0], [0, 1, 0]], [[1, 0, 0], [1, 1, 0]]],
        np.ones((2, 2)),
        (1, 1),
        ([0, 0, 1, 1],) * 2,
    )
    assert geomio.convert(surf, "point", resolution=3).positions.shape == (9, 3)
    assert geomio.convert(surf, "mesh", resolution=3).faces.shape == (8, 3)
