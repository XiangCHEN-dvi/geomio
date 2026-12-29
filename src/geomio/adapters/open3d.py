"""Open3D geometry bridges."""

import numpy as np

from ..geometry import PointCloud, TriangleMesh, VoxelGrid
from ..geometry.arrays import integer_cast


def from_open3d(model):
    from open3d import geometry as g

    if isinstance(model, g.PointCloud):
        attrs = {
            name: np.asarray(getattr(model, name))
            for name in ("colors", "normals", "covariances")
            if getattr(model, "has_" + name)()
        }
        return PointCloud(model.points, attrs)
    if isinstance(model, g.TriangleMesh):
        vertex = {
            name: np.asarray(getattr(model, "vertex_" + name))
            for name in ("colors", "normals")
            if getattr(model, "has_vertex_" + name)()
        }
        face = {}
        if model.has_triangle_normals():
            face["normals"] = np.asarray(model.triangle_normals)
        if model.has_triangle_uvs():
            face["uv"] = np.asarray(model.triangle_uvs).reshape(-1, 3, 2)
        if model.has_triangle_material_ids():
            face["material_ids"] = np.asarray(model.triangle_material_ids)
        meta = (
            {"textures": tuple(np.asarray(tex) for tex in model.textures)}
            if model.has_textures()
            else {}
        )
        return TriangleMesh(model.vertices, model.triangles, vertex, face, meta)
    if isinstance(model, g.VoxelGrid):
        cells = model.get_voxels()
        ids = np.array([v.grid_index for v in cells], dtype=np.int64).reshape(-1, 3)
        colors = np.array([v.color for v in cells]).reshape(-1, 3)
        return VoxelGrid(ids, model.voxel_size, model.origin, colors)
    raise TypeError(f"Unsupported Open3D object: {type(model).__name__}")


def _int32(ids):
    return integer_cast(ids, np.int32, "Open3D indices")


def to_open3d(obj):
    from open3d import geometry as g
    from open3d import utility as u

    if isinstance(obj, PointCloud):
        model = g.PointCloud(u.Vector3dVector(obj.positions))
        for name in ("colors", "normals"):
            if name in obj.attributes:
                setattr(model, name, u.Vector3dVector(obj.attributes[name]))
        if "covariances" in obj.attributes:
            model.covariances = u.Matrix3dVector(obj.attributes["covariances"])
        return model
    if isinstance(obj, TriangleMesh):
        model = g.TriangleMesh(
            u.Vector3dVector(obj.vertices), u.Vector3iVector(_int32(obj.faces))
        )
        for name in ("colors", "normals"):
            if name in obj.vertex_attributes:
                setattr(
                    model,
                    "vertex_" + name,
                    u.Vector3dVector(obj.vertex_attributes[name]),
                )
        face = obj.face_attributes
        if "normals" in face:
            model.triangle_normals = u.Vector3dVector(face["normals"])
        if "uv" in face:
            model.triangle_uvs = u.Vector2dVector(face["uv"].reshape(-1, 2))
        if "material_ids" in face:
            model.triangle_material_ids = u.IntVector(_int32(face["material_ids"]))
        if "textures" in obj.metadata:
            model.textures = [
                g.Image(np.ascontiguousarray(tex)) for tex in obj.metadata["textures"]
            ]
        return model
    if isinstance(obj, VoxelGrid):
        model = g.VoxelGrid()
        model.origin = obj.origin
        model.voxel_size = obj.voxel_size
        for i, idx in enumerate(_int32(obj.indices)):
            model.add_voxel(
                g.Voxel(idx) if obj.colors is None else g.Voxel(idx, obj.colors[i])
            )
        return model
    raise TypeError(f"Unsupported geometry: {type(obj).__name__}")
