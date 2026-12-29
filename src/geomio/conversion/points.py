"""Point extraction, Gaussian initialization and area-weighted sampling."""

from operator import index

import numpy as np

from ..geometry import GaussianSplat, PointCloud, TriangleMesh, VolumeMesh

_SH_DC = 1 / np.sqrt(4 * np.pi)


def gaussian_centers(obj):
    colors = np.clip(0.5 + _SH_DC * obj.sh_coefficients[:, 0], 0, 1)
    return PointCloud(obj.positions, {"colors": colors, "opacity": obj.opacity})


def initialize_gaussians(obj, *, scale, opacity=None):
    n = len(obj.positions)
    if not np.isscalar(scale) or not np.isfinite(scale) or scale <= 0:
        raise ValueError("scale must be positive and finite")
    if opacity is None:
        opacity = obj.attributes.get("opacity", 1.0)
    colors = obj.colors if obj.colors is not None else np.full((n, 3), 0.5)
    return GaussianSplat(
        obj.positions,
        np.full((n, 3), float(scale)),
        np.tile([1.0, 0.0, 0.0, 0.0], (n, 1)),
        np.broadcast_to(opacity, (n,)),
        ((colors - 0.5) / _SH_DC)[:, None, :],
    )


def vertices(obj):
    xyz = obj.vertices
    if xyz.shape[1] == 2:
        xyz = np.column_stack((xyz, np.zeros(len(xyz))))
    return PointCloud(xyz, obj.vertex_attributes)


def sample_surface(
    obj: TriangleMesh, *, number_of_points=10000, seed=None, method="surface"
):
    if method == "vertices":
        return vertices(obj)
    if method != "surface":
        raise ValueError("Expected method='vertices' or 'surface'")
    n = index(number_of_points)
    if n <= 0:
        raise ValueError("number_of_points must be positive")
    triangles = obj.vertices.astype(float, copy=False)[obj.faces]
    a, b, c = triangles.transpose(1, 0, 2)
    areas = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    total = areas.sum()
    if not np.isfinite(total) or total <= 0:
        raise ValueError("Sampling requires a finite nonzero surface area")
    rng = np.random.default_rng(seed)
    choices = rng.choice(len(areas), n, p=areas / total)
    # Reflect the upper half of the unit square into the unit triangle.
    uv = rng.random((n, 2))
    outside = uv.sum(axis=1) > 1
    uv[outside] = 1 - uv[outside]
    weights = np.column_stack((1 - uv.sum(axis=1), uv))
    ids = obj.faces[choices]

    def interpolate(values):
        return np.einsum("ij,ij...->i...", weights, values[ids])

    attrs = {}
    for name, data in obj.vertex_attributes.items():
        if data.dtype.kind == "f" or name in ("colors", "normals"):
            attrs[name] = interpolate(data)
        else:
            attrs[name] = data[ids[np.arange(n), weights.argmax(axis=1)]]
    for name in ("colors", "normals"):
        if name not in attrs and name in obj.face_attributes:
            attrs[name] = obj.face_attributes[name][choices]
    if "normals" in attrs:
        normals = attrs["normals"]
        lengths = np.linalg.norm(normals, axis=1, keepdims=True)
        attrs["normals"] = normals / np.where(lengths > 0, lengths, 1)
    return PointCloud(interpolate(obj.vertices), attrs)


def _cloud(obj, *, planar=False):
    from ..adapters import to_open3d

    xyz = obj.positions.astype(float, copy=False)
    if planar:
        if len(xyz) < 3 or np.linalg.matrix_rank(xyz - xyz[0]) < 2:
            raise ValueError("Expected at least three noncollinear points")
    elif len(xyz) < 4 or np.linalg.matrix_rank(xyz - xyz[0]) < 3:
        raise ValueError("Expected at least four noncoplanar points")
    return to_open3d(obj)


def tetrahedra(obj):
    from open3d import geometry

    cloud = _cloud(obj)
    try:
        model, order = geometry.TetraMesh.create_from_point_cloud(cloud)
        ids = np.asarray(order, dtype=int)
        cells = np.asarray(model.tetras).copy()
    except RuntimeError as error:
        if "cospherical" not in str(error):
            raise
        # Qhull rejects cospherical sites, including the corners of a cube.
        import vtk
        from vtk.util.numpy_support import numpy_to_vtk, vtk_to_numpy

        points = vtk.vtkPoints()
        points.SetData(numpy_to_vtk(np.asarray(cloud.points), deep=True))
        data = vtk.vtkPolyData()
        data.SetPoints(points)
        op = vtk.vtkDelaunay3D()
        op.SetTolerance(0)
        op.SetInputData(data)
        op.Update()
        ids = np.arange(len(obj.positions))
        cells = (
            vtk_to_numpy(op.GetOutput().GetCells().GetConnectivityArray())
            .reshape(-1, 4)
            .copy()
        )
    vertices = obj.positions[ids]
    corners = vertices[cells].astype(float, copy=False)
    volumes = np.linalg.det(corners[:, 1:] - corners[:, :1])
    if not len(cells) or np.any(volumes == 0):
        raise ValueError("Degenerate tetrahedralization")
    reverse = volumes < 0
    cells[reverse, :2] = cells[reverse, 1::-1]
    return VolumeMesh(vertices, cells, {k: v[ids] for k, v in obj.attributes.items()})


def reconstruct(obj, *, method="alpha", alpha=None, radii=None, depth=None):
    from open3d import geometry, utility

    from ..adapters import from_open3d

    for option, value in (
        ("alpha", alpha),
        ("ball_pivoting", radii),
        ("poisson", depth),
    ):
        if value is not None and method != option:
            raise ValueError(f"Unexpected reconstruction option for {method}")
    cloud = _cloud(obj, planar=method in ("ball_pivoting", "poisson"))
    surface = geometry.TriangleMesh
    if method in ("ball_pivoting", "poisson"):
        if (
            obj.normals is None
            or not np.isfinite(obj.normals).all()
            or (np.linalg.norm(obj.normals, axis=1) == 0).any()
        ):
            raise ValueError("Provide finite nonzero oriented normals")
        cloud.normalize_normals()
    if method == "alpha":
        alpha = 0.03 if alpha is None else alpha
        if not np.isfinite(alpha) or alpha <= 0:
            raise ValueError("alpha must be positive and finite")
        model = surface.create_from_point_cloud_alpha_shape(cloud, alpha=alpha)
    elif method == "convex_hull":
        model, _ = cloud.compute_convex_hull()
    elif method == "ball_pivoting":
        r = np.asarray(radii, float)
        if r.ndim != 1 or not r.size or not np.isfinite(r).all() or (r <= 0).any():
            raise ValueError("Provide a sequence of positive radii")
        model = surface.create_from_point_cloud_ball_pivoting(
            cloud, utility.DoubleVector(np.unique(r))
        )
    elif method == "poisson":
        depth = 8 if depth is None else index(depth)
        if not 2 <= depth <= 12:
            raise ValueError("Expected Poisson depth between 2 and 12")
        model, _ = surface.create_from_point_cloud_poisson(cloud, depth=depth)
    else:
        raise ValueError(f"Unknown reconstruction method: {method}")
    if not model.has_triangles():
        raise ValueError("Reconstruction produced no triangles")
    return from_open3d(model)
