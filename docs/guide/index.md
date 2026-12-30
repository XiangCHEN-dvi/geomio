# Geometry model

Construct data with concrete classes. Pass a family name to `convert()` for
the default target or a concrete class for a specific representation.
Construct geometry from NumPy arrays or numeric sequences. The only class with
a native `model` is `BRep`. Other objects keep their geometry in NumPy arrays
and their metadata in Python values and arrays. File adapters copy backend
buffers into writable NumPy storage. Constructors may reuse writable arrays
that already own their memory. Use `.copy()` when you want independent input
and output buffers.

## Array and topology contracts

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

Use the [adapters](https://github.com/XiangCHEN-dvi/geomio/tree/main/src/geomio/adapters/) to exchange in-memory geometry with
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

## Geometry families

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

See [the signed distance example](https://github.com/XiangCHEN-dvi/geomio/blob/main/examples/06_extract_sphere.py) for a sphere
sampled on a uniform grid.
