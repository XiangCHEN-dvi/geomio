"""Exercise viewer preparation without opening a desktop during pytest."""

import numpy as np
import pytest
import vtk
from vtk.util.numpy_support import vtk_to_numpy

import geomio as g
from geomio.visualization.preview import preview
from geomio.visualization.render import actor


def test_visualization_dispatch(monkeypatch, tmp_path):
    pytest.importorskip("PySide6")
    from geomio.visualization import window

    calls = []

    def record(sources, *, compare, link_cameras):
        calls.append((sources, compare, link_cameras))

    monkeypatch.setattr(window, "show", record)
    cloud = g.PointCloud(np.eye(3))
    cloud.visualize()
    path = tmp_path / "surface.ply"
    g.visualize(path)
    g.visualize()
    g.visualize([cloud, path], compare=True, link_cameras=True)
    assert calls == [
        ([cloud], False, False),
        ([path], False, False),
        ([], False, False),
        ([cloud, path], True, True),
    ]
    with pytest.raises(TypeError):
        g.visualize([path, None])
    with pytest.raises(TypeError):
        g.visualize(123)


def test_point_and_voxel_rgb():
    rgb = np.array([[0.2, 0.4, 0.6]])
    cloud = g.PointCloud([[0, 0, 0]], {"colors": rgb})
    splats = g.convert(cloud, g.GaussianSplat, scale=1)
    for layer in [preview(cloud).parts[0], preview(splats, "Centers").parts[0]]:
        assert layer.data.GetPointData().GetScalars().GetTuple(0) == (51, 102, 153)
    ellipsoid = preview(splats).parts[0]
    assert actor(ellipsoid).GetMapper().IsA("vtkGlyph3DMapper")
    assert ellipsoid.data.GetPointData().GetArray("rotation").GetTuple(0) == (
        1,
        0,
        0,
        0,
    )
    assert ellipsoid.data.GetPointData().GetScalars().GetTuple(0) == (51, 102, 153, 255)
    vox = g.VoxelGrid([[0, 0, 0]], colors=rgb)
    layer = preview(vox).parts[0]
    assert layer.data.GetCellData().GetScalars().GetTuple(0) == (51, 102, 153)
    assert layer.data.GetCell(0).GetNumberOfEdges() == 12


def test_native_mesh_and_grid_families():
    grid = g.UniformGrid((2, 2, 2))
    volume = g.convert(grid, g.VolumeMesh)
    tree = g.Octree([[1, 0, 0, 0], [2, 3, 3, 3]])
    for source, kind, count in [
        (grid, vtk.VTK_VOXEL, 8),
        (g.convert(grid, g.RectilinearGrid), vtk.VTK_VOXEL, 8),
        (g.convert(grid, g.StructuredGrid), vtk.VTK_HEXAHEDRON, 8),
        (volume, vtk.VTK_HEXAHEDRON, 8),
        (g.convert(volume, g.UnstructuredMesh), vtk.VTK_HEXAHEDRON, 8),
        (g.convert(volume, g.TriangleMesh), vtk.VTK_TRIANGLE, 48),
        (g.Quadtree([[0, 0, 0]]), vtk.VTK_QUAD, 1),
        (tree, vtk.VTK_HEXAHEDRON, 2),
        (g.convert(tree, g.AdaptiveGrid), vtk.VTK_VOXEL, 2),
        (g.OccupancyOctree([[16, 1, 1, 1]], [1.0], 1.0), vtk.VTK_HEXAHEDRON, 1),
        (g.SparseGrid([[0, 1, 0]]), vtk.VTK_HEXAHEDRON, 1),
    ]:
        layer = preview(source).parts[0]
        data = layer.data
        assert data.GetNumberOfCells() == count
        assert data.GetCellType(0) == kind
        assert (
            actor(layer).GetMapper().GetInput() is not None or layer.role == "triangles"
        )
    assert preview(grid, "Nodes").parts[0].data.GetNumberOfPoints() == 27
    assert preview(volume, "All edges").parts[0].data.GetNumberOfCells() == 54
    lines = g.convert(volume, g.LineMesh)
    assert preview(lines).parts[0].role == "lines"
    assert preview(g.convert(lines, g.Drawing)).parts[0].role == "lines"


def test_voxel_surface_no_diagonals():
    grid = g.VoxelGrid([[0, 0, 0], [1, 0, 0]], 0.5)
    data = preview(grid).parts[0].data
    assert data.GetNumberOfPoints() == 12
    op = vtk.vtkDataSetSurfaceFilter()
    op.SetInputData(data)
    op.Update()
    boundary = op.GetOutput()
    assert boundary.GetNumberOfPolys() == 10
    assert all(boundary.GetCellType(i) == vtk.VTK_QUAD for i in range(10))
    assert preview(grid, "Centers").parts[0].data.GetNumberOfPoints() == 2


def test_mixed_preserves_blocks():
    xyz = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0.5, 0.5, 1]])
    mesh = g.UnstructuredMesh(
        xyz,
        [
            g.CellBlock("quad", [[0, 1, 2, 3]]),
            g.CellBlock("pyramid", [[0, 1, 2, 3, 4]]),
        ],
    )
    data = preview(mesh).parts[0].data
    assert [data.GetCellType(i) for i in range(2)] == [vtk.VTK_QUAD, vtk.VTK_PYRAMID]


@pytest.mark.parametrize("association", ["cell", "point"])
def test_slices_keep_sample_locations_and_values(association):
    grid = g.UniformGrid(
        (3, 4, 5),
        spacing=[1, 2, 3],
        origin=[10, 20, 30],
        direction=[[0, -1, 0], [1, 0, 0], [0, 0, 1]],
        association=association,
    )
    field = g.SampledField(grid, np.arange(60).reshape(grid.shape))
    assert preview(field).mode.startswith("Slice")
    for axis, name in enumerate("XYZ"):
        data = preview(field, "Slice " + name, index=1).parts[0].data
        attrs = data.GetCellData() if association == "cell" else data.GetPointData()
        np.testing.assert_array_equal(
            vtk_to_numpy(attrs.GetScalars()),
            field.values.take(1, axis).ravel(order="F"),
        )
        assert data.GetCellType(0) == vtk.VTK_QUAD
        index = np.full(3, 0.0 if association == "cell" else 0.5)
        index[axis] = 1.5
        np.testing.assert_allclose(
            data.GetPoint(0), grid.origin + grid.direction @ (grid.spacing * index)
        )


def test_field_alternatives():
    grid = g.UniformGrid((3, 3, 3))
    sdf = g.SampledField(grid, np.indices(grid.shape)[0] - 1, "sdf")
    assert preview(sdf, "Isosurface").level == 0
    contour = preview(sdf, "Isosurface", level=0.25).parts[0]
    np.testing.assert_allclose(
        vtk_to_numpy(contour.data.GetPoints().GetData())[:, 0], 1.75
    )
    with pytest.raises(ValueError, match="No isosurface"):
        preview(sdf, "Isosurface", level=5)
    volume = preview(sdf, "Volume").parts[0]
    assert actor(volume).IsA("vtkVolume")
    np.testing.assert_allclose(volume.data.GetOrigin(), [0.5] * 3)
    occupancy = g.SampledField(grid, np.ones(grid.shape), "occupancy")
    assert preview(occupancy, "Isosurface").level == 0.5
    sparse = g.convert(occupancy, g.SparseField)
    assert preview(sparse).parts[0].data.GetNumberOfCells() == 27
    vector = g.SampledField(grid, np.ones((*grid.shape, 3)), "vector")
    layer = preview(vector).parts[0]
    assert layer.role == "arrows"
    assert actor(layer).GetMapper().IsA("vtkGlyph3DMapper")
    assert "Isosurface" not in preview(vector).modes
    samples = preview(vector, "Samples").parts[0]
    np.testing.assert_allclose(
        vtk_to_numpy(samples.data.GetPointData().GetScalars()), np.sqrt(3)
    )


def test_cad_preview():
    import cadquery as cq
    import rhino3dm as r

    from geomio.visualization.scene import Scene

    solid = g.BRep(cq.Workplane().box(1, 2, 3))
    scene = Scene.create(solid, solid, preview(solid))
    (patch, _, _), (edges, _, _) = scene.items
    assert edges.GetMapper().GetInput().GetNumberOfLines() == 12
    for mode, visibility in [(0, (1, 0)), (1, (1, 1)), (2, (0, 1))]:
        scene.mode = mode
        scene.style()
        assert not patch.GetProperty().GetEdgeVisibility()
        assert (patch.GetVisibility(), edges.GetVisibility()) == visibility
    wire = g.BRep(cq.Workplane().circle(1))
    assert preview(wire).parts[0].role == "lines"
    sphere = g.BRep(r.Brep.CreateFromSphere(r.Sphere(r.Point3d(0, 0, 0), 1)))
    curve = g.NURBS([[0, 0, 0], [1, 0, 0]], [1, 1], (1,), ([0, 0, 1, 1],))
    model = g.RhinoModel((sphere, curve))
    parts = preview(model).parts
    assert len(parts) >= 2 and parts[-1].role == "lines"
    patch = g.NURBS(
        [[[0, 0, 0], [0, 1, 0]], [[1, 0, 0], [1, 1, 1]]],
        np.ones((2, 2)),
        (1, 1),
        ([0, 0, 1, 1],) * 2,
    )
    assert preview(patch).parts[0].data.GetCellType(0) == vtk.VTK_QUAD
    assert preview(patch, "Control net").parts[0].data.GetNumberOfCells() == 1


def test_compare_cameras():
    from geomio.visualization.scene import Scene, link_cameras

    def create(xyz):
        cloud = g.PointCloud(xyz)
        return Scene.create(cloud, cloud, preview(cloud))

    vertices = np.eye(3)
    a, b = create(vertices), create(vertices * 10 + 50)
    np.testing.assert_allclose(
        a.renderer.ComputeVisiblePropBounds(),
        b.renderer.ComputeVisiblePropBounds(),
        atol=1e-6,
    )
    np.testing.assert_array_equal(vertices, np.eye(3))
    camera = a.renderer.GetActiveCamera()
    camera.Azimuth(35)
    camera.Dolly(1.2)
    camera.ParallelProjectionOn()
    camera.Zoom(2)
    assert b.renderer.GetActiveCamera() is not camera
    link_cameras([a, b], a, True)
    assert b.renderer.GetActiveCamera() is camera
    camera.Elevation(40)
    link_cameras([a, b], a, False)
    copy = b.renderer.GetActiveCamera()
    assert copy is not camera and copy.GetPosition() == camera.GetPosition()
    assert copy.GetParallelScale() == camera.GetParallelScale()
    assert copy.GetParallelProjection()
    camera.Azimuth(15)
    assert copy.GetPosition() != camera.GetPosition()


def test_comparison_tiles():
    from geomio.visualization.scene import viewports

    assert list(viewports(1)) == [(0, 0, 1, 1)]
    assert list(viewports(2)) == [(0, 0, 0.5, 1), (0.5, 0, 1, 1)]
    assert list(viewports(3)) == [(0, 0.5, 0.5, 1), (0.5, 0.5, 1, 1), (0, 0, 0.5, 0.5)]


def test_multiple_files_cli(monkeypatch):
    import sys
    from pathlib import Path

    from geomio import visualization

    calls = []
    monkeypatch.setattr(
        visualization,
        "visualize",
        lambda sources, **options: calls.append((sources, options)),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["geomio-view", "--compare", "--link-cameras", "one.ply", "two.obj"],
    )
    visualization.main()
    assert calls == [
        ([Path("one.ply"), Path("two.obj")], {"compare": True, "link_cameras": True})
    ]
