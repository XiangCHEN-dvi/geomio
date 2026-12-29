"""Watertight surface checks for explicit meshes and CAD boundaries."""

import numpy as np

from ..geometry import CellBlock, TriangleMesh, UnstructuredMesh, VolumeMesh
from ..geometry.mesh import _WIDTH

_PARTITION_SIZE = 512


def native_surface(mesh):
    from ..adapters import to_open3d

    # Ignore appearance data and weld exact duplicates (STL and UV seams).
    native = to_open3d(TriangleMesh(mesh.vertices, mesh.faces))
    native.remove_duplicated_vertices()
    native.remove_unreferenced_vertices()
    return native


def _intersects(native, corners):
    """Limit Open3D's pairwise intersection test to overlapping spatial regions."""
    from open3d import geometry, utility

    faces = np.asarray(native.triangles)
    lo, hi = corners.min(axis=1), corners.max(axis=1)

    def visit(ids):
        if len(ids) > _PARTITION_SIZE:
            axis = np.ptp((lo[ids] + hi[ids]) / 2, axis=0).argmax()
            split = np.median((lo[ids, axis] + hi[ids, axis]) / 2)
            # Include straddling triangles on both sides. Every intersecting
            # pair therefore stays together in at least one child.
            left = ids[lo[ids, axis] <= split]
            right = ids[hi[ids, axis] > split]
            if max(len(left), len(right)) < 0.9 * len(ids) and len(left) + len(
                right
            ) < 1.5 * len(ids):
                return visit(left) or visit(right)
        vertices, local = np.unique(faces[ids], return_inverse=True)
        part = geometry.TriangleMesh(
            utility.Vector3dVector(np.asarray(native.vertices)[vertices]),
            utility.Vector3iVector(local.reshape(-1, 3)),
        )
        return part.is_self_intersecting()

    return visit(np.arange(len(faces)))


def check_surface(native):
    faces = np.asarray(native.triangles)
    if not len(faces) or not native.is_edge_manifold(allow_boundary_edges=False):
        return False
    corners = np.asarray(native.vertices)[faces]
    a, b, c = corners.transpose(1, 0, 2)
    if (np.cross(b - a, c - a) == 0).all(axis=1).any():
        return False
    # Two coincident copies of a single triangle also have two faces per edge.
    if len(np.unique(np.sort(faces, axis=1), axis=0)) != len(faces):
        return False
    if not native.is_vertex_manifold():
        return False
    if len(faces) <= _PARTITION_SIZE:
        return not native.is_self_intersecting()
    return not _intersects(native, corners)


def surface(mesh):
    return check_surface(native_surface(mesh))


def volume(mesh):
    from ..conversion.meshes import NonManifoldFace, boundary

    try:
        return surface(boundary(mesh))
    except NonManifoldFace:
        return False


def unstructured(mesh):
    from ..conversion.extraction import boundary_blocks, extract

    blocks = [b for b in mesh.blocks if len(b.indices)]
    unsupported = {b.kind for b in blocks} - _WIDTH.keys()
    if unsupported:
        raise NotImplementedError(f"Unsupported cells: {sorted(unsupported)}")
    blocks = boundary_blocks(blocks)
    if not blocks or mesh.vertices.shape[1] != 3:
        return False
    kinds = {b.kind for b in blocks}
    if len(kinds) == 1:
        kind = blocks[0].kind
        if kind == "triangle" or kind in VolumeMesh.cell_types.values():
            cls = TriangleMesh if kind == "triangle" else VolumeMesh
            return cls(
                mesh.vertices, np.concatenate([b.indices for b in blocks])
            ).is_watertight()
    bare = UnstructuredMesh(
        mesh.vertices, [CellBlock(b.kind, b.indices) for b in blocks]
    )
    return surface(
        extract(TriangleMesh, bare, max_cells=sum(len(b.indices) for b in blocks))
    )


def brep(obj):
    import cadquery as cq

    if not isinstance(obj.model, cq.Workplane):
        return obj.model.IsValid and obj.model.IsManifold and obj.model.IsSolid

    from OCP.BRep import BRep_Builder
    from OCP.BRepCheck import BRepCheck_NoError, BRepCheck_Shell
    from OCP.TopoDS import TopoDS_Shell

    def closed(shell):
        return (
            bool(shell.Faces())
            and BRepCheck_Shell(shell.wrapped).Closed() == BRepCheck_NoError
        )

    def check(shape):
        if not isinstance(shape, cq.Shape) or not shape.isValid():
            return False
        if isinstance(shape, cq.Compound):
            children = list(shape)
            if not children:
                return False
            if not all(isinstance(child, cq.Face) for child in children):
                return all(check(child) for child in children)
        if isinstance(shape, (cq.Face, cq.Compound)):
            # Faceted BReps can share edges without an explicit shell. Group
            # their faces without sewing gaps or modifying the input.
            builder = BRep_Builder()
            shell = TopoDS_Shell()
            builder.MakeShell(shell)
            for face in shape.Faces():
                builder.Add(shell, face.wrapped)
            shape = cq.Shell(shell)
            if not shape.isValid():
                return False
        shells = shape.Shells()
        return bool(shells) and all(closed(shell) for shell in shells)

    shapes = obj.workplane().vals()
    if len(shapes) > 1 and all(isinstance(s, cq.Face) for s in shapes):
        return check(cq.Compound.makeCompound(shapes))
    return bool(shapes) and all(check(shape) for shape in shapes)
