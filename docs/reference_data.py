"""Editorial content for the public API. Examples run independently."""

GROUPS = {
    "Core functions": "read write convert visualize",
    "Geometry": "Geometry Family",
    "Point": "Point PointCloud GaussianSplat",
    "Mesh": "Mesh TriangleMesh LineMesh VolumeMesh UnstructuredMesh CellBlock",
    "CAD": "CAD BRep NURBS Drawing DrawingRecord RhinoModel",
    "Grid": "Grid UniformGrid SparseGrid VoxelGrid RectilinearGrid StructuredGrid Quadtree Octree OccupancyOctree AdaptiveGrid",
    "Field": "Field FieldKind SampledField SparseField",
    "Adapters": "from_open3d to_open3d from_trimesh to_trimesh from_meshio to_meshio from_vtk to_vtk",
}

# Short descriptions appear both in the overview and on the individual pages.
SUMMARY = {
    "read": "Load one geometry from a path, matching the longest registered suffix.",
    "write": "Export an object, converting it when the format has one unambiguous target.",
    "convert": "Change geometry representation using a registered route.",
    "visualize": "Inspect files or in-memory objects in the Qt and VTK desktop viewer.",
    "Geometry": "Base interface for all geometry objects, with file export and desktop preview.",
    "Family": "String literals that identify the five geometry families.",
    "Point": "Base class for positions with per-point data.",
    "PointCloud": "Store XYZ samples with optional colors, normals and custom attributes.",
    "GaussianSplat": "Describe oriented 3D Gaussians with opacity and spherical harmonic color coefficients.",
    "Mesh": "Base class for vertices connected by explicit cells.",
    "LineMesh": "Represent segments as pairs of vertex indices.",
    "TriangleMesh": "Store a triangular surface with separate vertex and face attributes.",
    "VolumeMesh": "Represent a volume with tetrahedra or hexahedra of one kind.",
    "UnstructuredMesh": "Combine ordered blocks of different cell types, attributes and sets.",
    "CellBlock": "Group cells that share one connectivity layout within an unstructured mesh.",
    "CAD": "Base class for CAD curves, surfaces, boundary models and drawings.",
    "BRep": "Keep a native CadQuery or Rhino boundary representation for exact CAD operations.",
    "NURBS": "Define an untrimmed rational B-spline curve or surface in 3D.",
    "Drawing": "Keep ordered DXF records, including sections outside the drawing entities.",
    "DrawingRecord": "Pair ordered DXF group codes with their values, preserving repeated codes.",
    "RhinoModel": "Collect supported 3DM objects and optional names in file order.",
    "Grid": "Base class for spatial lattices, structured grids and tree partitions.",
    "UniformGrid": "Define a regular sampling lattice by shape, spacing, origin and orientation.",
    "SparseGrid": "Locate active indices on an unbounded lattice with per-axis spacing.",
    "VoxelGrid": "Represent occupied cubes of equal size with optional RGB colors.",
    "RectilinearGrid": "Form a Cartesian product of three explicit coordinate axes.",
    "StructuredGrid": "Specify each node of a logically rectangular grid with its own XYZ position.",
    "Quadtree": "Partition a square with non-overlapping leaves at different depths.",
    "Octree": "Partition a cube with sparse, non-overlapping leaves at different depths.",
    "OccupancyOctree": "Associate occupancy log odds with leaves on a depth-16 lattice centered at zero.",
    "AdaptiveGrid": "Store a forest of refined cells on rectilinear roots using explicit node links.",
    "Field": "Base class for spatial samples whose values have a specified meaning.",
    "FieldKind": "String literals describing how to interpret scalar or vector samples.",
    "SampledField": "Attach a dense scalar or vector array to a uniform grid in XYZ order.",
    "SparseField": "Store values at active indices and a background for missing samples.",
    "from_open3d": "Import a legacy Open3D point cloud, triangle mesh or voxel grid.",
    "to_open3d": "Build a legacy Open3D object for point, surface or voxel processing.",
    "from_trimesh": "Import a Trimesh surface and its vertex or face colors.",
    "to_trimesh": "Export a triangle surface without automatic Trimesh processing.",
    "from_meshio": "Import meshio cells, retaining mixed blocks, attributes and sets.",
    "to_meshio": "Build a meshio mesh from indexed cells or ordered cell blocks.",
    "from_vtk": "Recover geometry and attributes from a supported VTK dataset.",
    "to_vtk": "Build native VTK data for visualization and downstream filters.",
}

PARAMS = {
    "file_path": "String or Path. The filename selects the format, including compound suffixes such as `.nii.gz`.",
    "obj": "A geomio Geometry instance.",
    "read.grid": "OpenVDB grid name or zero-based integer index. Required for multi-grid files. Only the desktop viewer automatically selects the first grid.",
    "target": "A [Family](/api/Family) string or concrete Geometry class. Use a class to change representation within a family.",
    "convert.options": "Keyword arguments for the selected algorithm, for example `voxel_size`, `number_of_points` or `threshold`. Check [methods and options](/guide/conversion#methods-and-options).",
    "write.options": "Conversion arguments for a single-target format. Direct writes accept no options.",
    "visualize.obj": "A geometry, path, list or tuple of either. Omit to start with an empty window.",
    "compare": "Tile views side by side instead of opening individual tabs.",
    "link_cameras": "Synchronize camera direction and relative zoom across views.",
    "positions": "Finite XYZ coordinates, shape `(N, 3)`.",
    "attributes": "Named arrays with one row per element. Colors and normals have three components.",
    "metadata": "String-keyed dictionary of portable Python or NumPy values. Format support varies.",
    "scales": "Positive linear axis scales, shape `(N, 3)`. Exponentiate log scales before construction.",
    "rotations": "Unit quaternions, shape `(N, 4)`, ordered `w, x, y, z`.",
    "opacity": "Per-Gaussian opacity in [0, 1], shape `(N,)`.",
    "sh_coefficients": "Finite RGB spherical harmonic coefficients, shape `(N, K, 3)`, with at least one coefficient.",
    "vertices": "Finite vertex coordinates, shape `(V, 3)`.",
    "UnstructuredMesh.vertices": "Finite coordinates, shape `(V, 2)` or `(V, 3)`.",
    "LineMesh.cells": "Integer array `(M, 2)`. Each pair indexes the segment endpoints, starting at zero.",
    "TriangleMesh.cells": "Integer array `(M, 3)` of zero-based vertex indices. Winding determines face orientation.",
    "VolumeMesh.cells": "Zero-based integer indices, `(M, 4)` for tetrahedra or `(M, 8)` for hexahedra.",
    "vertex_attributes": "Named arrays with V rows. Use `(V, 3)` for colors or normals.",
    "cell_attributes": "Named arrays with one row per cell, in connectivity order.",
    "point_attributes": "Named arrays with one row per grid node, count `prod(dimensions)`.",
    "field_data": "Named arrays without a required leading dimension.",
    "blocks": "Ordered CellBlock objects sharing this vertex array. Repeated kinds remain separate.",
    "vertex_sets": "Named arrays of zero-based vertex indices.",
    "sets": "Named arrays of zero-based cell indices local to this block.",
    "CellBlock.kind": "Nonempty cell name. Fixed widths apply to vertex, line, triangle, quad, tetra, pyramid, wedge and hexahedron.",
    "CellBlock.indices": "Nonnegative integer connectivity `(M, K)`. The enclosing mesh checks the upper vertex bound.",
    "BRep.model": "A CadQuery Workplane or rhino3dm Brep. Install the `io` extra.",
    "control_points": "Finite positions, `(N, 3)` for curves or `(N, M, 3)` for surfaces.",
    "weights": "One finite positive weight per control point, shape `(N,)` or `(N, M)`.",
    "degrees": "One integer per parameter axis, at least one and less than that axis's control point count.",
    "knots": "One finite, nondecreasing vector per axis, length `count + degree + 1` including repetitions. The parameter domain must have positive length.",
    "records": "Sequence of DrawingRecord objects, stored as a tuple.",
    "DrawingRecord.kind": "DXF record name, for example `LINE` or `SECTION`.",
    "codes": "One integer group code per value, shape `(N,)`.",
    "DrawingRecord.values": "Ordered strings, bytes, integers, floats or 2D/3D vertex vectors.",
    "objects": "Ordered NURBS, BRep, PointCloud or TriangleMesh instances.",
    "names": "Optional Unicode string array `(N,)`, one name per object.",
    "indices": "Unique signed integer triples `(N, 3)`. Negative lattice indices are valid.",
    "origin": "World coordinates of the grid origin, shape `(3,)`. For cell samples this is the lower corner of cell zero.",
    "voxel_size": "Finite positive cube edge length in world units.",
    "colors": "Optional `(N, 3)` RGB rows aligned with occupied indices. Use values in [0, 1].",
    "spacing": "Three positive finite step lengths in XYZ order.",
    "association": "Use `cell` for samples at cell centers or `point` for samples on lattice nodes.",
    "shape": "Three positive sample counts `(nx, ny, nz)` in axis order.",
    "direction": "Finite, full-rank 3 × 3 orientation matrix. Columns give grid directions.",
    "axes": "Three nonempty 1D arrays of finite X, Y and Z coordinates. A singleton axis is allowed.",
    "points": "Finite node coordinates with shape `(nx, ny, nz, 3)`.",
    "Quadtree.origin": "Lower corner of the root square, shape `(2,)`.",
    "Octree.origin": "Lower corner of the root cube, shape `(3,)`.",
    "size": "Positive finite root edge length. At depth d, leaf width is `size / 2**d`.",
    "Quadtree.leaves": "Integer rows `(depth, x, y)`. Depth ranges from 0 to 62. Coordinates lie in `[0, 2**depth)`.",
    "Octree.leaves": "Integer rows `(depth, x, y, z)`. Depth ranges from 0 to 62. Coordinates lie in `[0, 2**depth)`.",
    "OccupancyOctree.leaves": "Integer rows `(depth, x, y, z)`. Depth ranges from 0 to 16. Coordinates lie in `[0, 2**depth)`.",
    "log_odds": "Finite occupancy log odds, shape `(N,)` in leaf order. Zero corresponds to probability 0.5.",
    "resolution": "Finite positive edge length of a depth-16 cell.",
    "roots": "Integer pairs `(root cell index, node index)` with unique root cells.",
    "children": "Integer array `(N, branch_factor**D)` where D counts non-singleton axes. Use an entire row of −1 for leaves. Parent indices precede children.",
    "mask": "Boolean or integer array `(N,)`. True marks a masked node.",
    "branch_factor": "Subdivisions per active axis, either 2 or 3.",
    "transposed": "Use VTK's transposed root indexing convention.",
    "AdaptiveGrid.cell_attributes": "Named arrays with one row per node, including internal nodes.",
    "SampledField.grid": "UniformGrid providing the sample shape and placement.",
    "SparseField.grid": "SparseGrid specifying active indices in value order.",
    "SampledField.values": "Scalar array matching `grid.shape`, or vectors with a trailing axis of length 3. Sample dtype is preserved.",
    "SparseField.values": "One scalar `(N,)` or vector `(N, 3)` per active index, even when the value equals the background.",
    "background": "Scalar or three-component vector for inactive locations. Scalars broadcast. Integer samples require an exactly representable background.",
    "kind": "A [FieldKind](/api/FieldKind). Omit to infer scalar or vector from rank. Unsigned distances must be nonnegative.",
    "name": "Field name without NUL characters. The empty string denotes an unnamed field.",
    "from_open3d.model": "An `open3d.geometry` PointCloud, TriangleMesh or VoxelGrid.",
    "to_open3d.obj": "PointCloud, TriangleMesh or VoxelGrid. Mesh and voxel indices must fit in signed 32 bits.",
    "from_trimesh.model": "A `trimesh.Trimesh` instance. Select a mesh from a scene first.",
    "to_trimesh.obj": "TriangleMesh with optional vertex colors and normals.",
    "m": "A `meshio.Mesh` with points, cell blocks and optional tags.",
    "copy": "Copy the source mesh first. False allows reuse of writable arrays that own their storage.",
    "to_meshio.obj": "LineMesh, TriangleMesh, VolumeMesh or UnstructuredMesh.",
    "data": "vtkImageData, vtkPolyData, vtkHyperTreeGrid, vtkRectilinearGrid or vtkStructuredGrid.",
    "to_vtk.obj": "UniformGrid, SampledField, PointCloud, TriangleMesh, LineMesh, Octree, Quadtree, AdaptiveGrid, RectilinearGrid or StructuredGrid.",
}

RETURNS = {
    "read": "A concrete Geometry. Inspect `geotype` and `representation` when a suffix supports several types.",
    "write": "None. Creates or replaces the output file. Use `obj.write(path)` for the equivalent instance call.",
    "convert": "A geometry of the requested or inferred type. A same-type request without options returns the original object. Routes do not chain automatically.",
    "visualize": "None. Requires a graphical desktop and the `viewer` extra. Use `obj.visualize()` for a single geometry.",
    "from_open3d": "PointCloud, TriangleMesh or VoxelGrid. Recognized data includes point covariances, triangle UVs, material IDs and textures.",
    "to_open3d": "The corresponding `open3d.geometry` object. Custom attribute dictionaries do not transfer wholesale.",
    "from_trimesh": "TriangleMesh. Vertex or face RGB is normalized to [0, 1]. Alpha is discarded.",
    "to_trimesh": "A `trimesh.Trimesh` with processing disabled. Vertex colors are clipped to [0, 1] and quantized to bytes.",
    "from_meshio": "LineMesh, TriangleMesh or VolumeMesh for one supported untagged block. Other layouts return UnstructuredMesh.",
    "to_meshio": "A `meshio.Mesh` with connectivity and attribute arrays grouped by block.",
    "from_vtk": "A grid, sampled field, point cloud or mesh according to dataset topology and stored metadata.",
    "to_vtk": "vtkImageData for uniform grids and dense fields, vtkPolyData for points and surface or line meshes, vtkHyperTreeGrid for trees, or a corresponding structured or rectilinear grid.",
}

ERRORS = {
    "read": "`FileNotFoundError` for a missing file with a recognized suffix. `ValueError` for empty files, unknown suffixes, grid selection outside VDB, or a missing or ambiguous multi-grid selection.",
    "write": "`ValueError` for an unknown suffix. `TypeError` for options on a direct write. `NotImplementedError` for read-only or incompatible formats. `OSError` if the file cannot be written.",
    "convert": "`TypeError` for an invalid source or abstract target. `ValueError` for an unknown family. `NotImplementedError` for an unavailable route, including a curve requested as a triangle mesh.",
    "visualize": "`TypeError` for an invalid source. `ImportError` if the Qt or VTK viewer dependencies are missing.",
    "PointCloud": "`ValueError` for invalid positions or mismatched attribute rows. `TypeError` for invalid metadata.",
    "GaussianSplat": "`ValueError` for inconsistent shapes, nonfinite values, nonpositive scales, non-unit rotations or opacity outside [0, 1].",
    "UnstructuredMesh": "`TypeError` for non-CellBlock entries. `ValueError` for invalid coordinate dimensions or vertex references.",
    "CellBlock": "`ValueError` for an empty kind, negative indices, invalid fixed width or out-of-range set membership.",
    "BRep": "`TypeError` for other native objects. Calling `workplane()` on a Rhino model also raises TypeError.",
    "NURBS": "`ValueError` for nonpositive weights, invalid degrees, malformed knot vectors or an empty parameter domain.",
    "Drawing": "`TypeError` if any entry is not a DrawingRecord.",
    "DrawingRecord": "`TypeError` for unsupported values or a non-string kind. `ValueError` for mismatched code counts or invalid vertex dimensions.",
    "RhinoModel": "`TypeError` for unsupported objects or non-Unicode names. `ValueError` if the name count differs from the object count.",
    "VoxelGrid": "`ValueError` for duplicate indices, nonpositive or nonfinite size, or misaligned colors.",
    "SparseGrid": "`ValueError` for duplicate indices, invalid association or nonpositive spacing.",
    "UniformGrid": "`ValueError` for invalid shape, spacing, association or a singular direction matrix.",
    "RectilinearGrid": "`ValueError` for missing or empty axes, nonfinite coordinates or misaligned attributes.",
    "StructuredGrid": "`ValueError` for invalid point dimensions, nonfinite coordinates or misaligned attributes.",
    "OccupancyOctree": "`ValueError` for overlapping or out-of-bounds leaves, depth above 16, invalid resolution or mismatched log odds.",
    "AdaptiveGrid": "`ValueError` for invalid branching, partial child rows, reused roots, missing nodes or incorrect parent order.",
    "SampledField": "`TypeError` for a non-uniform grid. `ValueError` for incompatible sample shapes, unknown kinds or negative unsigned distances.",
    "SparseField": "`TypeError` for the wrong grid type. `ValueError` for invalid sample shapes, negative unsigned distances or an incompatible background.",
    "from_meshio": "`TypeError` for a non-meshio object. `ValueError` for inconsistent connectivity.",
    "to_meshio": "`TypeError` for unsupported inputs. `ValueError` when blocks have different attribute names.",
    "to_open3d": "`TypeError` for unsupported geometries. `OverflowError` for indices outside signed 32-bit range.",
    "to_vtk": "`TypeError` for unsupported geometries. `ValueError` for incompatible attribute dimensions or unsupported tree depth.",
    "from_vtk": "`TypeError` for unsupported datasets. `NotImplementedError` for mixed line and face PolyData. `ValueError` for empty PolyData.",
}
for key in ("LineMesh", "TriangleMesh", "VolumeMesh"):
    ERRORS[key] = (
        "`ValueError` for invalid cell width, vertex references or attribute lengths. `TypeError` for non-integer connectivity."
    )
for key in ("Quadtree", "Octree"):
    ERRORS[key] = (
        "`ValueError` for overlapping leaves, invalid depth, coordinates outside the root or invalid root size."
    )
for key in ("from_open3d", "from_trimesh", "to_trimesh"):
    ERRORS[key] = (
        "`TypeError` if the input is not one of the supported types listed above."
    )

PROPERTIES = {
    "colors": "RGB attribute array or None if absent.",
    "normals": "Normal vectors or None if absent.",
    "faces": "Alias of `cells` sharing the same array.",
    "face_attributes": "Alias of `cell_attributes`.",
    "cell_kind": "Cell name inferred from connectivity width.",
    "entities": "Tuple of records inside ENTITIES sections, excluding section delimiters.",
    "centers": "World coordinates of cell centers, shape `(N, 3)`. The half-cell offset applies even for a point-associated SparseGrid.",
    "dimensions": "Grid node counts in XYZ order. On a cell-associated UniformGrid each count is one larger than the sample count.",
    "association": "The underlying grid's `point` or `cell` association.",
    "representation": "Concrete representation identifier supplied by the subclass.",
}

METHODS = {
    "write": "Export this geometry with [write](/api/write).",
    "visualize": "Open this object in the [desktop viewer](/api/visualize).",
    "workplane": "Return the wrapped CadQuery Workplane. Rhino Breps cannot be accessed this way.",
    "group": "Return all values with this integer group code as a tuple, in input order. Missing codes return an empty tuple.",
}

TRI = "mesh = g.TriangleMesh(np.eye(3), [[0, 1, 2]])"
CLOUD = "cloud = g.PointCloud(np.eye(3))"
VOX = "voxels = g.VoxelGrid([[0, 0, 0], [1, 0, 0]], voxel_size=0.5)"
FIELD = "field = g.SampledField(g.UniformGrid((2, 1, 1)), np.array([[[-1.]], [[1.]]]), kind='sdf')"
RECORD = "line = g.DrawingRecord('LINE', [10, 11], ([0, 0, 0], [1, 0, 0]))"
EXAMPLES = {
    "Geometry": CLOUD
    + "\nassert isinstance(cloud, g.Geometry)\nprint(cloud.geotype, cloud.representation)",
    "Family": "from typing import get_args\nprint(get_args(g.Family))",
    "FieldKind": "from typing import get_args\nassert 'sdf' in get_args(g.FieldKind)",
    "Point": CLOUD + "\nassert isinstance(cloud, g.Point)",
    "Mesh": TRI + "\nassert isinstance(mesh, g.Mesh)",
    "Grid": VOX + "\nassert isinstance(voxels, g.Grid)",
    "Field": FIELD + "\nassert isinstance(field, g.Field)\nprint(field.association)",
    "CAD": RECORD + "\nassert isinstance(g.Drawing((line,)), g.CAD)",
    "PointCloud": "cloud = g.PointCloud(np.eye(3), attributes={'colors': np.eye(3)})\nprint(cloud.colors[0])",
    "GaussianSplat": """splat = g.GaussianSplat(
    positions=[[0, 0, 0]], scales=[[1, 1, 0.5]],
    rotations=[[1, 0, 0, 0]], opacity=[0.8],
    sh_coefficients=np.zeros((1, 1, 3)),
)
print(splat.scales)""",
    "LineMesh": "segments = g.LineMesh(np.eye(3), [[0, 1], [1, 2]])\nprint(segments.cell_kind)",
    "TriangleMesh": TRI
    + "\nprint(mesh.vertices[mesh.faces[0]])\nassert mesh.faces is mesh.cells",
    "VolumeMesh": "tetra = g.VolumeMesh(np.vstack([np.zeros(3), np.eye(3)]), [[0, 1, 2, 3]])\nassert tetra.cell_kind == 'tetra'",
    "CellBlock": "block = g.CellBlock('line', [[0, 1], [1, 2]], sets={'edge': [0]})\nprint(block.sets)",
    "UnstructuredMesh": """blocks = (g.CellBlock('line', [[0, 1]]), g.CellBlock('triangle', [[0, 1, 2]]))
mesh = g.UnstructuredMesh(np.eye(3), blocks)
print([b.kind for b in mesh.blocks])""",
    "BRep": "import cadquery as cq\npart = g.BRep(cq.Workplane('XY').box(2, 3, 4))\nprint(part.is_watertight())",
    "NURBS": """arc = g.NURBS(
    [[1, 0, 0], [1, 1, 0], [0, 1, 0]],
    [1, np.sqrt(0.5), 1], (2,), ([0, 0, 0, 1, 1, 1],),
)
print(arc.degrees)""",
    "DrawingRecord": RECORD + "\nprint(line.group(10))",
    "Drawing": RECORD
    + """
start = g.DrawingRecord('SECTION', [2], ('ENTITIES',))
end = g.DrawingRecord('ENDSEC', np.array([], dtype=int), ())
drawing = g.Drawing((start, line, end))
assert drawing.entities[0] is line""",
    "RhinoModel": CLOUD
    + "\nmodel = g.RhinoModel((cloud,), names=['axes'])\nprint(model.names)",
    "VoxelGrid": VOX + "\nprint(voxels.centers)",
    "SparseGrid": "grid = g.SparseGrid([[-1, 0, 0], [2, 0, 0]], spacing=[1, 2, 1])\nprint(grid.centers)",
    "UniformGrid": "grid = g.UniformGrid((4, 3, 2), spacing=[0.5, 1, 2])\nassert grid.dimensions == (5, 4, 3)",
    "RectilinearGrid": "grid = g.RectilinearGrid(([0, 1, 4], [0, 2], [0]))\nassert grid.dimensions == (3, 2, 1)",
    "StructuredGrid": "xyz = np.indices((2, 3, 4)).transpose(1, 2, 3, 0)\ngrid = g.StructuredGrid(xyz)\nassert grid.dimensions == (2, 3, 4)",
    "Quadtree": "tree = g.Quadtree([[1, 0, 0], [2, 3, 3]], size=4)\nprint(tree.leaves)",
    "Octree": "tree = g.Octree([[1, 0, 0, 0], [2, 3, 3, 3]], size=4)\nprint(tree.leaves)",
    "OccupancyOctree": "tree = g.OccupancyOctree([[16, 32768, 32768, 32768]], [1.5], 0.1)\nprint(tree.log_odds)",
    "AdaptiveGrid": """grid = g.AdaptiveGrid(
    axes=([0, 1], [0, 1], [0]), roots=[[0, 0]],
    children=[[1, 2, 3, 4]] + [[-1] * 4] * 4,
    mask=[False] * 5, branch_factor=2,
)
print(grid.children[0])""",
    "SampledField": FIELD + "\nprint(field.values[:, 0, 0])",
    "SparseField": """grid = g.SparseGrid([[0, 0, 0], [2, 0, 0]])
field = g.SparseField(grid, [0.25, 1.0], background=0.0, kind='density')
dense = g.convert(field, g.SampledField)
print(dense.values[:, 0, 0])""",
    "convert": VOX
    + "\nvolume = g.convert(voxels, g.VolumeMesh)\nassert volume.cell_kind == 'hexahedron'",
    "read": FIELD
    + "\nfield.write('distance.npz')\nloaded = g.read('distance.npz')\nassert loaded.kind == 'sdf'",
    "write": FIELD
    + "\ng.write(field, 'distance.npz')\nprint(g.read('distance.npz').values.shape)",
    "visualize": TRI
    + "\ng.visualize([mesh, g.PointCloud(mesh.vertices)], compare=True, link_cameras=True)",
}
for backend, setup, var in [
    ("open3d", CLOUD, "cloud"),
    ("trimesh", TRI, "mesh"),
    ("meshio", TRI, "mesh"),
    ("vtk", FIELD, "field"),
]:
    example = setup + f"\nnative = g.to_{backend}({var})"
    EXAMPLES["to_" + backend] = example + "\nprint(type(native).__name__)"
    EXAMPLES["from_" + backend] = (
        example
        + f"\nrestored = g.from_{backend}(native)\nprint(restored.representation)"
    )
