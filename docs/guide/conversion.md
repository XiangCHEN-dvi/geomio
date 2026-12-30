# Conversion

Use a family name for a default conversion or a concrete class to specify
the representation, including changes within a family. A request for the
current family or class without options returns the input object. Conversion
uses a direct route and does not search for intermediate representations.

```python
import numpy as np
import geomio

cloud = geomio.PointCloud([[0, 0, 0], [0.2, 0, 0], [1, 0, 0]])
voxels = geomio.convert(cloud, "grid", voxel_size=1.0)
surface = geomio.convert(voxels, "mesh")
edges = geomio.convert(surface, geomio.LineMesh)
points = geomio.convert(surface, "point", number_of_points=500, seed=7)
assert len(surface.faces) == 20  # Shared interior faces are removed.
assert len(points.positions) == 500

# The following queries use Open3D and VTK from the io extra.
sdf = geomio.convert(surface, "field", kind="sdf", voxel_size=0.1)
occupied = geomio.convert(sdf, "field", kind="occupancy")
iso = geomio.convert(sdf, "mesh", level=0.0)
assert np.array_equal(occupied.values, sdf.values <= 0)
```

## Direct conversions

Use `geomio.conversion.conversion_routes()` to get an immutable set of
registered source and target class pairs. Some routes require specific
geometry or options.

| Source | Concrete targets |
| --- | --- |
| `PointCloud` | `GaussianSplat`, `TriangleMesh`, `VolumeMesh`, `VoxelGrid`, `SparseGrid`, `Octree`, `SampledField`, `SparseField` |
| `GaussianSplat` | `PointCloud`, `VoxelGrid`, `SparseGrid`, `Octree`, `SampledField`, `SparseField` |
| `TriangleMesh` | `PointCloud`, `LineMesh`, `UnstructuredMesh`, `BRep`, `VoxelGrid`, `SparseGrid`, `Octree`, `SampledField`, `SparseField` |
| `LineMesh` | `PointCloud`, `UnstructuredMesh`, `BRep`, `Drawing` |
| `VolumeMesh` | `PointCloud`, `TriangleMesh`, `LineMesh`, `UnstructuredMesh`, `BRep` |
| `UnstructuredMesh` | `PointCloud`, `TriangleMesh`, `LineMesh`, `VolumeMesh` |
| `BRep` | `PointCloud`, `TriangleMesh`, `LineMesh`, `NURBS`, `VoxelGrid`, `SparseGrid`, `Octree`, `SampledField`, `SparseField` |
| `NURBS` | `PointCloud`, `TriangleMesh` (surface), `LineMesh` (curve), `BRep` |
| `Drawing` | `PointCloud`, `LineMesh`, `BRep` |
| `VoxelGrid` | `PointCloud`, `TriangleMesh`, `LineMesh`, `VolumeMesh`, `SparseGrid`, `UniformGrid`, `Octree`, `SampledField`, `SparseField` |
| `SparseGrid` | `PointCloud`, `TriangleMesh`, `LineMesh`, `VolumeMesh`, `VoxelGrid`, `UniformGrid`, `Octree`, `SampledField`, `SparseField` |
| `UniformGrid` | `PointCloud`, `TriangleMesh`, `LineMesh`, `VolumeMesh`, `VoxelGrid`, `SparseGrid`, `RectilinearGrid`, `StructuredGrid`, `SampledField` |
| `RectilinearGrid` | `PointCloud`, `TriangleMesh`, `LineMesh`, `VolumeMesh`, `UniformGrid`, `StructuredGrid` |
| `StructuredGrid` | `PointCloud`, `TriangleMesh`, `LineMesh`, `VolumeMesh`, `UniformGrid`, `RectilinearGrid` |
| `Quadtree` | `PointCloud`, `TriangleMesh`, `LineMesh`, `AdaptiveGrid` |
| `Octree` | `PointCloud`, `TriangleMesh`, `LineMesh`, `VolumeMesh`, `VoxelGrid`, `SparseGrid`, `UniformGrid`, `AdaptiveGrid`, `SampledField`, `SparseField` |
| `OccupancyOctree` | `PointCloud`, `TriangleMesh`, `VolumeMesh`, `VoxelGrid`, `SparseGrid`, `UniformGrid`, `Octree`, `SampledField`, `SparseField` |
| `AdaptiveGrid` | `PointCloud`, `TriangleMesh`, `UnstructuredMesh` |
| `SampledField` | `PointCloud`, `TriangleMesh`, `VolumeMesh`, `VoxelGrid`, `SparseGrid`, `UniformGrid`, `RectilinearGrid`, `StructuredGrid`, `Octree`, `SampledField`, `SparseField` |
| `SparseField` | `PointCloud`, `TriangleMesh`, `VolumeMesh`, `VoxelGrid`, `SparseGrid`, `Octree`, `SampledField` |

For a **different family**, `"point"` selects `PointCloud`. The default for
`"mesh"` is `TriangleMesh`, except for curves and drawings (`LineMesh`) and
uniform, rectilinear or structured grids (`VolumeMesh`). The default for
`"grid"` is `VoxelGrid`, except for sparse fields and anisotropic sampled
fields (`SparseGrid`). The default for `"field"` is `SampledField`, except
for `SparseGrid` (`SparseField`). For line, triangle and volume meshes,
`"cad"` selects a `BRep` of straight edges, facets or boundary facets respectively.
Convert individual geometries in `RhinoModel.objects` separately.

## Methods and options

Conversions use NumPy unless a backend is named below. Backend algorithms
require the `io` extra. Distances use the input coordinate units.

**Points and meshes**

- Point voxelization uses `voxel_size=0.01` and averages RGB within each
  occupied cell. The default corner is the coordinate minimum minus half a
  voxel. Supply `origin=(x, y, z)` for a fixed lattice. Point-to-field routes
  store binary occupancy. Gaussian voxelization uses center positions and
  DC colors. Scale, rotation and opacity do not affect occupancy.
- Gaussian to point cloud retains the DC color and opacity. Initializing
  Gaussians requires a positive `scale`. It creates isotropic splats with
  identity rotations and DC colors. Opacity defaults to the point attribute
  or 1.0. This initialization does not fit a radiance model.
- Triangle sampling uses area weights, `number_of_points=10000` and optional
  `seed`. Floating vertex attributes, colors and normals are interpolated.
  Other attributes use the vertex with the largest barycentric weight.
  Missing vertex colors or normals fall back to face values when present.
  Normals are normalized. Choose
  `method="vertices"` for original vertices. Other mesh types return vertices.
- Open3D reconstructs triangle surfaces with `method="alpha"` (default,
  `alpha=0.03`), `"convex_hull"`, `"ball_pivoting"` (provide positive
  `radii=[...]`) or `"poisson"` (`depth=8`, range 2-12). The last two
  require consistently oriented nonzero normals. Choose `VolumeMesh` for
  Delaunay tetrahedra with the original point attributes. VTK handles
  cospherical inputs rejected by Open3D. The tetrahedra fill the
  convex hull, including any cavities. Hull and tetrahedralization require
  at least four noncoplanar points.
- Open3D voxelizes triangle **surfaces** (`voxel_size=0.01`) for voxel,
  sparse grid, octree and sparse occupancy output. Use a sampled occupancy
  field for a watertight solid interior.
- Triangle to line extracts unique undirected edges. Volume to triangle
  removes shared faces and triangulates the exterior of conforming linear
  tetrahedra or hexahedra. Indexed meshes convert to a single cell block.
  The reverse requires one compatible cell type and consistent attributes.
  Conversion to an indexed mesh drops sets, block boundaries and field data.

- Volume edges include interior edges. For mixed `UnstructuredMesh` blocks,
  use `TriangleMesh, method="boundary"` or `LineMesh, method="edges"` to
  extract geometry with VTK. The default `method="indexed"` retains the
  single-cell-type requirement.

**CAD**

- Open CASCADE builds a faceted `BRep` from a `TriangleMesh` using
  `BRepBuilderAPI_MakeShapeOnMesh` from the `io` extra. Each triangle becomes
  one planar face. Adjacent faces share edges when they share vertex indices.
  Open meshes are accepted. Even for closed meshes the result is a compound
  of faces. The conversion does not sew a solid, fit smooth surfaces, merge
  coplanar triangles or transfer mesh attributes. Empty meshes and triangles
  with minimum altitude at or below the kernel tolerance raise `ValueError`.
  Detailed meshes can produce large CAD files.

  ```python
  import geomio

  mesh = geomio.TriangleMesh(
      vertices=[[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]],
      cells=[[0, 1, 2], [0, 2, 3]],
  )
  part = geomio.convert(mesh, geomio.BRep)  # Equivalent to convert(mesh, "cad").
  part.write("panel.brep")
  mesh.write("panel.step")  # Automatic conversion also works for BREP and IGES.
  ```

- CadQuery tessellates BReps with `tolerance=0.001` and
  `angular_tolerance=0.1`. Point sampling, surface voxelization and sampled
  distances use this tessellation. Line output instead follows topological
  edges with `resolution=32` for curves and endpoints for straight segments.
  These routes require the Open CASCADE kernel.
- A line mesh yields a compound of independent straight edges or a drawing
  of DXF LINE entities. Drawing conversion requires a nonempty list of LINEs.
- rhino3dm samples NURBS with `resolution=32` per parameter axis.
  Open CASCADE builds a BRep edge or face directly from poles, weights,
  degrees and knots. To extract a single NURBS from a BRep, select one
  edge or one untrimmed, nonperiodic rectangular surface patch first.

**Grids and trees**

- Voxel and sparse grids yield cell centers, hexahedra, unique edges,
  exposed triangles or occupancy fields. Voxel RGB transfers to points,
  volume cells and surface faces. Dense occupancy grids crop to active
  bounds. Voxel and octree output require isotropic spacing.
- Uniform grids yield sample centers. Rectilinear and structured grids
  yield nodes. VTK extracts boundary triangles or grid edges. For reverse
  conversion to a uniform lattice, supply at least two nodes per axis
  and choose `association="cell"` (default) or `"point"`. Coordinates must
  have constant axis increments within `atol=1e-8`. Structured to rectilinear
  requires separable axes. Rotated grids can use structured or uniform
  coordinates. These conversions preserve attributes without resampling.
- Uniform to sparse or voxel grid selects all samples if no attributes
  exist on the chosen association. Otherwise it thresholds a scalar
  attribute. Use `name=` to disambiguate and `threshold=` to set the cutoff.
- Tree point output includes leaf depth and size. Occupancy trees include
  free leaves and log odds in point output. Other targets retain known
  leaves with log odds at least `threshold=0`. Free and unknown regions
  become background. Octrees expand to the deepest selected leaf for
  regular grids, fields and surface or volume meshes. Use `depth=` for
  a finer lattice (maximum 62). Voxel to octree fits a power-of-two root
  and drops colors.
- Quadtree and octree edges follow leaves, so hanging nodes can remain.
  Quadtree faces are pairs of XY triangles. VTK converts both trees to
  adaptive grids and extracts unmasked centers, surfaces or unstructured
  cells from adaptive grids.

**Fields**

- Open3D evaluates mesh distances on a supplied `grid=UniformGrid(...)` or
  an automatically padded grid with `voxel_size=0.01`. Signed distances
  (`kind="sdf"`, negative inside) and `kind="occupancy"` require a
  watertight mesh. Use `kind="udf"` for unsigned distances to open surfaces.
  Mesh vertices and queries share a local origin before Open3D raycasting
  in float32. The output grid stays in world coordinates.
- Use `kind="occupancy"` on a sampled scalar field to threshold values.
  Distance fields select values at or below `threshold` (default 0).
  By default, occupancy selects values at least 0.5 and other scalar
  fields select positive values.
  An explicit threshold for these selects values at or above it.
- SimpleITK computes SDF, UDF and TSDF from nonempty occupancy, or from
  scalar and density fields with explicit `threshold=`. The signed Maurer
  transform uses physical spacing and requires orthonormal directions.
  Boundary samples inside the mask have zero distance. Outside the grid
  is empty. TSDF creation requires a positive `truncation=` in world units.
  SDF to TSDF clips distances. UDF takes the absolute value of SDF or
  TSDF, retaining any clipping. Lost signs or clipped distances cannot
  be recovered. Kind changes preserve the grid, name and metadata.
- Sampled field to voxel, sparse grid, octree or hexahedra uses the same
  threshold rule. Uniform, rectilinear and structured output attaches
  values under `name=`, the field name or its kind, in that order. A
  conflicting attribute raises an error. Sparse field to volume, octree or
  grid returns **all active indices**, including active background values.
  Point output includes a `values` attribute and the field name in point
  metadata. Converting a sampled field to `VoxelGrid`, `SparseGrid` or
  `SparseField` requires an identity direction matrix.
- Dense to sparse keeps all samples unless `active_only=True` excludes
  values equal to `background` (default 0). Sparse to dense crops to active
  bounds and fills gaps with the background. Empty sparse grids have no
  inferable bounds and raise `ValueError` on densification. Both routes
  preserve `kind`, `name`, `metadata` and grid association in memory. An explicit
  `kind=` on densification overrides the stored interpretation.
- VTK Flying Edges uses float64 scalar input for isosurfaces at
  `level=0` by default. Dense occupancy uses 0.5 and an exterior zero layer.
  Sparse fields require `level=` and use a dense bounding box with one
  layer of background.

The `max_cells` option limits dense field allocations (16 million by default),
grid and field point generation (10 million), and octree expansion or grid meshing
(1 million). These are cell counts, not byte limits. Conversions can reuse
input arrays. Copy them before independent mutation. Sparse fields count
active indices when generating points, regardless of the bounding box.

## Automatic conversion on write

If the writer already accepts the object, `write()` saves it directly.
Passing conversion options in this case raises `TypeError` before opening
the destination. To threshold a field before saving it, call
`geomio.convert(sdf, "field", kind="occupancy").write("mask.npz")`.

If the input type is unsupported and the format has a single target type,
`write()` forwards options to the direct conversion, even within a family. An octree
written to VOX expands to the deepest leaf level. A volume mesh written
to STL exports its boundary. These exports lose tree hierarchy
and interior cells respectively. Writing splats to PCD exports centers
and colors, dropping Gaussian parameters. Formats with multiple targets
such as PLY require an accepted input type. Call `convert()` first to
choose among targets. Unsupported routes raise `NotImplementedError`.
Unknown family names raise `ValueError`.

```python
import geomio

tree = geomio.Octree(leaves=[(1, 0, 0, 0), (2, 3, 3, 3)])
tree.write("cells.vox", max_cells=100000)
volume = geomio.convert(tree, geomio.VolumeMesh)
volume.write("boundary.stl")
```
