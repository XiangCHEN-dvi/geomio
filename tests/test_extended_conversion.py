"""Geometry invariants for the direct conversion routes."""

from dataclasses import replace

import numpy as np
import pytest

import geomio as g


def area(mesh):
    a, b, c = mesh.vertices[mesh.cells].transpose(1, 0, 2)
    return np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2


@pytest.mark.parametrize("association", ["point", "cell"])
def test_regular_grid_roundtrip(association):
    grid = g.UniformGrid(
        (3, 4, 5),
        [0.5, 1, 2],
        [10, 20, 30],
        np.diag([-1, 1, 1]),
        association,
        **{association + "_attributes": {"id": np.arange(60)}},
    )
    rect = g.convert(grid, g.RectilinearGrid)
    structured = g.convert(rect, g.StructuredGrid)
    for mid in (rect, structured, g.convert(structured, g.RectilinearGrid)):
        back = g.convert(mid, g.UniformGrid, association=association)
        np.testing.assert_allclose(back.origin, grid.origin)
        np.testing.assert_allclose(back.direction, grid.direction)
        np.testing.assert_allclose(back.spacing, grid.spacing)
        np.testing.assert_array_equal(
            g.convert(back, "field").values, g.convert(grid, "field").values
        )
    rotated = replace(grid, direction=[[0, -1, 0], [1, 0, 0], [0, 0, 1]])
    mid = g.convert(rotated, g.StructuredGrid)
    np.testing.assert_allclose(
        g.convert(mid, g.UniformGrid, association=association).direction,
        rotated.direction,
    )
    with pytest.raises(ValueError, match="separable"):
        g.convert(mid, g.RectilinearGrid)
    mid.points[-1, -1, -1, 0] += 0.2
    with pytest.raises(ValueError, match="affine"):
        g.convert(mid, g.UniformGrid)
    with pytest.raises(ValueError, match="uniformly"):
        g.convert(g.RectilinearGrid(([0, 1, 3], [0, 1], [0, 1])), g.UniformGrid)


def test_field_grid_data():
    grid = g.UniformGrid((2, 3, 4))
    values = np.arange(72).reshape(2, 3, 4, 3)
    field = g.SampledField(grid, values, name="flow")
    for cls in (g.UniformGrid, g.RectilinearGrid, g.StructuredGrid):
        result = g.convert(field, cls)
        np.testing.assert_array_equal(
            result.cell_attributes["flow"], values.reshape(-1, 3, order="F")
        )
    assert not grid.cell_attributes
    np.testing.assert_array_equal(
        g.convert(g.convert(field, g.UniformGrid), "field").values, values
    )
    with pytest.raises(ValueError, match="different"):
        g.convert(
            replace(field, grid=g.convert(field, g.UniformGrid), values=values + 1),
            g.UniformGrid,
        )


def test_sparse_and_dense_occupancy():
    grid = g.VoxelGrid([[-1, 1, 0], [1, 1, 0]], 0.5)
    for source in (grid, g.convert(grid, g.SparseGrid)):
        uniform = g.convert(source, g.UniformGrid)
        np.testing.assert_array_equal(uniform.cell_attributes["occupancy"], [1, 0, 1])
        for cls in (g.VoxelGrid, g.SparseGrid):
            np.testing.assert_allclose(g.convert(uniform, cls).centers, grid.centers)
        field = g.convert(source, g.SampledField)
        for src in (source, field, g.convert(source, g.SparseField)):
            np.testing.assert_allclose(
                g.convert(g.convert(src, g.Octree), "point").positions, grid.centers
            )
            assert len(g.convert(src, g.VolumeMesh).cells) == 2
        assert len(g.convert(source, g.LineMesh).cells) == 24
    assert len(g.convert(g.UniformGrid((2, 2, 2)), g.VoxelGrid).indices) == 8
    with pytest.raises(ValueError, match="max_cells"):
        g.convert(grid, g.UniformGrid, max_cells=2)


def test_grid_extraction():
    grid = g.UniformGrid((2, 2, 2), [1, 2, 3], [10, 20, 30])
    for obj in (
        grid,
        g.convert(grid, g.RectilinearGrid),
        g.convert(grid, g.StructuredGrid),
    ):
        edges = g.convert(obj, g.LineMesh)
        surface = g.convert(obj, g.TriangleMesh)
        assert len(edges.cells) == 54
        assert len(surface.cells) == 48
        assert area(surface) == pytest.approx(88)
        np.testing.assert_allclose(surface.vertices.min(0), grid.origin)
    assert len(g.convert(g.convert(grid, g.VolumeMesh), g.LineMesh).cells) == 54


def test_mixed_cells():
    vertices = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [0, 0, -1]])
    mesh = g.UnstructuredMesh(
        vertices,
        [
            g.CellBlock("tetra", [[0, 1, 2, 3]], {"region": [1]}),
            g.CellBlock("tetra", [[0, 2, 1, 4]], {"region": [2]}),
            g.CellBlock("triangle", [[0, 1, 2]]),
        ],
    )
    surface = g.convert(mesh, g.TriangleMesh, method="boundary")
    assert len(surface.cells) == 6
    np.testing.assert_array_equal(
        np.sort(surface.cell_attributes["region"]), [1] * 3 + [2] * 3
    )
    assert len(g.convert(mesh, g.LineMesh, method="edges").cells) == 9
    with pytest.raises(ValueError, match="homogeneous"):
        g.convert(mesh, g.TriangleMesh)


@pytest.mark.parametrize("dim", [2, 3])
def test_adaptive(dim):
    cls = g.Octree if dim == 3 else g.Quadtree
    tree = cls([[1, 0, 0, 0][: dim + 1], [1, 1, 0, 0][: dim + 1]], size=2)
    assert len(g.convert(tree, g.LineMesh).cells) == (20 if dim == 3 else 7)
    adaptive = g.convert(tree, g.AdaptiveGrid)
    adaptive = replace(
        adaptive, cell_attributes={"id": np.arange(len(adaptive.children))}
    )
    mesh = g.convert(adaptive, g.UnstructuredMesh)
    assert mesh.blocks[0].kind == ("hexahedron" if dim == 3 else "quad")
    np.testing.assert_array_equal(mesh.blocks[0].attributes["id"], [1, 2])
    assert area(g.convert(adaptive, g.TriangleMesh)) == pytest.approx(
        10 if dim == 3 else 2
    )


def test_octomap_threshold_and_limits():
    occ = g.OccupancyOctree(
        [
            [15, 16384, 16384, 16384],
            [16, 32770, 32768, 32768],
            [16, 32771, 32768, 32768],
        ],
        [1, -1, 0],
        0.25,
    )
    empty = g.convert(occ, g.VoxelGrid, threshold=2, depth=16)
    assert not len(empty.indices) and empty.voxel_size == pytest.approx(0.25)
    tree = g.convert(occ, g.Octree)
    assert len(tree.leaves) == 2
    for obj in (tree, occ):
        sparse = g.convert(obj, g.SparseGrid)
        assert len(sparse.indices) == 9
        np.testing.assert_allclose(sparse.centers.min(0), [0.125] * 3)
        assert g.convert(obj, g.SparseField).values.sum() == 9
        assert g.convert(obj, g.SampledField).values.sum() == 9
        assert g.convert(obj, g.UniformGrid).shape == (4, 2, 2)
        assert len(g.convert(obj, g.VolumeMesh).cells) == 9
        assert area(g.convert(obj, g.TriangleMesh)) == pytest.approx(1.875)
        with pytest.raises(ValueError, match="max_cells"):
            g.convert(obj, g.SampledField, max_cells=12)
        with pytest.raises(ValueError, match="depth"):
            g.convert(obj, g.VoxelGrid, depth=15)
    assert len(g.convert(occ, g.VoxelGrid, threshold=0.5, depth=16).indices) == 8


def test_distance_transforms():
    grid = g.UniformGrid(
        (5, 5, 5), [0.5, 1, 2], direction=[[0, -1, 0], [1, 0, 0], [0, 0, 1]]
    )
    mask = np.pad(np.ones((3, 3, 3), bool), 1)
    occ = g.SampledField(grid, mask, "occupancy", "part")
    sdf = g.convert(occ, "field", kind="sdf")
    assert sdf.grid is grid and sdf.name == "part"
    np.testing.assert_allclose(sdf.values[:, 2, 2], [0.5, 0, -0.5, 0, 0.5], atol=1e-6)
    assert sdf.values[2, 2, 0] == pytest.approx(2)
    np.testing.assert_array_equal(
        g.convert(sdf, "field", kind="occupancy").values, mask
    )
    np.testing.assert_allclose(
        g.convert(occ, "field", kind="udf").values, abs(sdf.values)
    )
    clipped = g.convert(occ, "field", kind="tsdf", truncation=0.2)
    np.testing.assert_allclose(clipped.values, np.clip(sdf.values, -0.2, 0.2))
    np.testing.assert_allclose(
        g.convert(clipped, "field", kind="udf").values, abs(clipped.values)
    )
    density = replace(occ, kind="density", values=mask.astype(float))
    np.testing.assert_allclose(
        g.convert(density, "field", kind="sdf", threshold=0.5).values, sdf.values
    )
    with pytest.raises(ValueError, match="empty"):
        g.convert(density, "field", kind="sdf", threshold=2)
    with pytest.raises(NotImplementedError):
        g.convert(clipped, "field", kind="sdf")


def test_brep_routes(tmp_path):
    import cadquery as cq

    box = g.BRep(cq.Workplane().box(1, 1, 1))
    lines = g.convert(box, g.LineMesh)
    assert len(lines.cells) == 12
    assert g.convert(box, g.SampledField, voxel_size=0.2).values.min() == pytest.approx(
        -0.5
    )
    for source in (box, g.convert(box, "mesh")):
        for target in (g.SparseGrid, g.Octree, g.SparseField):
            assert isinstance(g.convert(source, target, voxel_size=0.2), target)
    with pytest.raises(ValueError, match="single"):
        g.convert(box, g.NURBS)
    path = tmp_path / "box.dxf"
    drawing = g.convert(lines, g.Drawing)
    drawing.write(path)
    assert len(g.read(path).entities) == 12
    assert len(g.convert(drawing, g.PointCloud).positions) == 8
    for obj in (drawing, lines):
        assert len(g.convert(obj, g.BRep).workplane().val().Edges()) == 12
    cube = g.convert(g.VoxelGrid([[0, 0, 0]]), g.VolumeMesh)
    assert len(g.convert(cube, g.BRep).workplane().val().Faces()) == 12


@pytest.mark.parametrize("surface", [True, False])
def test_nurbs_kernel(surface, tmp_path):
    if surface:
        src = g.NURBS(
            [[[0, 0, 0], [0, 1, 0]], [[1, 0, 0], [1, 1, 0.2]]],
            np.ones((2, 2)),
            (1, 1),
            ([0, 0, 1, 1],) * 2,
        )
    else:
        src = g.NURBS(
            [[1, 0, 0], [1, 1, 0], [0, 1, 0]],
            [1, 2**-0.5, 1],
            (2,),
            ([0, 0, 0, 1, 1, 1],),
        )
    brep = g.convert(src, g.BRep)
    assert brep.workplane().val().isValid()
    out = g.convert(brep, g.NURBS)
    np.testing.assert_allclose(out.control_points, src.control_points)
    np.testing.assert_allclose(out.weights, src.weights)
    assert out.degrees == src.degrees
    for a, b in zip(out.knots, src.knots):
        np.testing.assert_allclose(a, b)
    path = tmp_path / "spline.step"
    src.write(path)
    assert isinstance(g.read(path), g.BRep)


def test_cloud_methods():
    rng = np.random.default_rng(70)
    xyz = rng.normal(size=(250, 3))
    xyz /= np.linalg.norm(xyz, axis=1, keepdims=True)
    cloud = g.PointCloud(xyz, {"normals": xyz})
    for method, kwargs in [
        ("poisson", {"depth": 5}),
        ("ball_pivoting", {"radii": [0.2, 0.4]}),
        ("convex_hull", {}),
    ]:
        assert len(g.convert(cloud, "mesh", method=method, **kwargs).cells) > 0
    with pytest.raises(ValueError, match="normals"):
        g.convert(g.PointCloud(xyz), "mesh", method="poisson")
    cloud = g.PointCloud(rng.random((25, 3)), {"id": np.arange(25)})
    tet = g.convert(cloud, g.VolumeMesh)
    assert tet.cell_kind == "tetra" and len(tet.cells) > 0
    np.testing.assert_allclose(
        tet.vertices, cloud.positions[tet.vertex_attributes["id"]]
    )
    for src in (cloud, g.convert(cloud, g.GaussianSplat, scale=0.1)):
        assert len(g.convert(src, g.SparseGrid).indices) > 0


def test_cospherical_delaunay():
    xyz = np.indices((2, 2, 2)).reshape(3, -1).T.astype(float)
    mesh = g.convert(g.PointCloud(xyz), g.VolumeMesh)
    corners = mesh.vertices[mesh.cells]
    volumes = np.linalg.det(corners[:, 1:] - corners[:, :1]) / 6
    assert (volumes > 0).all()
    assert volumes.sum() == pytest.approx(1)
    assert area(g.convert(mesh, g.TriangleMesh)) == pytest.approx(6)


def test_spherical_brep_distance():
    import cadquery as cq

    sphere = g.BRep(cq.Workplane().sphere(1))
    grid = g.UniformGrid((3, 1, 1), [1, 1, 1], [-0.5, -0.5, -0.5])
    field = g.convert(sphere, g.SampledField, grid=grid)
    np.testing.assert_allclose(field.values.ravel(), [-1, 0, 1], atol=0.005)
