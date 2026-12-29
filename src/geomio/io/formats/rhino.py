import numpy as np

from ...adapters.rhino import nurbs_geometry
from ...geometry import NURBS, BRep, PointCloud, RhinoModel, TriangleMesh


def read_3dm(path):
    import rhino3dm as r

    doc = r.File3dm.Read(path)
    if doc is None:
        raise ValueError("Invalid 3DM document")
    items = tuple(_read_geometry(o.Geometry) for o in doc.Objects)
    names = np.array([o.Attributes.Name or "" for o in doc.Objects], dtype=str)
    if len(items) == 1 and not names[0]:
        return items[0]
    return RhinoModel(items, names)


def _xyz(items):
    return np.array([(p.X, p.Y, p.Z) for p in items], dtype=float).reshape(-1, 3)


def _read_geometry(native):
    import rhino3dm as r

    if isinstance(native, r.Extrusion):
        native = native.ToBrep(True)
    if isinstance(native, r.Brep):
        return BRep(native.Duplicate())
    if isinstance(native, (r.Point, r.PointCloud)):
        pts = [native.Location] if isinstance(native, r.Point) else native.GetPoints()
        attrs = {}
        if isinstance(native, r.PointCloud):
            if native.ContainsColors:
                attrs["colors"] = np.asarray(native.GetColors())[:, :3] / 255.0
            if native.ContainsNormals:
                attrs["normals"] = _xyz(native.GetNormals())
        return PointCloud(_xyz(pts), attrs)
    if isinstance(native, r.Mesh):
        xyz = _xyz(native.Vertices)
        attrs = {}
        if len(native.VertexColors):
            attrs["colors"] = np.array(list(native.VertexColors))[:, :3] / 255.0
        if len(native.Normals):
            attrs["normals"] = _xyz(native.Normals)
        faces = []
        for i in range(native.Faces.Count):
            a, b, c, d = native.Faces[i]
            faces.append((a, b, c))
            if c != d:
                faces.append((a, c, d))
        return TriangleMesh(xyz, np.array(faces, dtype=int).reshape(-1, 3), attrs)
    if isinstance(native, r.Curve) and not isinstance(native, r.NurbsCurve):
        native = native.ToNurbsCurve()
    if isinstance(native, r.Surface) and not isinstance(native, r.NurbsSurface):
        native = native.ToNurbsSurface()
    if isinstance(native, r.NurbsCurve):
        shape = (len(native.Points),)
        degrees = (native.Degree,)
        vectors = (native.Knots,)
    elif isinstance(native, r.NurbsSurface):
        shape = (native.Points.CountU, native.Points.CountV)
        degrees = (native.Degree(0), native.Degree(1))
        vectors = (native.KnotsU, native.KnotsV)
    else:
        raise NotImplementedError(f"Unsupported 3DM geometry: {type(native).__name__}")
    knots = tuple(np.array([v[0], *v, v[len(v) - 1]]) for v in vectors)
    coords = np.empty((*shape, 4))
    for idx in np.ndindex(shape):
        p = native.Points[idx[0] if len(shape) == 1 else idx]
        coords[idx] = [p.X, p.Y, p.Z, p.W]
    weights = coords[..., 3]
    if (weights <= 0).any():
        raise ValueError("Nonpositive NURBS weights")
    return NURBS(coords[..., :3] / weights[..., None], weights, degrees, knots)


def write_3dm(obj, path):
    import rhino3dm as r

    doc = r.File3dm()
    items = obj.objects if isinstance(obj, RhinoModel) else (obj,)
    for i, item in enumerate(items):
        attrs = r.ObjectAttributes()
        if isinstance(obj, RhinoModel) and obj.names is not None:
            attrs.Name = str(obj.names[i])
        native = _to_geometry(item)
        doc.Objects.Add(native, attrs)
    if not doc.Write(path, 8):
        raise OSError(f"Could not write {path}")


def _rgb(color):
    return tuple(map(int, np.rint(np.clip(color, 0, 1) * 255)))


def _to_geometry(obj):
    import rhino3dm as r

    if isinstance(obj, BRep):
        if not isinstance(obj.model, r.Brep):
            raise TypeError("3DM requires a Rhino Brep")
        return obj.model
    if isinstance(obj, PointCloud):
        cloud = r.PointCloud()
        for i, p in enumerate(obj.positions):
            args = [r.Point3d(*p)]
            if obj.normals is not None:
                args.append(r.Vector3d(*obj.normals[i]))
            if obj.colors is not None:
                args.append((*_rgb(obj.colors[i]), 255))
            cloud.Add(*args)
        return cloud
    if isinstance(obj, TriangleMesh):
        mesh = r.Mesh()
        for p in obj.vertices:
            mesh.Vertices.Add(*p)
        for color in obj.vertex_attributes.get("colors", ()):
            mesh.VertexColors.Add(*_rgb(color))
        for normal in obj.vertex_attributes.get("normals", ()):
            mesh.Normals.Add(*normal)
        for face in obj.faces:
            mesh.Faces.AddFace(*map(int, face))
        return mesh
    if isinstance(obj, NURBS):
        return nurbs_geometry(obj)
    raise TypeError("Unsupported 3DM object")
