"""Build native VTK linear cell blocks without tessellating them."""

import numpy as np

from ..geometry.mesh import _WIDTH


def supported(block):
    return block.kind in _WIDTH or (
        block.kind == "polygon" and block.indices.shape[1] >= 3
    )


def unstructured(mesh, blocks, *, cell_data=True):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray

    from ._vtk_arrays import attach

    kinds = {
        "polygon": vtk.VTK_POLYGON,
        "vertex": vtk.VTK_VERTEX,
        "line": vtk.VTK_LINE,
        "triangle": vtk.VTK_TRIANGLE,
        "quad": vtk.VTK_QUAD,
        "tetra": vtk.VTK_TETRA,
        "hexahedron": vtk.VTK_HEXAHEDRON,
        "pyramid": vtk.VTK_PYRAMID,
        "wedge": vtk.VTK_WEDGE,
    }
    blocks = [b for b in blocks if len(b.indices)]
    if not blocks or any(not supported(b) for b in blocks):
        raise ValueError("Expected nonempty linear cell blocks")
    data = vtk.vtkUnstructuredGrid()
    xyz = mesh.vertices
    if xyz.shape[1] == 2:
        xyz = np.column_stack((xyz, np.zeros(len(xyz))))
    points = vtk.vtkPoints()
    points.SetData(numpy_to_vtk(xyz, deep=True))
    data.SetPoints(points)
    cells = vtk.vtkCellArray()
    types = []
    for block in blocks:
        ids = block.indices
        # MeshIO stores the linear wedge in Gmsh order.
        if block.kind == "wedge":
            ids = ids[:, [0, 2, 1, 3, 5, 4]]
        sub = vtk.vtkCellArray()
        sub.SetData(ids.shape[1], numpy_to_vtkIdTypeArray(ids.ravel(), deep=True))
        cells.Append(sub, 0)
        types.append(np.full(len(ids), kinds[block.kind], dtype=np.uint8))
    data.SetCells(numpy_to_vtk(np.concatenate(types), deep=True), cells)
    attach(data.GetPointData(), mesh.vertex_attributes)
    if cell_data:
        common = set.intersection(*(set(b.attributes) for b in blocks))
        attach(
            data.GetCellData(),
            {k: np.concatenate([b.attributes[k] for b in blocks]) for k in common},
        )
    return data
