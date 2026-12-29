"""Store a sparse density field in OpenVDB and recover a dense array (Python 3.11+)."""

from pathlib import Path

import numpy as np

import geomio

out = Path(__file__).resolve().parent / "output"
out.mkdir(exist_ok=True)

grid = geomio.SparseGrid(indices=[[-1, 0, 0], [1, 0, 0]], spacing=[0.5] * 3)
smoke = geomio.SparseField(grid, [0.25, 1.0], name="smoke", kind="density")
path = out / "smoke.vdb"
smoke.write(path)

# VDB retains the grid name. Specify the physical meaning when densifying.
active = geomio.read(path, grid="smoke")
dense = geomio.convert(active, geomio.SampledField, kind="density")
np.testing.assert_allclose(dense.values[:, 0, 0], [0.25, 0.0, 1.0])
print(dense.values[:, 0, 0])  # The missing middle sample uses the background.
