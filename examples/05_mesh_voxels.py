"""Convert an 8 × 8 × 8 cube frame to an octree and a colored volume mesh."""

from pathlib import Path

import geomio

here = Path(__file__).resolve().parent
out = here / "output"
out.mkdir(exist_ok=True)

voxels = geomio.read(here.parent / "assets" / "8x8x8.vox")
tree = geomio.convert(voxels, geomio.Octree)
tree.write(out / "occupancy.htg")

# Mesh the original voxels because the octree stores occupancy only.
volume = geomio.convert(voxels, geomio.VolumeMesh)
volume.write(out / "voxels.vtu")
surface = geomio.convert(volume, geomio.TriangleMesh)
surface.write(out / "exterior.stl")
print(
    f"Cube frame: {len(volume.cells)} hexahedra -> {len(surface.cells)} exterior triangles"
)
