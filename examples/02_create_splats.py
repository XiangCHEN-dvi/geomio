"""Initialize colored Gaussian splats from NumPy points using only the core package."""

from pathlib import Path

import numpy as np

import geomio

out = Path(__file__).resolve().parent / "output"
out.mkdir(exist_ok=True)

# One red, one green and one blue point. Each gets an isotropic Gaussian.
cloud = geomio.PointCloud([[0, 0, 0], [1, 0, 0], [0, 1, 0]], {"colors": np.eye(3)})
splats = geomio.convert(cloud, geomio.GaussianSplat, scale=0.1, opacity=0.8)
path = out / "rgb.splat"
splats.write(path)

centers = geomio.convert(geomio.read(path), geomio.PointCloud)
np.testing.assert_allclose(centers.colors, cloud.colors, atol=1 / 255)
print(f"Recovered {len(centers.positions)} splat centers with matching colors")
