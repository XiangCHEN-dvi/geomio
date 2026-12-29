"""Turn a Trimesh solid into a filled occupancy image for VTK."""

from pathlib import Path

import trimesh

import geomio

out = Path(__file__).resolve().parent / "output"
out.mkdir(exist_ok=True)

box = trimesh.creation.box(extents=(2, 1, 1))
mesh = geomio.from_trimesh(box)

# A watertight surface lets Open3D classify samples inside the solid.
sdf = geomio.convert(mesh, "field", kind="sdf", voxel_size=0.1)
mask = geomio.convert(sdf, "field", kind="occupancy")
mask.write(out / "solid.vti")

image = geomio.to_vtk(mask)
print(f"{mask.values.sum()} occupied cells out of {image.GetNumberOfCells()}")
