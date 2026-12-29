"""VTK extraction for structured datasets, mixed linear cells and adaptive grids."""

import numpy as np

from ..adapters import from_vtk, to_vtk
from ..adapters._vtk_cells import unstructured
from ..geometry import AdaptiveGrid, CellBlock, LineMesh, TriangleMesh, UnstructuredMesh
from ..geometry.mesh import _WIDTH
from .grids import check_count


def boundary_blocks(blocks):
    # Explicit boundary labels in engineering files would duplicate exterior faces.
    volumes = [
        b for b in blocks if b.kind in ("tetra", "hexahedron", "pyramid", "wedge")
    ]
    return volumes or [b for b in blocks if b.kind in ("triangle", "quad")]


def extract(cls, obj, *, max_cells=1_000_000):
    import vtk

    if isinstance(obj, AdaptiveGrid):
        check_count((len(obj.children),), max_cells)
        operation = vtk.vtkHyperTreeGridGeometry()
        operation.SetMerging(True)
        data = to_vtk(obj)
    else:
        if isinstance(obj, UnstructuredMesh):
            check_count((sum(len(b.indices) for b in obj.blocks),), max_cells)
            blocks = [b for b in obj.blocks if len(b.indices)]
            if any(b.kind not in _WIDTH for b in blocks):
                raise ValueError("Expected nonempty linear cell blocks")
            if cls is TriangleMesh:
                blocks = boundary_blocks(blocks)
                if not blocks:
                    raise ValueError("No surface or volume cells")
            data = unstructured(obj, blocks, cell_data=cls is TriangleMesh)
        else:
            check_count(tuple(max(1, n - 1) for n in obj.dimensions), max_cells)
            data = to_vtk(obj)
        operation = (
            vtk.vtkExtractEdges() if cls is LineMesh else vtk.vtkGeometryFilter()
        )
        if cls is LineMesh:
            operation.UseAllPointsOn()
        else:
            operation.SetOutputPointsPrecision(vtk.vtkAlgorithm.DOUBLE_PRECISION)
    operation.SetInputData(data)
    operation.Update()
    output = operation.GetOutput()
    if isinstance(obj, AdaptiveGrid):
        # HTG generates per-corner rendering flags before merging vertices.
        output.GetPointData().RemoveArray("vtkEdgeFlags")
    result = from_vtk(output)
    if not isinstance(result, cls):
        raise TypeError(f"Cannot extract {cls.__name__} from this grid")
    if isinstance(obj, AdaptiveGrid):
        # VTK may emit a masked interface from both sides.
        _, keep = np.unique(np.sort(result.cells, axis=1), axis=0, return_index=True)
        result = TriangleMesh(
            result.vertices,
            result.cells[keep],
            result.vertex_attributes,
            {k: v[keep] for k, v in result.cell_attributes.items()},
        )
    return result


def adaptive_cells(grid, *, max_cells=1_000_000):
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy

    from ..adapters._vtk_arrays import extract as attributes

    check_count((len(grid.children),), max_cells)
    op = vtk.vtkHyperTreeGridToUnstructuredGrid()
    op.AddOriginalIdsOff()
    op.SetInputData(to_vtk(grid))
    op.Update()
    data = op.GetOutput()
    if not data.GetNumberOfCells():
        raise ValueError("No active leaves")
    kind, order = {
        vtk.VTK_LINE: ("line", [0, 1]),
        vtk.VTK_PIXEL: ("quad", [0, 1, 3, 2]),
        vtk.VTK_VOXEL: ("hexahedron", [0, 1, 3, 2, 4, 5, 7, 6]),
    }[data.GetCellType(0)]
    ids = vtk_to_numpy(data.GetCells().GetConnectivityArray()).reshape(-1, len(order))
    block = CellBlock(kind, ids[:, order], attributes(data.GetCellData()))
    return UnstructuredMesh(
        vtk_to_numpy(data.GetPoints().GetData()), (block,), field_data=grid.field_data
    )
