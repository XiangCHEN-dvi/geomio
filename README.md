# geomio

Read, write, convert and visualize 3D geometry through one Python interface.
The import name is `geomio`. Each `Geometry` has a family (`geotype`)
and a specific data representation (`representation`) defined by its class.

## Get started with uv

Run from the repository root. The project pins Python 3.12 in
`.python-version`. The package declares Python 3.10–3.12 support based on
the available backend wheels. The examples have been tested on Windows with 3.12.

```sh
uv sync --locked --all-extras
uv run --locked --all-extras python examples/01_sample_mesh.py
```

Each example runs independently. Replace the script name in the command
above to try another task. Scripts write to `examples/output/` and resolve
the bundled assets relative to the script. The Python snippets below use
paths relative to the current working directory.

The examples use two Stanford scans, NIST's CTC-01 CAD benchmark and a
cube frame generated with geomio. The Stanford scans have commercial use
restrictions. See [asset sources and redistribution terms](assets/README.md)
for details and the voxel generation command.

### Examples

| Task | What to look for | Output files |
| --- | --- | --- |
| [01 · Sample a mesh](examples/01_sample_mesh.py) | Convert the Stanford Bunny to GLB and sample 5,000 surface points with a fixed seed. | `bunny.glb`, `bunny_points.ply` |
| [02 · Create Gaussian splats](examples/02_create_splats.py) | Initialize three colored splats from NumPy arrays and check the decoded colors. | `rgb.splat` |
| [03 · Tessellate a CAD part](examples/03_tessellate_cad.py) | Preserve NIST CTC-01 as a BRep and tessellate its solid for STL. | `nist_ctc_01.brep`, `nist_ctc_01.stl` |
| [04 · Draw a quarter circle](examples/04_draw_arc.py) | Compare a rational NURBS arc with its 16 straight DXF segments. | `arc.3dm`, `arc.dxf` |
| [05 · Mesh colored voxels](examples/05_mesh_voxels.py) | Convert an 8 × 8 × 8 cube frame to an octree, 80 colored hexahedra and an exterior mesh. | `occupancy.htg`, `voxels.vtu`, `exterior.stl` |
| [06 · Extract a sphere](examples/06_extract_sphere.py) | Sample a signed distance field at cell centers and extract its zero isosurface. | `sphere.npz`, `sphere.obj` |
| [07 · Store a sparse field](examples/07_store_sparse_field.py) | Select a named OpenVDB grid and fill missing samples from its background. | `smoke.vdb` |
| [08 · Voxelize a solid](examples/08_voxelize_solid.py) | Convert a Trimesh box to a filled occupancy mask and pass it to VTK. | `solid.vti` |

Example 02 needs only the core package. The others use the `io` extra.
Example 07 needs Python 3.11 or 3.12. All run without opening a window.
To inspect the point cloud interactively, uncomment `cloud.visualize()`
in example 01 on a graphical desktop with the `viewer` extra installed.

### Installation options

The development group includes the standard I/O adapters. OpenVDB requires
Python 3.11 or 3.12, including when installing all extras.

| Environment | Command |
| --- | --- |
| Core geometry, NPY, NPZ and SPLAT with NumPy alone | `uv sync --locked --no-dev` |
| Standard file adapters, conversions and BRep kernels | `uv sync --locked --no-dev --extra io` |
| Interactive Qt and VTK viewer with standard adapters | `uv sync --locked --no-dev --extra viewer` |
| All adapters including SPZ and KSPLAT | `uv sync --locked --no-dev --all-extras` |

For package installs, use `geomio`, `geomio[io]` or `geomio[io,gaussian]` respectively.
No desktop CAD or DCC application is needed.

```python
import geomio

obj = geomio.read("assets/stanford_bunny.ply")
assert isinstance(obj, geomio.Mesh)
assert obj.representation == "triangle_mesh"
obj.write("bunny.glb")
obj.write("bunny.pcd", number_of_points=5000)
grid = geomio.convert(obj, "grid", voxel_size=0.005)
grid.write("bunny.vox")
# obj.visualize()  # Requires a graphical desktop.
```

## Geometry model

Construct data with concrete classes. Pass a family name to `convert()` for
the default target or a concrete class for a specific representation.
Construct geometry from NumPy arrays or numeric sequences. The only class with
a native `model` is `BRep`. Other objects keep their geometry in NumPy arrays
and their metadata in Python values and arrays. File adapters copy backend
buffers into writable NumPy storage. Constructors may reuse writable arrays
that already own their memory. Use `.copy()` when you want independent input
and output buffers.

### Array and topology contracts

- Positions, vertices, NURBS control points and grid coordinates must be
  finite. Float32 and float64 coordinates retain their precision. Integer
  coordinates in the range ±2^53 convert to float64. Larger integer
  coordinates are rejected. Lattice origins, spacing and directions use float64.
- Connectivity, set membership, voxel indices, tree leaves and adaptive
  tree links use signed int64. Constructors reject overflow before casting.
  Sparse lattice indices can be negative. Mesh and set references are
  zero-based and must fall within their target arrays.
- `CellBlock` checks the width of vertex, line, triangle, quad, tetra,
  pyramid, wedge and hexahedron cells. Other backend-specific kinds retain
  their connectivity without a fixed-width rule. These checks do not
  establish manifoldness or element quality.
- Field samples and user attributes retain their input dtypes in memory.
  Attribute and set names must be nonempty strings without NUL characters.
  Metadata is a string-keyed dictionary of portable Python and NumPy values.
  Format support for metadata varies. Validation runs at construction time,
  so take care when editing writable arrays in place.

```python
import numpy as np
import geomio

cloud = geomio.PointCloud(np.eye(3), attributes={"colors": np.eye(3)})
mesh = geomio.TriangleMesh(
    vertices=cloud.positions.copy(),
    cells=np.array([[0, 1, 2]]),
    vertex_attributes={"colors": cloud.colors.copy()},
    cell_attributes={"label": np.array([7])},
)
assert mesh.cell_kind == "triangle"
assert mesh.cells.dtype == np.int64
triangle = mesh.vertices[mesh.cells[0]]
assert triangle.shape == (3, 3)
voxels = geomio.VoxelGrid([[0, 0, 1]], voxel_size=0.5)
np.testing.assert_allclose(voxels.centers, [[0.25, 0.25, 0.75]])
```

Use the [adapters](src/geomio/adapters/) to exchange in-memory geometry with
other libraries. Install the `io` extra for these functions. Attribute support
depends on the bridge and direction of conversion.

| Bridge | Supported representations |
| --- | --- |
| `geomio.to_open3d(obj)`, `geomio.from_open3d(model)` | Point clouds, triangle meshes and voxel grids |
| `geomio.to_trimesh(mesh)`, `geomio.from_trimesh(model)` | Triangle meshes. Export includes vertex colors and normals. Import reads vertex or face colors. |
| `geomio.to_meshio(mesh)`, `geomio.from_meshio(model)` | Line, triangle, volume and unstructured meshes. Tagged or mixed meshes use ordered `CellBlock` objects. |
| `geomio.to_vtk(obj)`, `geomio.from_vtk(data)` | PolyData, uniform, structured and rectilinear grids, `Quadtree`, `Octree`, `AdaptiveGrid` and `SampledField` |

The meshio bridge copies arrays by default. Use `geomio.from_meshio(model, copy=False)`
to allow shared storage when you control the lifetime and mutation of both objects.

### Geometry families

| Family | Abstract class | Concrete classes |
| --- | --- | --- |
| `point` | `Point` | `PointCloud`, `GaussianSplat` |
| `mesh` | `Mesh` | `TriangleMesh`, `LineMesh`, `VolumeMesh`, `UnstructuredMesh` |
| `cad` | `CAD` | `BRep`, `NURBS`, `Drawing`, `RhinoModel` |
| `grid` | `Grid` | `VoxelGrid`, `SparseGrid`, `UniformGrid`, `Quadtree`, `Octree`, `OccupancyOctree`, `AdaptiveGrid`, `RectilinearGrid`, `StructuredGrid` |
| `field` | `Field` | `SampledField`, `SparseField` |

The concrete class determines which writers can handle the object.

- `PointCloud.positions` and `TriangleMesh.vertices` have shape `(N, 3)`.
  `TriangleMesh.faces` has shape `(F, 3)` with zero-based integer indices.
  Point, vertex and face attributes have one row per corresponding element.
  Use `colors` for RGB values in [0, 1] and `normals` for three-component normals.
- `GaussianSplat` stores NumPy arrays for positions and linear scales
  `(N, 3)`, unit quaternions `(N, 4)` in wxyz order, opacity `(N,)` in
  [0, 1] and RGB spherical harmonic coefficients `(N, K, 3)`.
- `LineMesh` and `VolumeMesh` take vertices `(N, 3)` and integer cell indices.
  Each row contains two indices for lines, four for tetrahedra or eight for
  hexahedra. All three indexed mesh constructors take `cells=` and
  `cell_attributes=`. The connectivity determines `cell_kind`.
  `TriangleMesh.faces` and `TriangleMesh.face_attributes` expose those
  arrays and attributes as read-only properties. The underlying arrays
  remain writable.
- `NURBS` takes a control point array `(N, 3)` or `(N, M, 3)`, positive
  weights, and one degree and full knot vector per parameter axis.
- `VoxelGrid.indices` holds occupied cells as an integer `(N, 3)` array.
  `centers` computes world coordinates from `origin` and `voxel_size`.
- `Quadtree` and `Octree` store sparse, non-overlapping leaves as
  `(depth, x, y)` or `(depth, x, y, z)`. A leaf has side length
  `size / 2**depth` and integer indices relative to the root at `origin`.
  The in-memory depth range is 0 through 62. HTG export is limited to 30.
- `SampledField` uses a `UniformGrid` and `SparseField` uses a `SparseGrid`.
  Both accept `name=`, keyword-only `metadata=` and a `kind` of `scalar`,
  `density`, `occupancy`, `sdf`, `udf`, `tsdf` or `vector`. Vector samples
  use a final axis of length three. Both classes infer scalar or vector
  from the values when `kind` is omitted. Use `kind=` to specify distance,
  density or occupancy semantics independently of the display name.
- Set `association="point"` or `association="cell"` (default) on the grid.
  Both field classes expose the grid's association as a read-only property.
  For a uniform grid, point dimensions equal the sample shape for point
  samples and add one per axis for cell samples.

```python
import numpy as np
import geomio

tree = geomio.Octree(leaves=[(1, 0, 0, 0), (2, 3, 3, 3)])
grid = geomio.UniformGrid(shape=(8, 8, 8), spacing=(0.5, 0.5, 0.5))
density = geomio.SampledField(grid, np.zeros(grid.shape), kind="density")
tree.write("cells.htg")
density.write("density.vti")
assert geomio.read("density.vti").kind == "density"
assert density.grid is grid
assert density.geotype == "field" and tree.geotype == "grid"
```

See [the signed distance example](examples/06_extract_sphere.py) for a sphere
sampled on a uniform grid.

## Supported file formats

The [registry](src/geomio/io/registry.py) recognizes 67 suffixes.
64 have readers and writers, including two optional Gaussian codecs.
The other three are read-only. These counts include aliases. The tables
describe supported geometry subsets, not full document fidelity.
Paths accept strings or `pathlib.Path`. Keep companion files such as
MetaImage and NRRD data next to their headers.

### Point

| Geometry | File suffixes | Access | Backend |
| --- | --- | --- | --- |
| Point clouds | `.pcd` `.xyz` `.xyzn` `.xyzrgb` `.pts` | Read/write | Open3D |
| Point clouds with numeric properties | `.ply` `.vtp` `.vtk` | Read/write | Open3D, plyfile, VTK |
| LiDAR | `.las` `.laz` | Read/write | laspy, lazrs, pyproj |
| Cloud Optimized Point Cloud | `.copc.laz` | Read only | laspy, lazrs |
| Registered scans | `.e57` | Read/write | pye57 |
| Gaussian splats | `.ply` `.splat` | Read/write | plyfile, NumPy |
| Compressed Gaussian splats | `.spz` `.ksplat` | Read/write with `gaussian` | GaussForge |

- XYZN needs normals and XYZRGB needs colors. `PointCloud.attributes` maps
  names to per-point arrays. LAS metadata stores version, point format,
  scale and offset arrays, and CRS as WKT. Custom header records are omitted.
  COPC imports all points in memory. LAS/LAZ writes do not build a COPC index.
  E57 scans are transformed into world coordinates and merged, with RGB
  and intensity retained when common to all scans. Export writes one scan.
- PLY dispatch distinguishes INRIA Gaussian attributes, faces, edges and
  ordinary vertices. Point PLY stores scalar numeric properties. Wider
  integers such as tree depths are narrowed to signed or unsigned 32-bit
  only when the entire column fits. Overflow raises `OverflowError`. Standard
  Gaussian PLY uses log scales, opacity logits, wxyz rotations and RGB SH
  coefficients. The 32-byte SPLAT layout quantizes color and rotation and
  accepts DC color only. SPZ and KSPLAT are lossy and support SH degrees 0–3
  on export. SPZ output uses version 3.

### Mesh

| Geometry | File suffixes | Access | Backend |
| --- | --- | --- | --- |
| Triangle surfaces | `.stl` `.obj` `.ply` `.off` `.gltf` `.glb` | Read/write | Open3D, Trimesh |
| Printing and exchange | `.3mf` `.dae` `.amf` | Read/write | Trimesh, pycollada, Assimp, CadQuery |
| Static triangle surfaces | `.fbx` `.3ds` | Read only | Assimp |
| Static USD mesh geometry | `.usd` `.usda` `.usdc` `.usdz` | Read/write | OpenUSD |
| Lines and triangles | `.ply` `.vtp` `.vtk` | Read/write | plyfile, VTK |
| Engineering meshes | `.msh` `.inp` `.bdf` `.nas` `.mesh` `.meshb` `.xdmf` `.xmf` `.vtu` `.vtk` | Read/write | meshio |

Mesh import targets geometry. Multi-object surface assets may be flattened
and triangulated. Materials, UVs, hierarchy, animations and arbitrary attributes
may be lost. USD reads mesh prims at default time and applies their world
transforms. USD export writes one mesh. GLB export uses Trimesh.

Engineering formats vary in supported cell types. Single, untagged blocks
can load as `LineMesh`, `TriangleMesh` or `VolumeMesh`. Mixed cells, tags or
attached fields use `UnstructuredMesh`. Its ordered `blocks` contain `CellBlock`
objects with `kind`, `indices`, `attributes` and `sets`. Repeated cell types
can appear in separate blocks. Vertex attributes, vertex sets and field data
are stored on the mesh.
Gmsh output uses MSH 2.2. INP and Nastran support covers mesh data only.

### CAD

| Geometry | File suffixes | Access | Backend |
| --- | --- | --- | --- |
| Boundary representation | `.stp` `.step` `.brep` `.igs` `.iges` | Read/write | CadQuery, Open CASCADE |
| Drawing entities | `.dxf` | Read/write | ezdxf |
| Curves, surfaces, BReps, meshes and points | `.3dm` | Read/write | rhino3dm |

- STEP, BREP and IGES use a CadQuery Workplane backed by Open CASCADE.
  A 3DM BRep retains its rhino3dm kernel object. Direct conversion between
  these kernels is unsupported. The viewer uses the available BRep kernel.
- DXF loads as `Drawing`. Its `records` preserve ordered group codes and
  typed values. For example, `entity.group(10)[0]` is the NumPy start
  point of a LINE. Access the entities section through `drawing.entities`.
  Export also accepts a `LineMesh` and writes LINE entities.
- A single unnamed 3DM geometry loads directly as `NURBS`, `BRep`,
  `PointCloud` or `TriangleMesh`. Named objects and collections use
  `RhinoModel.objects` and `RhinoModel.names`. Mesh quads are triangulated.
  Unsupported objects raise an error. Document layers, materials, assembly
  history and parametric constraints are outside this representation.

### Grid

| Geometry | File suffixes | Access | Backend |
| --- | --- | --- | --- |
| Colored voxel occupancy | `.vox` | Read/write | MidVoxIO, NumPy |
| Binary occupancy | `.binvox` | Read/write | Trimesh, NumPy |
| Uniform grids | `.vti` `.vtk` | Read/write | VTK |
| Rectilinear and curvilinear grids | `.vtr` `.vts` `.vtk` | Read/write | VTK |
| Quadtree and octree | `.htg` | Read/write | VTK HyperTreeGrid |
| Occupancy octrees | `.bt` `.ot` | Read/write | OctoMap |

- VOX supports one model with indices 0–255 per axis and up to 255 RGB colors.
  It omits the original world transform and voxel size. BINVOX stores cubic
  binary grids, without colors. Export fits the nonnegative indices into a
  cube up to 1024 cells per side. Empty outer margins can change.
- Plain single-root binary subdivisions in XY or XYZ map to `Quadtree` or
  `Octree` (export depth up to 30). More complex HTG files use
  `AdaptiveGrid` with root indices, child indices, a mask and cell arrays.
- `RectilinearGrid.axes` contains three coordinate arrays. `StructuredGrid.points`
  has shape `(X, Y, Z, 3)`. These grids and `UniformGrid` support
  `point_attributes`, `cell_attributes` and `field_data` dictionaries.
  An external VTK image loads as a `SampledField` when it has exactly one
  numeric scalar or three-component array, no field data and a valid
  sample shape. Other external images load as `UniformGrid`.
  The VTK image adapter reserves `__geomio_image_v1` in `field_data`.
  It stores grid association or the original field name, kind and boolean
  flag independently of VTK display names. A user grid with this reserved
  key raises `ValueError` on export. Without the marker, sampled fields
  infer scalar or vector type from the component count. A name such as
  `sdf` alone does not establish distance semantics.
  Legacy `.vtk` export rejects image grids and fields with nonidentity
  direction matrices. Use `.vti` to retain orientation.
- `OccupancyOctree` stores `(depth, x, y, z)` leaves and `log_odds`
  on a depth-16 lattice centered at zero. `resolution` is the finest cell size. OT preserves probabilities.
  BT writes thresholded occupancy. Use HTG for generic sparse tree leaves.

### Field

| Data | File suffixes | Access | Backend |
| --- | --- | --- | --- |
| Uniform scalar or vector samples | `.vti` `.vtk` | Read/write | VTK |
| OpenVDB active voxels | `.vdb` | Read/write on Python 3.11–3.12 | TinyVDB |
| Array data | `.npy` `.npz` | Read/write | NumPy |
| HDF5 and NetCDF data using the geomio layout | `.h5` `.hdf5` `.nc` | Read/write | h5py, netCDF4 |
| 3D spatial images | `.nrrd` `.nhdr` `.mha` `.mhd` `.nii` `.nii.gz` | Read/write | SimpleITK |
| Volumetric TIFF stacks | `.tif` `.tiff` | Read/write | SimpleITK |

`SampledField` uses `(X, Y, Z)` or `(X, Y, Z, 3)` arrays. The grid origin
is the corner of the first cell. Its first sample is half a spacing along
each oriented axis from that corner. VTK image I/O maps point and cell
arrays separately. Fields on unstructured meshes stay with their mesh.

NPZ, HDF5 and NetCDF store a `values` array plus `origin`, `spacing`,
`direction` (row-major 3×3), `kind`, `name` and `association`. NPZ uses
named arrays, HDF5 root attributes and NetCDF global attributes. NPY keeps
only values and loads with unit spacing, zero origin, identity direction
and cell association. NumPy input disables pickle. These array formats
and VTK images omit the arbitrary `field.metadata` dictionary.
Image formats may omit field semantics, and TIFF may lose spatial metadata.
Use NPZ or VTI for spatial field interchange. NIfTI uses SimpleITK's physical
coordinate convention. Only three-dimensional images are supported.

#### OpenVDB

Install the `io` extra on Python 3.11 or 3.12. The adapter uses
[TinyVDB](https://github.com/syoyo/tinyvdb) for file I/O. A read returns a
`SparseField` with one NumPy row per active index, including active values
equal to the background. No dense bounding box is allocated.

```python
import numpy as np
import geomio

grid = geomio.SparseGrid(
    indices=[[-4, 0, 1], [1000, 5, 2]],
    spacing=[0.1, 0.1, 0.2],
    origin=[0, 0, 0],
)
field = geomio.SparseField(
    grid, np.array([0.25, 1.0], dtype="f4"), kind="density", name="density"
)
field.write("smoke.vdb")
loaded = geomio.read("smoke.vdb", grid="density")
assert len(loaded.grid.indices) == 2
assert loaded.name == "density" and loaded.kind == "scalar"
```

- Single-grid files also accept `geomio.read(path)`. For a multi-grid file,
  supply a unique name or a zero-based index such as `grid=0`. The backend
  loads the file's grids before extracting one. Each write creates one grid.
- Scalar types are float32, float64, int32 and int64. Three-component
  vectors require float32. Indices must fit signed int32. Supported transforms
  use positive axis-aligned spacing and translation. The VDB sample at index
  zero is at `grid.origin + grid.spacing / 2` in geomio coordinates.
- Exporting a `SampledField` marks every sample active. An uncolored
  `VoxelGrid` exports integer occupancy. Use `SparseField` for explicit
  background values and activity.
- Only explicit active samples and the root background are exchanged.
  Internal tree topology, inactive tile values (including signed interiors
  of narrow-band level sets), grid class and custom metadata are not
  preserved on export. Read metadata is available via `loaded.metadata`.
  VDB imports default to cell association and scalar or vector kind.
  For a known signed distance grid, restore that interpretation with
  `geomio.convert(loaded, geomio.SampledField, kind="sdf")`.
  Boolean occupancy exports as int32 values 0 and 1. Native VDB boolean
  trees, point trees and rotated grids are unsupported.

### Outside the current adapters

NanoVDB (`.nvdb`) has no registered adapter. DWG,
Parasolid, ACIS and proprietary application-native CAD formats are excluded.
Neither scene editing nor proprietary desktop SDKs are required for the
geometry adapters above.

## Watertightness

Use `is_watertight()` on a geometry with an explicit surface or volume
boundary. The check uses the `io` extra and leaves the input unchanged.

```python
import geomio

bunny = geomio.read("assets/stanford_bunny.ply")
armadillo = geomio.read("assets/stanford_armadillo.ply")
assert not bunny.is_watertight()
assert armadillo.is_watertight()
```

- `TriangleMesh` merges exactly coincident vertices on a temporary copy
  to handle STL and texture seams. Empty surfaces, degenerate or repeated
  triangles, open or nonmanifold edges, nonmanifold vertices and
  self-intersections detected by Open3D fail the check. Triangle winding
  need not be consistent. SDF and occupancy queries use this same check.
- `VolumeMesh` checks the boundary, including cavity walls. This does
  not certify the quality or orientation of interior cells.
- `UnstructuredMesh` checks triangle and quad surfaces. If linear
  tetrahedra, hexahedra, pyramids or wedges exist, their boundary takes
  precedence over surface labels. Empty, point-only, line-only and 2D
  inputs return `False`. Unsupported cell types raise `NotImplementedError`.
- `BRep` checks native geometry without tessellation. Open CASCADE checks
  shape validity and shell closure, including shared-edge face compounds.
  Each component must pass independently. Rhino requires a valid manifold
  solid. For distance queries the resulting tessellation must also pass
  the triangle check.

For grids and fields, extract the intended boundary or isosurface first,
for example `geomio.convert(sdf, geomio.TriangleMesh, level=0).is_watertight()`.

## Conversion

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

### Direct conversions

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

### Methods and options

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
grid point generation (10 million), and octree expansion or grid meshing
(1 million). These are cell counts, not byte limits. Conversions can reuse
input arrays. Copy them before independent mutation.

### Automatic conversion on write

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

## Visualization

Open one or more files in the same desktop window. Omit the paths to start
with an empty window.

```sh
uv run --locked --extra viewer geomio-view assets/stanford_armadillo.ply
uv run --locked --extra viewer geomio-view --compare --link-cameras assets/stanford_bunny.ply assets/stanford_armadillo.ply
```

Use `uv run --locked --all-extras geomio-view` for the full set of readers,
including SPZ and KSPLAT. The viewer requires a graphical desktop with OpenGL.
The optional `viewer` extra includes the standard `io` dependencies and Qt.
The core package does not import Qt.

```python
import geomio

mesh = geomio.read("assets/stanford_armadillo.ply")
points = geomio.convert(mesh, geomio.PointCloud, method="vertices")
geomio.visualize([mesh, points], compare=True, link_cameras=True)
```

Drop files or use **Open files** (**Ctrl+O**, **Command+O** on macOS)
to add tabs. The tab row also holds **Compare** and **Link cameras**.
Hover over a tab for its path and type, or click its close button to
remove the preview.
Each tab retains its own camera and display settings by default.

- **Compare** tiles all open files. Click a tile or tab to select the
  model controlled by the side panel. Turn it off to show one tab at a time.
- **Link cameras** shares the selected view across all files, including
  hidden tabs and newly opened files. Rotation, pan, zoom and projection
  stay in sync. Zoom is relative to each preview's initial bounding box
  diagonal. This lets models in different units be compared visually
  without changing the source coordinates. It does not compare physical
  sizes. Unlink to move each camera independently from its current pose.

Both switches work independently. A single file path, an in-memory object
and a list or tuple mixing both are accepted by `geomio.visualize()`.
`obj.visualize()` opens a single object.

Drag with the left button to orbit, middle-drag to pan, scroll to zoom and
press **F** to fit. The side panel has preset views, orthographic projection,
shading, edges, wireframe, vertices, opacity, point size and background controls.

### Representations and display styles

**Representation** selects the data to view. **Display** controls how VTK
draws that representation. For example, open `assets/8x8x8.vox`, select
**Voxels** and choose **Shaded with edges**. Each exposed cell face has
four sides. Switch to **All edges** to inspect internal cell edges as well.

| Geometry | Viewer representations |
| --- | --- |
| Point clouds and Gaussian splats | RGB points. Gaussian ellipsoids use per-axis scale, quaternion rotation, opacity and DC color. **Centers** shows the point samples. |
| Lines and triangles | Original connectivity or original vertices. Triangle edges are visible in wireframe and edge modes. |
| Volume and mixed meshes | Native VTK cells, all edges or nodes. Linear blocks retain their cell types, including tetrahedra, wedges, pyramids, hexahedra and polygons. Unsupported block types fall back to nodes. |
| CAD | **BRep** shades tessellated faces and draws topology edges separately. **Topology edges** hides the faces. Rhino uses cached render meshes when available. NURBS offer sampled curves or quad patches and the original control net. DXF uses model-space paths and points. |
| Regular grids | Native image, rectilinear or structured cells, all edges or nodes. |
| Voxel and sparse grids | Shared hexahedral cells, all edges or centers. Above 250,000 active cells the viewer instances boxes at the original spacing and omits **All edges**. Point-associated sparse grids start at centers. |
| Trees | Quads or hexahedra at leaf resolution, including coarse and fine neighbors. Adaptive grids exclude masked leaves. Occupancy trees distinguish occupied leaves (log odds at least zero), all known leaves and centers. |
| Sampled fields | Scalar fields open on a color-mapped slice. Choose **Slice X**, **Slice Y** or **Slice Z** and move the slider. Three-dimensional scalar fields also offer volume rendering and adjustable isosurfaces. |
| Sparse fields | Active cells or sample positions. Scalar isosurfaces use the bounded dense conversion and may exceed its allocation limit. |
| Vector fields | Direction arrows scaled by magnitude, colored samples and magnitude slices on regular grids. |

Slices follow the grid's local axes, spacing and direction. Cell values
color individual quads. Point values interpolate between neighboring nodes.
The color range is shared across slices of a field. **Samples** and
**Vectors** use up to 500,000 samples and 30,000 arrows respectively.

**Isosurface** explicitly derives a surface. SDF and TSDF start at zero,
occupancy at 0.5. The viewer hides contour triangles and CAD tessellation
edges. Shading uses the GPU's internal primitives without changing the
source topology. Gaussian ellipsoids are geometric previews and do not
evaluate view-dependent spherical harmonics.

Preview counts describe the displayed geometry. File opening uses the first
VDB grid. To select another, call `geomio.read(path, grid=...).visualize()`.
A failed load leaves open tabs intact and the remaining files continue loading.

### Desktop compatibility

The viewer uses Qt and VTK. Only Windows x64 with CPython 3.12 has been
tested interactively. For the locked `viewer` extra on CPython 3.12, all
dependencies have compatible wheel tags for Windows x64, Linux x86-64
with glibc 2.34 and macOS 15 on Apple Silicon. This checks package
availability only. Rendering also requires a working graphical session,
the Qt platform libraries and an OpenGL driver.

The locked dependencies lack a full set of wheels for Intel Macs, Linux
ARM64 and Windows ARM64. For example, the pinned VTK build has no Linux
or Windows ARM64 wheel. Recheck platform coverage when updating `uv.lock`.

## Development

### Source layout

| Location | Responsibility |
| --- | --- |
| [geometry/](src/geomio/geometry/) | The five geometry families, NumPy array validation and BRep kernels |
| [adapters/](src/geomio/adapters/) | Object conversion for Open3D, Trimesh, meshio and VTK, independent of file paths |
| [io/registry.py](src/geomio/io/registry.py) | Supported suffixes, geometry types, reader and writer functions |
| [io/reader.py](src/geomio/io/reader.py) and [io/writer.py](src/geomio/io/writer.py) | File checks, format selection, dispatch and automatic conversion |
| [io/formats/](src/geomio/io/formats/) | File parsing and serialization grouped by format family |
| [conversion/](src/geomio/conversion/) | Sampling, mesh extraction, CAD tessellation, voxelization and field conversions |
| [conversion/registry.py](src/geomio/conversion/registry.py) | Direct conversion routes and default targets for each family |
| [utils/](src/geomio/utils/) | [Watertightness checks](src/geomio/utils/watertight.py) shared by geometry methods and distance queries |
| [visualization/](src/geomio/visualization/) | Geometry previews, VTK rendering and the Qt desktop viewer |

For example, reading an OBJ routes through `io/reader.py` and the registry
to `io/formats/surface.py`. The Open3D adapter converts the result to
`geometry.mesh.TriangleMesh`. Package initializers expose the public API.

To add a format, implement its file operations under `io/formats/`, register
the supported types and suffixes in `io/registry.py`, then update the tables
above and add format tests. Keep optional backend imports inside functions.

To add a conversion, implement it in the relevant module under `conversion/`,
register the source and target in `conversion/registry.py`, update the
[conversion table](#direct-conversions) and test the geometry and its attributes.
Keep inspection logic in `utils/` so callers can check geometry independently
of conversion.

### Environment and checks

Use `uv version` to inspect the project version and `uv version --bump patch`
when preparing a patch release. Manage runtime dependencies with `uv add`
and `uv remove`. Use `uv add --dev` for development tools. Commit
`pyproject.toml`, `uv.lock` and `.python-version` together when changing them.

```sh
uv lock --check
uv sync --locked --all-extras
uv pip check
uv run --locked --all-extras pytest -q
uv run --locked --all-extras ruff check src tests examples
uv run --locked --all-extras ruff format --check src tests examples
uv build
uv run --locked --all-extras python tests/check_wheel.py dist/geomio-0.0.1-py3-none-any.whl
```

Use the wheel filename printed by `uv build` for the current version.
The smoke test installs that wheel with its core dependencies in a fresh
environment and exercises conversion and NPZ I/O outside the checkout.
The pytest suite checks README tables against dispatch, file round trips,
field semantics, numeric limits and conversion chains.
