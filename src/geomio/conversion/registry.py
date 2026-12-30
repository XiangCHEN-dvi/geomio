"""Public conversion dispatch. Only explicitly registered routes are used."""

from functools import partial
from inspect import isabstract
from typing import get_args

from ..geometry import (
    NURBS,
    AdaptiveGrid,
    BRep,
    Drawing,
    Family,
    GaussianSplat,
    Geometry,
    LineMesh,
    OccupancyOctree,
    Octree,
    PointCloud,
    Quadtree,
    RectilinearGrid,
    SampledField,
    SparseField,
    SparseGrid,
    StructuredGrid,
    TriangleMesh,
    UniformGrid,
    UnstructuredMesh,
    VolumeMesh,
    VoxelGrid,
)
from . import cad, extraction, fields, grids, meshes, points


def _active_voxels(field):
    return grids.as_voxels(field.grid)


def _then(first, second):
    """Bind a fixed algorithm and an option-free output representation."""

    def route(obj, **options):
        return second(first(obj, **options))

    return route


def _tree_grid(target, tree, *, max_cells=1_000_000, **options):
    vox = grids.tree_voxels(tree, max_cells=max_cells, **options)
    if target is SparseGrid:
        return grids.as_sparse(vox)
    if target is SparseField:
        return fields.occupancy(vox)
    if target in (TriangleMesh, VolumeMesh):
        return (meshes.voxel_surface if target is TriangleMesh else meshes.volume)(
            vox, max_cells=max_cells
        )
    field = fields.dense_occupancy(vox, max_cells=max_cells)
    return fields.field_grid(field) if target is UniformGrid else field


def _uniform_occupancy(obj, *, max_cells=16_000_000):
    return fields.field_grid(fields.dense_occupancy(obj, max_cells=max_cells))


def _field_volume(field, *, threshold=None, max_cells=1_000_000):
    if isinstance(field, SparseField):
        if threshold is not None:
            raise ValueError("Sparse volume meshing uses all active indices")
        grid = field.grid
    else:
        grid = fields.occupied_grid(field, threshold=threshold)
    return meshes.volume(grid, max_cells=max_cells)


_ROUTES = {
    (PointCloud, VolumeMesh): points.tetrahedra,
    (VolumeMesh, LineMesh): meshes.edges,
    (VolumeMesh, BRep): _then(meshes.boundary, cad.faceted_brep),
    (LineMesh, Drawing): cad.line_drawing,
    (LineMesh, BRep): cad.line_brep,
    (Drawing, PointCloud): _then(cad.drawing_lines, points.vertices),
    (Drawing, BRep): _then(cad.drawing_lines, cad.line_brep),
    (NURBS, BRep): cad.nurbs_brep,
    (BRep, NURBS): cad.brep_nurbs,
    (BRep, LineMesh): cad.brep_lines,
    (BRep, VoxelGrid): cad.brep_grid,
    (BRep, SampledField): cad.brep_field,
    (SparseGrid, Octree): grids.voxel_tree,
    (StructuredGrid, RectilinearGrid): grids.separable,
    (UniformGrid, SparseGrid): fields.uniform_sparse,
    (UniformGrid, VoxelGrid): _then(fields.uniform_sparse, grids.as_voxels),
    (OccupancyOctree, Octree): grids.occupied_tree,
    (OccupancyOctree, VoxelGrid): grids.tree_voxels,
    (AdaptiveGrid, TriangleMesh): partial(extraction.extract, TriangleMesh),
    (AdaptiveGrid, UnstructuredMesh): extraction.adaptive_cells,
    (SampledField, Octree): _then(fields.occupied_voxels, grids.voxel_tree),
    (SparseField, Octree): _then(_active_voxels, grids.voxel_tree),
    (SampledField, RectilinearGrid): _then(fields.field_grid, grids.rectilinear),
    (SampledField, StructuredGrid): _then(fields.field_grid, grids.structured),
    (GaussianSplat, PointCloud): points.gaussian_centers,
    (PointCloud, GaussianSplat): points.initialize_gaussians,
    (PointCloud, TriangleMesh): points.reconstruct,
    (TriangleMesh, PointCloud): points.sample_surface,
    (TriangleMesh, BRep): cad.faceted_brep,
    (TriangleMesh, VoxelGrid): grids.voxelize_surface,
    (TriangleMesh, SampledField): fields.distance_field,
    (TriangleMesh, LineMesh): meshes.edges,
    (VolumeMesh, TriangleMesh): meshes.boundary,
    (BRep, TriangleMesh): cad.tessellate,
    (BRep, PointCloud): cad.brep_points,
    (Drawing, LineMesh): cad.drawing_lines,
    (NURBS, PointCloud): cad.nurbs_points,
    (NURBS, TriangleMesh): cad.nurbs_mesh,
    (NURBS, LineMesh): cad.nurbs_mesh,
    (VoxelGrid, SparseGrid): grids.as_sparse,
    (SparseGrid, VoxelGrid): grids.as_voxels,
    (VoxelGrid, Octree): grids.voxel_tree,
    (Octree, VoxelGrid): grids.tree_voxels,
    (Quadtree, TriangleMesh): meshes.quadtree_surface,
    (AdaptiveGrid, PointCloud): grids.adaptive_points,
    (UniformGrid, RectilinearGrid): grids.rectilinear,
    (UniformGrid, SampledField): fields.uniform_attribute,
    (SampledField, UniformGrid): fields.field_grid,
    (SampledField, SparseGrid): fields.occupied_grid,
    (SampledField, VoxelGrid): fields.occupied_voxels,
    (SampledField, SampledField): fields.change_kind,
    (SampledField, SparseField): fields.sparse,
    (SampledField, TriangleMesh): fields.isosurface,
    (SparseField, SparseGrid): lambda field: field.grid,
    (SparseField, VoxelGrid): _active_voxels,
    (SparseField, SampledField): fields.dense,
    (SparseField, TriangleMesh): fields.sparse_surface,
}

for _source in (StructuredGrid, RectilinearGrid):
    _ROUTES[_source, UniformGrid] = grids.uniform

for _source in (Octree, OccupancyOctree):
    for _target in (
        UniformGrid,
        SparseGrid,
        SampledField,
        SparseField,
        TriangleMesh,
        VolumeMesh,
    ):
        _ROUTES[_source, _target] = partial(_tree_grid, _target)

for _source in (Octree, Quadtree):
    _ROUTES[_source, LineMesh] = meshes.tree_edges
    _ROUTES[_source, AdaptiveGrid] = grids.adaptive

for _source, _voxelize in (
    (TriangleMesh, grids.voxelize_surface),
    (BRep, cad.brep_grid),
):
    _ROUTES[_source, SparseGrid] = _then(_voxelize, grids.as_sparse)
    _ROUTES[_source, Octree] = _then(_voxelize, grids.voxel_tree)
    _ROUTES[_source, SparseField] = _then(_voxelize, fields.occupancy)

for _source in (PointCloud, GaussianSplat):
    _ROUTES[_source, SparseGrid] = _then(grids.voxelize_points, grids.as_sparse)
    _ROUTES[_source, VoxelGrid] = grids.voxelize_points
    _ROUTES[_source, Octree] = grids.point_tree
    _ROUTES[_source, SampledField] = fields.point_occupancy
    _ROUTES[_source, SparseField] = fields.sparse_point_occupancy

for _source in (LineMesh, VolumeMesh, UnstructuredMesh):
    _ROUTES[_source, PointCloud] = points.vertices

for _source in (LineMesh, TriangleMesh, VolumeMesh):
    _ROUTES[_source, UnstructuredMesh] = meshes.unstructured
    _ROUTES[UnstructuredMesh, _source] = partial(meshes.indexed, _source)

for _source in (VoxelGrid, SparseGrid):
    _ROUTES[_source, UniformGrid] = _uniform_occupancy
    _ROUTES[_source, LineMesh] = meshes.grid_edges
    _ROUTES[_source, PointCloud] = grids.sparse_points
    _ROUTES[_source, TriangleMesh] = meshes.voxel_surface
    _ROUTES[_source, VolumeMesh] = meshes.volume
    _ROUTES[_source, SampledField] = fields.dense_occupancy
    _ROUTES[_source, SparseField] = fields.occupancy

for _source in (UniformGrid, RectilinearGrid, StructuredGrid):
    _ROUTES[_source, TriangleMesh] = partial(extraction.extract, TriangleMesh)
    _ROUTES[_source, LineMesh] = partial(extraction.extract, LineMesh)
    _ROUTES[_source, PointCloud] = grids.grid_points
    _ROUTES[_source, VolumeMesh] = meshes.volume

for _source in (UniformGrid, RectilinearGrid):
    _ROUTES[_source, StructuredGrid] = grids.structured

for _source in (Octree, Quadtree, OccupancyOctree):
    _ROUTES[_source, PointCloud] = grids.tree_points

for _source in (SampledField, SparseField):
    _ROUTES[_source, VolumeMesh] = _field_volume
    _ROUTES[_source, PointCloud] = fields.sample_points


def conversion_routes() -> frozenset[tuple[type[Geometry], type[Geometry]]]:
    """Return registered (source, target) class pairs, excluding implicit identities."""
    return frozenset(_ROUTES)


def _default(obj, target):
    if target == "point":
        return PointCloud
    if target == "mesh":
        if isinstance(obj, (UniformGrid, RectilinearGrid, StructuredGrid)):
            return VolumeMesh
        if isinstance(obj, Drawing) or (
            isinstance(obj, NURBS) and len(obj.degrees) == 1
        ):
            return LineMesh
        return TriangleMesh
    if target == "grid":
        if isinstance(obj, SampledField) and len(set(obj.grid.spacing)) > 1:
            return SparseGrid
        return SparseGrid if isinstance(obj, SparseField) else VoxelGrid
    if target == "field":
        return SparseField if isinstance(obj, SparseGrid) else SampledField
    return BRep


def convert(obj: Geometry, target: Family | type[Geometry], **options) -> Geometry:
    """Convert to a family's default or an explicit concrete geometry class.

    A same-family request keeps the input unless a field kind is requested.
    Concrete targets enable conversions within a family. See README for options.
    """
    if not isinstance(obj, Geometry):
        raise TypeError("Expected a geomio geometry")
    if isinstance(target, str):
        if target not in get_args(Family):
            raise ValueError(f"Unknown geometry family: {target}")
        if target == obj.geotype:
            target = type(obj)
        else:
            target = _default(obj, target)
    elif (
        not isinstance(target, type)
        or not issubclass(target, Geometry)
        or isabstract(target)
    ):
        raise TypeError("Expected a family name or concrete geometry class")
    if type(obj) is target and not options:
        return obj
    if (
        isinstance(obj, NURBS)
        and target in (LineMesh, TriangleMesh)
        and target is not _default(obj, "mesh")
    ):
        raise NotImplementedError(
            "Use LineMesh for curves and TriangleMesh for surfaces"
        )
    route = _ROUTES.get((type(obj), target))
    if route is None:
        raise NotImplementedError(
            f"Unsupported conversion: {obj.geotype} -> {target.geotype} ({obj.representation} -> {target.representation})"
        )
    return route(obj, **options)
