import numpy as np

from ..geometry import TriangleMesh


def to_trimesh(obj: TriangleMesh):
    import trimesh

    if not isinstance(obj, TriangleMesh):
        raise TypeError("Expected a TriangleMesh")
    colors = obj.vertex_attributes.get("colors")
    if colors is not None:
        colors = np.rint(np.clip(colors, 0, 1) * 255).astype("u1")
    return trimesh.Trimesh(
        vertices=obj.vertices.copy(),
        faces=obj.faces.copy(),
        vertex_colors=colors,
        vertex_normals=obj.vertex_attributes.get("normals"),
        process=False,
    )


def from_trimesh(model):
    import trimesh

    if not isinstance(model, trimesh.Trimesh):
        raise TypeError("Expected a trimesh.Trimesh")
    vertex = {}
    face = {}
    if model.visual.kind == "vertex":
        vertex["colors"] = np.asarray(model.visual.vertex_colors)[:, :3] / 255.0
    elif model.visual.kind == "face":
        face["colors"] = np.asarray(model.visual.face_colors)[:, :3] / 255.0
    return TriangleMesh(model.vertices, model.faces, vertex, face)
