import json

import numpy as np

from ..geometry import (
    AdaptiveGrid,
    LineMesh,
    Octree,
    PointCloud,
    Quadtree,
    RectilinearGrid,
    SampledField,
    StructuredGrid,
    TriangleMesh,
    UniformGrid,
)
from ._vtk_arrays import as_vtk as _as_vtk
from ._vtk_arrays import attach, extract
from ._vtk_trees import from_htg, to_htg


def _attach_grid(data, obj):
    attach(data.GetCellData(), obj.cell_attributes)
    attach(data.GetPointData(), obj.point_attributes)
    attach(data.GetFieldData(), obj.field_data)


def _grid_data(data):
    return {
        "cell_attributes": extract(data.GetCellData()),
        "point_attributes": extract(data.GetPointData()),
        "field_data": extract(data.GetFieldData()),
    }


_IMAGE_INFO = "__geomio_image_v1"


def _to_image(obj):
    import vtk

    grid = obj.grid if isinstance(obj, SampledField) else obj
    image = vtk.vtkImageData()
    point = obj.association == "point"
    image.SetDimensions(*grid.dimensions)
    image.SetSpacing(*grid.spacing)
    image.SetDirectionMatrix(*grid.direction.ravel())
    offset = np.reshape(grid.direction, (3, 3)) @ (np.array(grid.spacing) / 2)
    image.SetOrigin(*(grid.origin + offset if point else grid.origin))
    if isinstance(obj, SampledField):
        data = image.GetPointData() if point else image.GetCellData()
        values = obj.values.reshape(
            (-1, 3) if obj.values.ndim == 4 else (-1,), order="F"
        )
        array = _as_vtk(values)
        array.SetName(obj.name or obj.kind)
        if obj.kind == "vector":
            data.SetVectors(array)
        else:
            data.SetScalars(array)
        info = {"kind": obj.kind, "name": obj.name, "boolean": obj.values.dtype == bool}
    else:
        if _IMAGE_INFO in grid.field_data:
            raise ValueError(f"Reserved VTK field name: {_IMAGE_INFO}")
        _attach_grid(image, grid)
        info = {"association": grid.association}
    # Legacy VTK can rewrite array names. Store semantics as a byte array.
    attach(
        image.GetFieldData(),
        {_IMAGE_INFO: np.frombuffer(json.dumps(info).encode(), dtype="u1")},
    )
    return image


def _from_image(image):
    from vtk.util.numpy_support import vtk_to_numpy

    dims = np.array(image.GetDimensions())
    spacing = np.array(image.GetSpacing())
    direction = np.array(
        [
            [image.GetDirectionMatrix().GetElement(i, j) for j in range(3)]
            for i in range(3)
        ]
    )
    origin = image.GetOrigin() + direction @ (spacing * image.GetExtent()[::2])
    points, cells = image.GetPointData(), image.GetCellData()
    count = points.GetNumberOfArrays() + cells.GetNumberOfArrays()
    point = bool(points.GetNumberOfArrays())
    array = (points if point else cells).GetArray(0) if count == 1 else None
    field = image.GetFieldData()
    marker = field.GetAbstractArray(_IMAGE_INFO)
    info = {}
    if marker is not None:
        if not marker.IsA("vtkUnsignedCharArray"):
            raise ValueError("Invalid geomio image metadata")
        info = json.loads(vtk_to_numpy(marker).tobytes())
        if not isinstance(info, dict) or set(info) not in (
            {"association"},
            {"kind", "name", "boolean"},
        ):
            raise ValueError("Invalid geomio image metadata")
    # Only infer a sampled field for an unambiguous external image.
    sampled = (
        array is not None
        and array.GetNumberOfComponents() in (1, 3)
        and (point or min(dims) >= 2)
        and field.GetNumberOfArrays() == int(marker is not None)
        and "association" not in info
    )
    if "kind" in info and not sampled:
        raise ValueError("Field metadata does not match VTK arrays")
    attrs = {}
    if not sampled:
        attrs = _grid_data(image)
        attrs["field_data"].pop(_IMAGE_INFO, None)
        point = min(dims) < 2 or (point and not cells.GetNumberOfArrays())
    association = info.get("association", "point" if point else "cell")
    if association == "point":
        origin -= direction @ (spacing / 2)
    shape = tuple(dims if association == "point" else dims - 1)
    grid = UniformGrid(shape, spacing, origin, direction, association, **attrs)
    if not sampled:
        return grid
    vector = array.GetNumberOfComponents() == 3
    values = vtk_to_numpy(array).reshape((*shape, 3) if vector else shape, order="F")
    if info.get("boolean"):
        values = values.astype(bool)
    return SampledField(
        grid,
        values,
        info.get("kind"),
        info.get("name", array.GetName() or ""),
    )


def _polydata(obj):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtkIdTypeArray

    poly = vtk.vtkPolyData()
    cloud = isinstance(obj, PointCloud)
    points = vtk.vtkPoints()
    points.SetData(
        _as_vtk(obj.positions if cloud else obj.vertices.astype(float, copy=False))
    )
    poly.SetPoints(points)
    cells = vtk.vtkCellArray()
    ids = np.arange(len(obj.positions), dtype=np.int64)[:, None] if cloud else obj.cells
    width = ids.shape[1]
    offsets = np.arange(len(ids) + 1, dtype=np.int64) * width
    cells.SetData(
        numpy_to_vtkIdTypeArray(offsets, deep=True),
        numpy_to_vtkIdTypeArray(np.ascontiguousarray(ids).ravel(), deep=True),
    )
    {1: poly.SetVerts, 2: poly.SetLines, 3: poly.SetPolys}[width](cells)
    attrs = poly.GetPointData()
    vertex = dict(obj.attributes if cloud else obj.vertex_attributes)
    colors = vertex.pop("colors", None)
    normals = vertex.pop("normals", None)
    if colors is not None:
        rgb = _as_vtk(np.rint(np.clip(colors, 0, 1) * 255).astype("u1"))
        rgb.SetName("RGB")
        attrs.SetScalars(rgb)
    if normals is not None:
        normal = _as_vtk(normals)
        normal.SetName("Normals")
        attrs.SetNormals(normal)
    attach(attrs, vertex)
    if not cloud:
        attach(poly.GetCellData(), obj.cell_attributes)
    return poly


def _from_poly(poly):
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy

    if not poly.GetNumberOfPoints():
        raise ValueError("Empty VTK PolyData")
    triangle = bool(poly.GetNumberOfPolys() or poly.GetNumberOfStrips())
    line = bool(poly.GetNumberOfLines())
    if triangle and line:
        raise NotImplementedError("Mixed line and face PolyData")
    if triangle or line:
        filt = vtk.vtkTriangleFilter()
        filt.PassVertsOff()
        filt.SetInputData(poly)
        filt.Update()
        poly = filt.GetOutput()
    xyz = vtk_to_numpy(poly.GetPoints().GetData()).copy()
    attrs = poly.GetPointData()
    vertex = extract(attrs)
    if attrs.GetNormals() and attrs.GetNormals().GetName():
        vertex["normals"] = vertex.pop(attrs.GetNormals().GetName())
    if "RGB" in vertex:
        vertex["colors"] = vertex.pop("RGB") / 255.0
    if line or triangle:
        cells = poly.GetLines() if line else poly.GetPolys()
        ids = vtk_to_numpy(cells.GetConnectivityArray()).reshape(-1, 2 if line else 3)
        cls = LineMesh if line else TriangleMesh
        return cls(xyz, ids, vertex, extract(poly.GetCellData()))
    return PointCloud(xyz, vertex)


def from_vtk(data):
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy

    if isinstance(data, vtk.vtkImageData):
        return _from_image(data)
    if isinstance(data, vtk.vtkPolyData):
        return _from_poly(data)
    if isinstance(data, vtk.vtkHyperTreeGrid):
        return from_htg(data)
    if isinstance(data, vtk.vtkRectilinearGrid):
        axes = tuple(vtk_to_numpy(getattr(data, f"Get{a}Coordinates")()) for a in "XYZ")
        return RectilinearGrid(axes, **_grid_data(data))
    if isinstance(data, vtk.vtkStructuredGrid):
        dims = [0, 0, 0]
        data.GetDimensions(dims)
        points = vtk_to_numpy(data.GetPoints().GetData()).reshape((*dims, 3), order="F")
        return StructuredGrid(points, **_grid_data(data))
    raise TypeError(f"Unsupported VTK dataset: {type(data).__name__}")


def to_vtk(obj):
    import vtk

    if isinstance(obj, (UniformGrid, SampledField)):
        return _to_image(obj)
    if isinstance(obj, (PointCloud, TriangleMesh, LineMesh)):
        return _polydata(obj)
    if isinstance(obj, (Octree, Quadtree, AdaptiveGrid)):
        return to_htg(obj)
    if isinstance(obj, RectilinearGrid):
        data = vtk.vtkRectilinearGrid()
        for axis, values in zip("XYZ", obj.axes):
            getattr(data, f"Set{axis}Coordinates")(_as_vtk(values))
    elif isinstance(obj, StructuredGrid):
        data = vtk.vtkStructuredGrid()
        points = vtk.vtkPoints()
        points.SetData(_as_vtk(obj.points.reshape(-1, 3, order="F")))
        data.SetPoints(points)
    else:
        raise TypeError(f"Unsupported geometry: {type(obj).__name__}")
    data.SetDimensions(*obj.dimensions)
    _attach_grid(data, obj)
    return data
