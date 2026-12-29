from pathlib import Path

import numpy as np

from ...adapters import from_open3d, from_trimesh, to_open3d, to_trimesh
from ...geometry import TriangleMesh


def read_mesh(file_path: str) -> TriangleMesh:
    from open3d import io

    mesh = io.read_triangle_mesh(file_path)
    if not mesh.has_triangles():
        raise ValueError(f"No triangles read from {file_path}")
    return from_open3d(mesh)


def write_mesh(obj: TriangleMesh, file_path: str):
    if not len(obj.faces):
        raise ValueError("Cannot write a mesh without triangles")
    if file_path.lower().endswith(".glb"):
        # Open3D 0.19 writes a GLB without a binary chunk that its reader rejects.
        to_trimesh(obj).export(file_path, file_type="glb")
        return
    from open3d import io

    mesh = to_open3d(obj)
    if file_path.lower().endswith(".stl") and not mesh.has_triangle_normals():
        mesh.compute_triangle_normals()
    if not io.write_triangle_mesh(file_path, mesh):
        raise OSError(f"Failed to write mesh to {file_path}")


def read_surface(path):
    import trimesh

    model = trimesh.load_scene(path, process=False).to_geometry()
    if not isinstance(model, trimesh.Trimesh):
        raise TypeError("Expected triangle geometry")
    return from_trimesh(model)


def write_surface(obj, path):
    mesh = to_trimesh(obj)
    mesh.export(path, file_type=Path(path).suffix[1:].lower())


def write_amf(obj, path):
    from cadquery import Vector
    from cadquery.occ_impl.exporters.amf import AmfWriter

    # CadQuery accepts an iterator of vertices and a triangle index buffer.
    writer = AmfWriter(((Vector(*v) for v in obj.vertices), obj.cells))
    writer.writeAmf(path)


def merge_triangles(parts):
    vertices = []
    triangles = []
    offset = 0
    for xyz, faces in parts:
        if not len(faces):
            continue
        vertices.append(xyz)
        triangles.append(faces + offset)
        offset += len(xyz)
    if not triangles:
        raise ValueError("No triangle surfaces found")
    return TriangleMesh(np.concatenate(vertices), np.concatenate(triangles))


def read_assimp(path):
    import assimp_py as ai

    scene = ai.import_file(
        path,
        ai.Process_Triangulate
        | ai.Process_PreTransformVertices
        | ai.Process_SortByPType,
    )
    return merge_triangles(
        (np.asarray(m.vertices).reshape(-1, 3), np.asarray(m.indices).reshape(-1, 3))
        for m in scene.meshes
        if len(m.indices) == 3 * m.num_faces
    )
