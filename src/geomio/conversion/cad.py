"""Sampling, tessellation and faceted CAD construction."""

import itertools
from operator import index

import numpy as np

from ..adapters.rhino import nurbs_geometry
from ..geometry import BRep, LineMesh, PointCloud, TriangleMesh
from .points import sample_surface


def faceted_brep(mesh):
    """Build a compound of planar faces sharing the input mesh's indexed edges."""
    import cadquery as cq
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeShapeOnMesh
    from OCP.gp import gp_Pnt
    from OCP.Poly import Poly_Triangle, Poly_Triangulation
    from OCP.Precision import Precision

    xyz = mesh.vertices.astype(float, copy=False)
    faces = mesh.cells
    if not len(faces):
        raise ValueError("A faceted BRep requires at least one triangle")
    if not np.isfinite(xyz).all() or faces.min() < 0 or faces.max() >= len(xyz):
        raise ValueError("Invalid mesh coordinates or triangle indices")

    # Reject triangles whose smallest altitude is below the kernel tolerance.
    a, b, c = xyz[faces].transpose(1, 0, 2)
    norm = np.linalg.norm
    longest = np.maximum.reduce([norm(edge, axis=1) for edge in (b - a, c - a, c - b)])
    if (
        norm(np.cross(b - a, c - a), axis=1) <= Precision.Confusion_s() * longest
    ).any():
        raise ValueError("Degenerate triangle at Open CASCADE precision")

    # OCCT uses one-based indices for both nodes and triangles.
    triangulation = Poly_Triangulation(len(xyz), len(faces), False)
    for i, point in enumerate(xyz, 1):
        triangulation.SetNode(i, gp_Pnt(*point))
    for i, face in enumerate(faces, 1):
        triangulation.SetTriangle(i, Poly_Triangle(*(face + 1).tolist()))
    builder = BRepBuilderAPI_MakeShapeOnMesh(triangulation)
    builder.Build()
    if not builder.IsDone() or builder.Shape().NbChildren() != len(faces):
        raise ValueError("Open CASCADE could not build all triangle faces")
    return BRep(cq.Workplane(obj=cq.Shape.cast(builder.Shape())))


def tessellate(obj, *, tolerance=0.001, angular_tolerance=0.1):
    import cadquery as cq

    if not isinstance(obj.model, cq.Workplane):
        raise NotImplementedError("Tessellation requires a CadQuery BRep")
    if not all(np.isfinite(x) and x > 0 for x in (tolerance, angular_tolerance)):
        raise ValueError("Tessellation tolerances must be positive and finite")
    vertices = []
    faces = []
    for shape in obj.model.vals():
        pts, tris = shape.tessellate(tolerance, angular_tolerance)
        if tris:
            faces.append(np.asarray(tris) + len(vertices))
            vertices.extend(v.toTuple() for v in pts)
    if not faces:
        raise ValueError("BRep contains no tessellatable faces")
    # CadQuery emits vertices per face. Join identical boundary coordinates.
    xyz, inverse = np.unique(vertices, axis=0, return_inverse=True)
    cells = inverse.ravel()[np.concatenate(faces)]
    # At a surface pole, two corners may become the same vertex after welding.
    a, b, c = cells.T
    cells = cells[(a != b) & (b != c) & (a != c)]
    if not len(cells):
        raise ValueError("BRep contains no nondegenerate triangles")
    return TriangleMesh(xyz, cells)


def brep_points(
    obj, *, tolerance=0.001, angular_tolerance=0.1, number_of_points=10000, seed=None
):
    mesh = tessellate(obj, tolerance=tolerance, angular_tolerance=angular_tolerance)
    return sample_surface(mesh, number_of_points=number_of_points, seed=seed)


def nurbs_points(obj, *, resolution=32):
    n = index(resolution)
    if n < 2:
        raise ValueError("resolution must be at least two")
    native = nurbs_geometry(obj)
    axes = [np.linspace(k[d], k[-d - 1], n) for k, d in zip(obj.knots, obj.degrees)]
    xyz = np.empty((n ** len(axes), 3))
    for row, params in enumerate(np.ndindex((n,) * len(axes))):
        p = native.PointAt(*(a[i] for a, i in zip(axes, params)))
        xyz[row] = p.X, p.Y, p.Z
    return PointCloud(xyz)


def nurbs_mesh(obj, *, resolution=32):
    xyz = nurbs_points(obj, resolution=resolution).positions
    if len(obj.degrees) == 1:
        ids = np.arange(len(xyz))
        return LineMesh(xyz, np.column_stack((ids[:-1], ids[1:])))
    n = index(resolution)
    base = np.arange(n * n).reshape(n, n)[:-1, :-1].ravel()
    triangles = base[:, None, None] + np.array([[0, n, n + 1], [0, n + 1, 1]])
    return TriangleMesh(xyz, triangles.reshape(-1, 3))


def drawing_lines(obj):
    entities = obj.entities
    if not entities or any(e.kind != "LINE" for e in entities):
        raise NotImplementedError(
            "Only nonempty LINE-only drawings can become a LineMesh"
        )
    points = []
    for entity in entities:
        for code in (10, 11):
            group = entity.group(code)
            if len(group) != 1 or not isinstance(group[0], np.ndarray):
                raise ValueError("Missing LINE endpoint")
            p = group[0]
            points.append(p if len(p) == 3 else np.append(p, 0.0))
    xyz, ids = np.unique(points, axis=0, return_inverse=True)
    return LineMesh(xyz, ids.reshape(-1, 2))


def brep_lines(obj, *, resolution=32):
    n = index(resolution)
    if n < 3:
        raise ValueError("Expected at least three samples per curved edge")
    points = []
    segments = []
    for edge in obj.workplane().edges().vals():
        if edge.Length() == 0:
            continue
        samples, _ = edge.sample(2 if edge.geomType() == "LINE" else n)
        ids = np.arange(len(samples)) + len(points)
        points.extend(p.toTuple() for p in samples)
        if edge.IsClosed():
            ids = np.r_[ids, ids[0]]
        segments.extend(itertools.pairwise(ids))
    if not segments:
        raise ValueError("BRep has no usable edges")
    vertices, inv = np.unique(points, axis=0, return_inverse=True)
    return LineMesh(vertices, inv.ravel()[segments])


def line_brep(obj):
    import cadquery as cq

    if not len(obj.cells):
        raise ValueError("Expected line segments")
    edges = [cq.Edge.makeLine(tuple(a), tuple(b)) for a, b in obj.vertices[obj.cells]]
    return BRep(cq.Workplane(obj=cq.Compound.makeCompound(edges)))


def line_drawing(obj):
    from ..geometry import Drawing, DrawingRecord

    records = [DrawingRecord("SECTION", [2], ("ENTITIES",))]
    for a, b in obj.vertices[obj.cells]:
        records.append(DrawingRecord("LINE", [8, 10, 11], ("0", a, b)))
    for kind in ("ENDSEC", "EOF"):
        records.append(DrawingRecord(kind, np.empty(0, dtype=int), ()))
    return Drawing(records)


def brep_grid(obj, *, voxel_size=0.01, tolerance=0.001, angular_tolerance=0.1):
    from .grids import voxelize_surface

    return voxelize_surface(
        tessellate(obj, tolerance=tolerance, angular_tolerance=angular_tolerance),
        voxel_size=voxel_size,
    )


def brep_field(obj, *, tolerance=0.001, angular_tolerance=0.1, **options):
    from .fields import distance_field

    return distance_field(
        tessellate(obj, tolerance=tolerance, angular_tolerance=angular_tolerance),
        **options,
    )


def nurbs_brep(obj):
    """Build a rational OCCT edge or untrimmed face without sampling."""
    import cadquery as cq
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace
    from OCP.Geom import Geom_BSplineCurve, Geom_BSplineSurface
    from OCP.gp import gp_Pnt
    from OCP.Precision import Precision
    from OCP.TColgp import TColgp_Array1OfPnt, TColgp_Array2OfPnt
    from OCP.TColStd import (
        TColStd_Array1OfInteger,
        TColStd_Array1OfReal,
        TColStd_Array2OfReal,
    )

    curve = len(obj.degrees) == 1
    if not np.any(np.ptp(obj.control_points.reshape(-1, 3), axis=0)):
        raise ValueError("Degenerate NURBS control points")
    shape = obj.weights.shape
    bounds = tuple(v for n in shape for v in (1, n))
    poles = (TColgp_Array1OfPnt if curve else TColgp_Array2OfPnt)(*bounds)
    weights = (TColStd_Array1OfReal if curve else TColStd_Array2OfReal)(*bounds)
    for idx in np.ndindex(shape):
        pos = tuple(i + 1 for i in idx)
        poles.SetValue(*pos, gp_Pnt(*obj.control_points[idx]))
        weights.SetValue(*pos, float(obj.weights[idx]))
    knots = []
    mults = []
    for k, d in zip(obj.knots, obj.degrees):
        values, counts = np.unique(k, return_counts=True)
        if (
            len(values) < 2
            or max(counts[0], counts[-1]) > d + 1
            or (counts[1:-1] > d).any()
        ):
            raise ValueError("Invalid B-spline knot multiplicities")
        vector = TColStd_Array1OfReal(1, len(values))
        mult = TColStd_Array1OfInteger(1, len(values))
        for i, (value, count) in enumerate(zip(values, counts), 1):
            vector.SetValue(i, float(value))
            mult.SetValue(i, int(count))
        knots.append(vector)
        mults.append(mult)
    ctor = Geom_BSplineCurve if curve else Geom_BSplineSurface
    spline = ctor(poles, weights, *knots, *mults, *obj.degrees)
    maker = (
        BRepBuilderAPI_MakeEdge(spline)
        if curve
        else BRepBuilderAPI_MakeFace(spline, Precision.Confusion_s())
    )
    if not maker.IsDone():
        raise ValueError("Could not construct a BRep from the NURBS")
    shape = cq.Shape.cast(maker.Shape())
    if not shape.isValid():
        raise ValueError("Invalid NURBS geometry")
    return BRep(cq.Workplane(obj=shape))


def brep_nurbs(obj):
    """Extract a single edge or an untrimmed rectangular surface patch."""
    import cadquery as cq
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepTools import BRepTools
    from OCP.Precision import Precision

    from ..geometry import NURBS

    shape = obj.workplane()
    faces = shape.faces().vals()
    edges = shape.edges().vals()
    if len(faces) == 1 and len(edges) == len(faces[0].Edges()):
        face = faces[0].toNURBS()
        spline = BRep_Tool.Surface_s(face.wrapped).Copy()
        if (
            spline.IsUPeriodic()
            or spline.IsVPeriodic()
            or len(face.Wires()) != 1
            or len(face.Edges()) != 4
        ):
            raise ValueError("Expected an untrimmed, nonperiodic patch")
        spline.Segment(*BRepTools.UVBounds_s(face.wrapped))
        full = cq.Shape.cast(
            BRepBuilderAPI_MakeFace(spline, Precision.Confusion_s()).Shape()
        )
        if not np.isclose(full.Area(), face.Area(), rtol=1e-7, atol=0):
            raise ValueError("Cannot discard trimming curves")
        dims = (spline.NbUPoles(), spline.NbVPoles())
        degrees = (spline.UDegree(), spline.VDegree())
        knots = (list(spline.UKnotSequence()), list(spline.VKnotSequence()))
    elif not faces and len(edges) == 1:
        edge = edges[0].toNURBS()
        adapter = BRepAdaptor_Curve(edge.wrapped)
        spline = adapter.BSpline()
        spline.Segment(adapter.FirstParameter(), adapter.LastParameter())
        if spline.IsPeriodic():
            spline.SetNotPeriodic()
        dims = (spline.NbPoles(),)
        degrees = (spline.Degree(),)
        knots = (list(spline.KnotSequence()),)
    else:
        raise ValueError("Select a single edge or untrimmed face")
    poles = np.empty((*dims, 3))
    weights = np.empty(dims)
    for idx in np.ndindex(dims):
        pos = tuple(i + 1 for i in idx)
        poles[idx] = spline.Pole(*pos).Coord()
        weights[idx] = spline.Weight(*pos)
    return NURBS(poles, weights, degrees, knots)
