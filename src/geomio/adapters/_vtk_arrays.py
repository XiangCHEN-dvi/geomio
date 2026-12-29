import numpy as np


def as_vtk(values):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk

    values = np.atleast_1d(values)
    if values.ndim > 2:
        raise ValueError("VTK arrays must be scalar or vector columns")
    if values.dtype.kind in "SU":
        result = vtk.vtkStringArray()
        if values.ndim == 2:
            result.SetNumberOfComponents(values.shape[1])
        for value in values.astype(str).flat:
            result.InsertNextValue(value)
        return result
    if values.dtype == bool:
        values = values.astype(np.uint8)
    return numpy_to_vtk(np.ascontiguousarray(values), deep=True)


def extract(data, rows=None):
    from vtk.util.numpy_support import vtk_to_numpy

    attrs = {}
    for i in range(data.GetNumberOfArrays()):
        a = data.GetAbstractArray(i)
        name = a.GetName() or f"array_{i}"
        if name in attrs:
            raise ValueError(f"Duplicate VTK attribute {name}")
        if a.IsA("vtkStringArray"):
            values = np.array(
                [a.GetValue(j) for j in range(a.GetNumberOfValues())], dtype=str
            )
            if a.GetNumberOfComponents() > 1:
                values = values.reshape(-1, a.GetNumberOfComponents())
        else:
            values = vtk_to_numpy(a)
        attrs[name] = values.copy() if rows is None else values[rows]
    return attrs


def attach(data, attrs, rows=None):
    for name, values in attrs.items():
        if data.HasArray(name):
            raise ValueError(f"Duplicate VTK attribute {name}")
        a = as_vtk(values if rows is None else values[rows])
        a.SetName(name)
        data.AddArray(a)
