"""Convert a triangle mesh to GLB and sample its surface as a point cloud."""

from pathlib import Path

import geomio

here = Path(__file__).resolve().parent
out = here / "output"
out.mkdir(exist_ok=True)

mesh = geomio.read(here.parent / "assets" / "stanford_bunny.ply")
mesh.write(out / "bunny.glb")

cloud = geomio.convert(mesh, "point", number_of_points=5000, seed=7)
cloud.write(out / "bunny_points.ply")
print(f"{len(mesh.cells)} triangles -> {len(cloud.positions)} points")
# cloud.visualize()  # Uncomment on a graphical desktop.
