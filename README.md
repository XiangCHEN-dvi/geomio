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
for details and regeneration commands. The assets also include a smooth
[STEP trefoil](assets/trefoil.step) based on the homepage curve.

### Examples

<!-- examples:start -->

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

<!-- examples:end -->

### Installation options

The development group includes the standard I/O adapters. OpenVDB requires
Python 3.11 or 3.12, including when installing all extras.

| Environment | Command |
| --- | --- |
| Core geometry, NPY, NPZ and SPLAT with NumPy alone | `uv sync --locked --no-dev` |
| Standard file adapters, conversions and BRep kernels | `uv sync --locked --no-dev --extra io` |
| Interactive Qt and VTK viewer with standard adapters | `uv sync --locked --no-dev --extra viewer` |
| All adapters including SPZ and KSPLAT | `uv sync --locked --no-dev --all-extras` |

For package installs, use `geomio`, `geomio[io]`, `geomio[viewer]` or
`geomio[viewer,gaussian]` respectively.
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

## Documentation

- [Geometry model and array contracts](docs/guide/index.md)
- [Supported formats and limitations](docs/guide/formats.md)
- [Conversion routes and parameters](docs/guide/conversion.md)
- [Desktop viewer](docs/guide/viewer.md)
- [API Reference](docs/api.md) (the full member index is generated during the website build)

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

## Development

See [Contributing](docs/contributing.md) for the source layout, tests and
packaging checks. Run the full suite with Python 3.12 and Node.js 22 available.

```sh
uv run --locked --all-extras pytest -q
```

The [VitePress website](docs/) builds its API reference from the Python
package and [API descriptions](docs/reference_data.py). The examples come
from the table above and the corresponding scripts. To preview locally
after syncing the Python environment, run

```sh
cd docs
npm ci
npm run dev
```
