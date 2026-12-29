import numpy as np

from ..geometry import CellBlock, LineMesh, TriangleMesh, UnstructuredMesh, VolumeMesh


def _unstructured(m):
    blocks = tuple(
        CellBlock(
            c.type,
            c.data,
            {k: v[i] for k, v in m.cell_data.items()},
            {k: v[i] for k, v in m.cell_sets.items() if v[i] is not None},
        )
        for i, c in enumerate(m.cells)
    )
    return UnstructuredMesh(m.points, blocks, m.point_data, m.point_sets, m.field_data)


def from_meshio(m, *, copy=True):
    """Preserve tagged and mixed blocks. Set copy=False to reuse owned arrays."""
    import meshio

    if not isinstance(m, meshio.Mesh):
        raise TypeError("Expected a meshio.Mesh")
    if copy:
        m = m.copy()
    if (
        len(m.cells) != 1
        or m.point_data
        or m.cell_data
        or m.cell_sets
        or m.point_sets
        or m.field_data
    ):
        return _unstructured(m)
    xyz = m.points
    if xyz.shape[1] == 2:
        xyz = np.column_stack((xyz, np.zeros(len(xyz))))
    cells = m.cells[0]
    for cls in (TriangleMesh, LineMesh, VolumeMesh):
        if cells.type in cls.cell_types.values():
            mesh = cls(xyz, cells.data)
            if mesh.cell_kind != cells.type:
                raise ValueError(f"Incorrect connectivity for {cells.type}")
            return mesh
    return _unstructured(m)


def _copy_arrays(data):
    return {key: value.copy() for key, value in data.items()}


def to_meshio(obj):
    """Build a meshio mesh from indexed or mixed cells."""
    import meshio

    if isinstance(obj, UnstructuredMesh):
        blocks = obj.blocks
        keys = set().union(*(b.attributes for b in blocks))
        if any(b.attributes.keys() != keys for b in blocks):
            raise ValueError("Each block needs the same attribute names for meshio")
        sets = set().union(*(b.sets for b in blocks))
        return meshio.Mesh(
            obj.vertices.copy(),
            [(b.kind, b.indices.copy()) for b in blocks],
            point_data=_copy_arrays(obj.vertex_attributes),
            point_sets=_copy_arrays(obj.vertex_sets),
            field_data=_copy_arrays(obj.field_data),
            cell_data={k: [b.attributes[k].copy() for b in blocks] for k in keys},
            cell_sets={
                k: [
                    b.sets[k].copy() if k in b.sets else np.empty(0, dtype=int)
                    for b in blocks
                ]
                for k in sets
            },
        )
    if isinstance(obj, (LineMesh, TriangleMesh, VolumeMesh)):
        return meshio.Mesh(
            obj.vertices.astype(float),
            [(obj.cell_kind, obj.cells.copy())],
            point_data=_copy_arrays(obj.vertex_attributes),
            cell_data={k: [v.copy()] for k, v in obj.cell_attributes.items()},
        )

    raise TypeError("Expected a mesh geometry")
