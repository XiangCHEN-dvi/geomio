from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from ...geometry.arrays import integer_cast
from .surface import merge_triangles


def read_usd(path):
    from pxr import Usd, UsdGeom

    stage = Usd.Stage.Open(path)
    cache = UsdGeom.XformCache()

    def parts():
        for prim in stage.Traverse():
            if not prim.IsA(UsdGeom.Mesh):
                continue
            mesh = UsdGeom.Mesh(prim)
            points = np.asarray(mesh.GetPointsAttr().Get())
            transform = np.asarray(cache.GetLocalToWorldTransform(prim))
            xyz = points @ transform[:3, :3] + transform[3, :3]
            ids = np.asarray(mesh.GetFaceVertexIndicesAttr().Get())
            counts = np.asarray(mesh.GetFaceVertexCountsAttr().Get())
            if counts.sum() != len(ids) or np.any(counts < 3):
                raise ValueError("Invalid USD face sizes")
            if (counts == 3).all():
                faces = ids.reshape(-1, 3)
            else:
                faces = _triangulate(xyz, counts, ids)
            if (mesh.GetOrientationAttr().Get() == "leftHanded") != (
                np.linalg.det(transform[:3, :3]) < 0
            ):
                faces = faces[:, ::-1]
            yield xyz, faces

    return merge_triangles(parts())


def _triangulate(xyz, counts, ids):
    import vtk
    from vtk.util.numpy_support import (
        numpy_to_vtk,
        numpy_to_vtkIdTypeArray,
        vtk_to_numpy,
    )

    if ids.min() < 0 or ids.max() >= len(xyz):
        raise ValueError("Invalid polygon vertex index")
    points = vtk.vtkPoints()
    points.SetData(numpy_to_vtk(xyz, deep=True))
    poly = vtk.vtkPolyData()
    poly.SetPoints(points)
    cells = vtk.vtkCellArray()
    cells.SetData(
        numpy_to_vtkIdTypeArray(np.r_[0, counts.cumsum()].astype(np.int64), deep=True),
        numpy_to_vtkIdTypeArray(ids.astype(np.int64), deep=True),
    )
    poly.SetPolys(cells)
    filt = vtk.vtkTriangleFilter()
    filt.SetInputData(poly)
    filt.Update()
    return (
        vtk_to_numpy(filt.GetOutput().GetPolys().GetConnectivityArray())
        .reshape(-1, 3)
        .copy()
    )


def write_usd(obj, path):
    from pxr import Usd, UsdGeom, UsdUtils, Vt

    def export(filename):
        stage = Usd.Stage.CreateNew(filename)
        mesh = UsdGeom.Mesh.Define(stage, "/Mesh")
        stage.SetDefaultPrim(mesh.GetPrim())
        mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(obj.vertices.astype("f4")))
        mesh.CreateFaceVertexIndicesAttr(
            Vt.IntArray.FromNumpy(
                integer_cast(obj.cells.ravel(), np.int32, "USD indices")
            )
        )
        mesh.CreateFaceVertexCountsAttr(
            Vt.IntArray.FromNumpy(np.full(len(obj.cells), 3, dtype="i4"))
        )
        mesh.CreateSubdivisionSchemeAttr("none")
        stage.GetRootLayer().Save()

    if path.lower().endswith(".usdz"):
        with TemporaryDirectory() as d:
            asset = str(Path(d) / "mesh.usdc")
            export(asset)
            if not UsdUtils.CreateNewUsdzPackage(asset, path):
                raise OSError(f"Failed to write {path}")
    else:
        export(path)
