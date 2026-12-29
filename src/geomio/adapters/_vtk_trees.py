import numpy as np

from ..geometry import AdaptiveGrid, Octree, Quadtree
from ._vtk_arrays import as_vtk, attach, extract


def to_htg(obj):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk

    if isinstance(obj, AdaptiveGrid):
        return _to_forest(obj)
    leaves = set(map(tuple, obj.leaves))
    if not leaves:
        raise ValueError("An HTG needs at least one leaf")
    dim = obj.dimension
    grid = vtk.vtkHyperTreeGrid()
    grid.SetDimensions(2, 2, 2 if dim == 3 else 1)
    grid.SetBranchFactor(2)
    for i, axis in enumerate("XYZ"):
        values = [obj.origin[i], obj.origin[i] + obj.size] if i < dim else [0.0]
        getattr(grid, f"Set{axis}Coordinates")(
            numpy_to_vtk(np.array(values, dtype=float), deep=True)
        )
    cursor = grid.NewNonOrientedCursor(0, True)
    cursor.SetGlobalIndexStart(0)
    branches = set()
    for depth, *coords in obj.leaves:
        if depth > 30:
            raise ValueError("VTK tree export supports depths up to 30")
        for level in range(depth):
            branches.add((level, *(i >> (depth - level) for i in coords)))
    mask = vtk.vtkBitArray()
    mask.SetNumberOfValues(1 + (2**dim) * len(branches))

    def visit(level, coords):
        key = (level, *coords)
        mask.SetValue(
            cursor.GetGlobalNodeIndex(),
            int(key not in leaves and key not in branches),
        )
        if key in branches:
            cursor.SubdivideLeaf()
            for child in range(2**dim):
                cursor.ToChild(child)
                visit(
                    level + 1,
                    tuple(2 * x + ((child >> i) & 1) for i, x in enumerate(coords)),
                )
                cursor.ToParent()

    visit(0, (0,) * dim)
    grid.SetMask(mask)
    return grid


def from_htg(grid):
    dim = grid.GetDimension()
    if (
        dim not in (2, 3)
        or grid.GetBranchFactor() != 2
        or grid.GetDimensions() != (2, 2, dim - 1)
        or grid.GetNumberOfNonEmptyTrees() != 1
        or grid.GetFieldData().GetNumberOfArrays()
        or (dim == 2 and grid.GetZCoordinates().GetValue(0) != 0)
        or grid.GetCellData().GetNumberOfArrays()
    ):
        return _from_forest(grid)
    axes = [getattr(grid, f"Get{axis}Coordinates")() for axis in "XYZ"[:dim]]
    origin = tuple(a.GetValue(0) for a in axes)
    sides = [a.GetValue(1) - a.GetValue(0) for a in axes]
    if not np.allclose(sides, sides[0]) or min(sides) <= 0:
        return _from_forest(grid)
    leaves = set()
    cursor = grid.NewNonOrientedCursor(0, False)

    def visit(level, coords):
        if cursor.IsMasked():
            return
        if cursor.IsLeaf():
            leaves.add((level, *coords))
            return
        for child in range(2**dim):
            cursor.ToChild(child)
            visit(
                level + 1,
                tuple(2 * x + ((child >> i) & 1) for i, x in enumerate(coords)),
            )
            cursor.ToParent()

    visit(0, (0,) * dim)
    cls = Quadtree if dim == 2 else Octree
    return cls(
        np.array(sorted(leaves), dtype=int).reshape(-1, dim + 1), origin, sides[0]
    )


def _from_forest(grid):
    from vtk.util.numpy_support import vtk_to_numpy

    axes = tuple(
        vtk_to_numpy(getattr(grid, f"Get{axis}Coordinates")()) for axis in "XYZ"
    )
    factor = grid.GetBranchFactor()
    width = factor ** grid.GetDimension()
    roots, children, mask, order = [], [], [], []

    def visit(cursor):
        node = len(children)
        children.append([-1] * width)
        order.append(cursor.GetGlobalNodeIndex())
        mask.append(cursor.IsMasked())
        if not cursor.IsLeaf():
            for i in range(width):
                cursor.ToChild(i)
                children[node][i] = visit(cursor)
                cursor.ToParent()
        return node

    for root in range(grid.GetMaxNumberOfTrees()):
        if grid.GetTree(root, False) is not None:
            roots.append((root, visit(grid.NewNonOrientedCursor(root, False))))
    return AdaptiveGrid(
        axes,
        np.array(roots, dtype=int).reshape(-1, 2),
        np.array(children, dtype=int).reshape(-1, width),
        np.asarray(mask, dtype=bool),
        factor,
        grid.GetTransposedRootIndexing(),
        extract(grid.GetCellData(), order),
        extract(grid.GetFieldData()),
    )


def _to_forest(obj):
    import vtk

    grid = vtk.vtkHyperTreeGrid()
    grid.SetDimensions(*map(len, obj.axes))
    grid.SetBranchFactor(obj.branch_factor)
    grid.SetTransposedRootIndexing(obj.transposed)
    for axis, values in zip("XYZ", obj.axes):
        getattr(grid, f"Set{axis}Coordinates")(as_vtk(values.astype(float, copy=False)))
    order = np.empty(len(obj.children), dtype=int)

    def visit(cursor, node):
        order[cursor.GetGlobalNodeIndex()] = node
        if obj.children[node, 0] >= 0:
            cursor.SubdivideLeaf()
            for i, child in enumerate(obj.children[node]):
                cursor.ToChild(i)
                visit(cursor, child)
                cursor.ToParent()

    for root, node in obj.roots:
        start = grid.GetNumberOfCells()
        cursor = grid.NewNonOrientedCursor(int(root), True)
        cursor.SetGlobalIndexStart(start)
        visit(cursor, node)
    mask = vtk.vtkBitArray()
    for bit in obj.mask[order]:
        mask.InsertNextValue(int(bit))
    grid.SetMask(mask)
    attach(grid.GetCellData(), obj.cell_attributes, order)
    attach(grid.GetFieldData(), obj.field_data)
    return grid
