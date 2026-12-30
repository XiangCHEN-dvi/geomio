# Visualization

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

## Representations and display styles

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

## Desktop compatibility

The viewer uses Qt and VTK. Only Windows x64 with CPython 3.12 has been
tested interactively. For the locked `viewer` extra on CPython 3.12, all
dependencies have compatible wheel tags for Windows x64, Linux x86-64
with glibc 2.34 and macOS 15 on Apple Silicon. This checks package
availability only. Rendering also requires a working graphical session,
the Qt platform libraries and an OpenGL driver.

The locked dependencies lack a full set of wheels for Intel Macs, Linux
ARM64 and Windows ARM64. For example, the pinned VTK build has no Linux
or Windows ARM64 wheel. Recheck platform coverage when updating `uv.lock`.
