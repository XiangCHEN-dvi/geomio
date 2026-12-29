"""Keep a CAD solid as BRep and export a triangulated copy for printing."""

from pathlib import Path

import geomio

here = Path(__file__).resolve().parent
out = here / "output"
out.mkdir(exist_ok=True)

part = geomio.read(here.parent / "assets" / "nist_ctc_01.stp")
part.write(out / "nist_ctc_01.brep")

# STL accepts only TriangleMesh, so write() forwards tolerance to tessellation.
# NIST CTC-01 also includes reference curves. STL only stores surfaces.
path = out / "nist_ctc_01.stl"
part.write(path, tolerance=0.05)
surface = geomio.read(path)
print(f"{part.representation} -> {len(surface.cells)} STL triangles")
