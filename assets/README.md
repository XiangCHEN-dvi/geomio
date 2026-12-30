# Sample geometry sources and redistribution

The Stanford and NIST models retain their upstream terms. The generated
voxel and trefoil samples and their generators use the project's [Apache-2.0 license](../LICENSE).

## Generated trefoil

[`trefoil.step`](trefoil.step) contains one closed CAD solid. The generator
lofts circular sections of radius 0.56 at 150 stations along the same
parametric curve as the [homepage trefoil](../docs/.vitepress/theme/knot.js).
The STEP file represents the tube with spline surfaces. The browser samples
the equations directly for its mesh, point cloud and voxel views.

Run [generate_trefoil.py](generate_trefoil.py) from the repository root to
regenerate only `assets/trefoil.step`.

```sh
uv run --locked --extra io python assets/generate_trefoil.py
```

## Stanford Bunny and Armadillo

Credit for both models goes to the **Stanford University Computer Graphics
Laboratory**, [Stanford 3D Scanning Repository](https://graphics.stanford.edu/data/3Dscanrep/).

| Local file | Original download | Reconstruction |
| --- | --- | --- |
| `stanford_bunny.ply` | [bunny.tar.gz](https://graphics.stanford.edu/pub/3Dscanrep/bunny.tar.gz) → `bunny/reconstruction/bun_zipper.ply` | Zipper, 69,451 triangles |
| `stanford_armadillo.ply` | [Armadillo.ply.gz](https://graphics.stanford.edu/pub/3Dscanrep/armadillo/Armadillo.ply.gz) → `Armadillo.ply` | VRIP, 345,944 triangles |

Stanford permits research use and free redistribution with source credit.
Keep the credit above with redistributed copies. Commercial use of the
models or their images and inclusion in products for sale require Stanford's
permission, with an exception for credited images in scholarly journals
and books. See “Please acknowledge...” on the repository page.

## NIST Combined Test Case 01

`nist_ctc_01.stp` comes from the National Institute of Standards and
Technology (NIST) MBE PMI Validation and Conformance Testing Project.
It is the geometry-only STEP AP203 file `nist_ctc_01_asme1_rd.stp` from the
[CTC Definitions archive](https://www.nist.gov/document/nist-ctc-test-case-definitions),
renamed locally. The model contains one solid with 139 faces and separate
reference curves. STL export tessellates the solid and omits the curves.

The [NIST usage terms](https://www.nist.gov/ctl/smart-connected-systems-division/smart-connected-manufacturing-systems-group/mbe-pmi-0)
allow unrestricted use of the test cases, CAD models and STEP files,
including redistribution. NIST requests acknowledgment. Use of the model
does not imply endorsement by NIST. Do not use the NIST logo.

## Generated voxel frame

`8x8x8.vox` is an original geomio sample. Its 12 edges each contain six
interior voxels, colored red along X, green along Y and blue along Z.
Eight white corners bring the total to 80 occupied cells.

To regenerate it from the repository root, run [generate_vox.py](generate_vox.py).

```sh
uv run --locked --extra io python assets/generate_vox.py
```
