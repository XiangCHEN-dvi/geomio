from pathlib import Path

from ...adapters import from_vtk, to_vtk
from ...geometry import UnstructuredMesh, VolumeMesh

_TYPES = {
    ".vti": "ImageData",
    ".vtp": "PolyData",
    ".vts": "StructuredGrid",
    ".vtr": "RectilinearGrid",
    ".htg": "HyperTreeGrid",
}


def read_vtk(path):
    import vtk

    ext = Path(path).suffix.lower()
    if ext == ".vtk":
        reader = vtk.vtkDataSetReader()
    else:
        reader = getattr(vtk, "vtkXML" + _TYPES[ext] + "Reader")()
        if not reader.CanReadFile(path):
            raise ValueError(f"Invalid VTK file: {path}")
    reader.SetFileName(path)
    reader.Update()
    data = reader.GetOutput()
    if reader.GetErrorCode() or data is None:
        raise ValueError(f"Could not read {path}")
    if isinstance(data, vtk.vtkUnstructuredGrid):
        from .engineering import read_meshio

        return read_meshio(path)
    return from_vtk(data)


def write_vtk(obj, path):
    import vtk

    ext = Path(path).suffix.lower()
    if isinstance(obj, (VolumeMesh, UnstructuredMesh)):
        from .engineering import write_meshio

        return write_meshio(obj, path)
    data = to_vtk(obj)
    if ext == ".vtk":
        if not data.IsA("vtkDataSet"):
            raise ValueError("Use .htg for HyperTreeGrid")
        if data.IsA("vtkImageData") and not data.GetDirectionMatrix().IsIdentity():
            raise ValueError(
                "Legacy VTK cannot preserve grid direction. Use .vti instead."
            )
        writer = vtk.vtkDataSetWriter()
        writer.SetFileTypeToBinary()
    else:
        if not data.IsA("vtk" + _TYPES[ext]):
            raise ValueError(f"{data.GetClassName()} cannot be saved as {ext}")
        writer = getattr(vtk, "vtkXML" + _TYPES[ext] + "Writer")()
    writer.SetFileName(path)
    writer.SetInputData(data)
    if not writer.Write() or writer.GetErrorCode():
        raise OSError(f"Failed to write {path}")
