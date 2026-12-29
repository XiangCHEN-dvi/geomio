"""Sample a signed distance field with NumPy and extract the zero isosurface."""

from pathlib import Path

import numpy as np

import geomio

out = Path(__file__).resolve().parent / "output"
out.mkdir(exist_ok=True)

grid = geomio.UniformGrid((32, 32, 32), spacing=(0.1,) * 3, origin=(-1.6,) * 3)
indices = np.indices(grid.shape).transpose(1, 2, 3, 0)
centers = grid.origin + (indices + 0.5) * grid.spacing
sdf = geomio.SampledField(grid, np.linalg.norm(centers, axis=-1) - 1, kind="sdf")
sdf.write(out / "sphere.npz")

surface = geomio.convert(sdf, "mesh", level=0)
surface.write(out / "sphere.obj")
print(
    f"{np.count_nonzero(sdf.values <= 0)} interior samples, {len(surface.cells)} triangles"
)
