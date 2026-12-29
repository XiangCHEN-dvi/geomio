from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..geometry import (
    NURBS,
    AdaptiveGrid,
    BRep,
    Drawing,
    GaussianSplat,
    Geometry,
    LineMesh,
    OccupancyOctree,
    Octree,
    PointCloud,
    Quadtree,
    RectilinearGrid,
    RhinoModel,
    SampledField,
    SparseField,
    StructuredGrid,
    TriangleMesh,
    UniformGrid,
    UnstructuredMesh,
    VolumeMesh,
    VoxelGrid,
)
from .formats import (
    arrays,
    binvox,
    brep,
    dxf,
    e57,
    engineering,
    gaussian,
    images,
    las,
    octomap,
    ply,
    pointcloud,
    rhino,
    surface,
    usd,
    vdb,
    vox,
    vtk,
)


@dataclass(frozen=True)
class FileFormat:
    types: tuple[type[Geometry], ...]
    read: Callable[..., Geometry]
    write: Callable[..., None] | None
    supports_grid_selection: bool = False


FORMATS: dict[str, FileFormat] = {}


def _register(extensions, types, reader, writer=None, *, supports_grid_selection=False):
    spec = FileFormat(types, reader, writer, supports_grid_selection)
    for ext in extensions.split():
        if ext in FORMATS:
            raise ValueError(f"Duplicate format for {ext}")
        FORMATS[ext] = spec


_register(
    "pcd xyz xyzn xyzrgb pts",
    (PointCloud,),
    pointcloud.read_pointcloud,
    pointcloud.write_pointcloud,
)
_register(
    "ply",
    (PointCloud, TriangleMesh, GaussianSplat, LineMesh),
    ply.read_ply,
    ply.write_ply,
)
_register("splat", (GaussianSplat,), gaussian.read_splat, gaussian.write_splat)
_register(
    "spz ksplat", (GaussianSplat,), gaussian.read_compressed, gaussian.write_compressed
)
_register("las laz", (PointCloud,), las.read_las, las.write_las)
_register("copc.laz", (PointCloud,), las.read_las)
_register("e57", (PointCloud,), e57.read_e57, e57.write_e57)
_register(
    "stl obj off gltf glb", (TriangleMesh,), surface.read_mesh, surface.write_mesh
)
_register("3mf dae", (TriangleMesh,), surface.read_surface, surface.write_surface)
_register("fbx 3ds", (TriangleMesh,), surface.read_assimp)
_register("amf", (TriangleMesh,), surface.read_assimp, surface.write_amf)
_register("usd usda usdc usdz", (TriangleMesh,), usd.read_usd, usd.write_usd)
_elements = (LineMesh, TriangleMesh, VolumeMesh, UnstructuredMesh)
_register(
    "msh inp bdf nas mesh meshb xdmf xmf vtu",
    _elements,
    engineering.read_meshio,
    engineering.write_meshio,
)
_register("stp step brep", (BRep,), brep.read_brep, brep.write_brep)
_register("igs iges", (BRep,), brep.read_iges, brep.write_iges)
_register("dxf", (Drawing, LineMesh), dxf.read_dxf, dxf.write_dxf)
_register(
    "3dm",
    (RhinoModel, NURBS, BRep, TriangleMesh, PointCloud),
    rhino.read_3dm,
    rhino.write_3dm,
)
_register("vox", (VoxelGrid,), vox.read_vox, vox.write_vox)
_register(
    "vdb",
    (SparseField, SampledField, VoxelGrid),
    vdb.read_vdb,
    vdb.write_vdb,
    supports_grid_selection=True,
)
_register("binvox", (VoxelGrid,), binvox.read_binvox, binvox.write_binvox)
_register("bt ot", (OccupancyOctree,), octomap.read_octomap, octomap.write_octomap)
_register("htg", (Quadtree, Octree, AdaptiveGrid), vtk.read_vtk, vtk.write_vtk)
_register("vti", (UniformGrid, SampledField), vtk.read_vtk, vtk.write_vtk)
_register("vtr", (RectilinearGrid,), vtk.read_vtk, vtk.write_vtk)
_register("vts", (StructuredGrid,), vtk.read_vtk, vtk.write_vtk)
_register("vtp", (PointCloud, LineMesh, TriangleMesh), vtk.read_vtk, vtk.write_vtk)
_register(
    "vtk",
    (
        *_elements,
        PointCloud,
        UniformGrid,
        SampledField,
        RectilinearGrid,
        StructuredGrid,
    ),
    vtk.read_vtk,
    vtk.write_vtk,
)
_register("npy npz h5 hdf5 nc", (SampledField,), arrays.read_array, arrays.write_array)
_register(
    "nrrd nhdr mha mhd nii nii.gz tif tiff",
    (SampledField,),
    images.read_image,
    images.write_image,
)


_SUFFIXES = sorted(FORMATS, key=len, reverse=True)


def get_format(path: Path) -> FileFormat:
    name = path.name.lower()
    # Prefer compound suffixes such as .copc.laz over .laz.
    for suffix in _SUFFIXES:
        if name.endswith("." + suffix):
            return FORMATS[suffix]
    raise ValueError(f"Unsupported format: {path.suffix or '(none)'}")
