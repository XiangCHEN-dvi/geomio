# Supported file formats

The [registry](https://github.com/XiangCHEN-dvi/geomio/blob/main/src/geomio/io/registry.py) recognizes 67 suffixes.
64 have readers and writers, including two optional Gaussian codecs.
The other three are read-only. These counts include aliases. The tables
describe supported geometry subsets, not full document fidelity.
Paths accept strings or `pathlib.Path`. Keep companion files such as
MetaImage and NRRD data next to their headers.

## Point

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
  ordinary vertices. Point PLY stores scalar numeric properties. Use
  `colors` and `normals` for RGB and normal vectors. The writer rejects
  complete custom property groups `red/green/blue`, `nx/ny/nz` and
  `opacity/scale_0/rot_0` because the reader would reinterpret them. Wider
  integers such as tree depths are narrowed to signed or unsigned 32-bit
  only when the entire column fits. Overflow raises `OverflowError`. Standard
  Gaussian PLY uses log scales, opacity logits, wxyz rotations and RGB SH
  coefficients. The 32-byte SPLAT layout quantizes color and rotation and
  accepts DC color only. Positions and scales must remain finite in
  float32, and scales must remain positive. SPZ and KSPLAT are lossy and support SH degrees 0–3
  on export. SPZ output uses version 3.

## Mesh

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

## CAD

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

## Grid

| Geometry | File suffixes | Access | Backend |
| --- | --- | --- | --- |
| Colored voxel occupancy | `.vox` | Read/write | MidVoxIO, NumPy |
| Binary occupancy | `.binvox` | Read/write | Trimesh, NumPy |
| Uniform grids | `.vti` `.vtk` | Read/write | VTK |
| Rectilinear and curvilinear grids | `.vtr` `.vts` `.vtk` | Read/write | VTK |
| Quadtree and octree | `.htg` | Read/write | VTK HyperTreeGrid |
| Occupancy octrees | `.bt` `.ot` | Read/write | OctoMap |

- VOX supports one model with indices 0–255 per axis and up to 255 RGB colors.
  Coordinates are local to the model. MidVoxIO supplies the default palette
  when the file has no RGBA chunk.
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

## Field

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

### OpenVDB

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

## Outside the current adapters

NanoVDB (`.nvdb`) has no registered adapter. DWG,
Parasolid, ACIS and proprietary application-native CAD formats are excluded.
Neither scene editing nor proprietary desktop SDKs are required for the
geometry adapters above.
