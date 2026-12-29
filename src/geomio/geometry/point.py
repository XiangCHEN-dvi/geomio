from dataclasses import dataclass, field

import numpy as np

from . import arrays
from .base import Geometry


class Point(Geometry):
    geotype = "point"
    positions: np.ndarray


@dataclass(frozen=True, eq=False)
class PointCloud(Point):
    representation = "point_cloud"
    positions: np.ndarray
    attributes: dict[str, np.ndarray] = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        object.__setattr__(
            self,
            "positions",
            arrays.coordinates(self.positions, "positions"),
        )
        object.__setattr__(
            self, "attributes", arrays.attributes(self.attributes, len(self.positions))
        )
        object.__setattr__(self, "metadata", arrays.metadata(self.metadata))

    @property
    def colors(self):
        return self.attributes.get("colors")

    @property
    def normals(self):
        return self.attributes.get("normals")


@dataclass(frozen=True, eq=False)
class GaussianSplat(Point):
    """One row per Gaussian. Use linear scales, wxyz quaternions and RGB SH coefficients."""

    representation = "gaussian_splat"
    positions: np.ndarray
    scales: np.ndarray
    rotations: np.ndarray
    opacity: np.ndarray
    sh_coefficients: np.ndarray

    def __post_init__(self):
        object.__setattr__(
            self, "positions", arrays.coordinates(self.positions, "positions")
        )
        for name in ("scales", "rotations", "opacity", "sh_coefficients"):
            object.__setattr__(self, name, arrays.array(getattr(self, name), name))
        n = len(self.positions)
        for name, shape in (
            ("scales", (n, 3)),
            ("rotations", (n, 4)),
            ("opacity", (n,)),
        ):
            array = getattr(self, name)
            if array.shape != shape or not np.isfinite(array).all():
                raise ValueError(f"{name} must contain finite values of shape {shape}")
        sh = self.sh_coefficients
        if sh.ndim != 3 or sh.shape[0] != n or sh.shape[1] < 1 or sh.shape[2] != 3:
            raise ValueError("sh_coefficients must have shape (N, K, 3) with K >= 1")
        if not np.isfinite(sh).all():
            raise ValueError("sh_coefficients must be finite")
        if (self.scales <= 0).any():
            raise ValueError("scales must be positive")
        if ((self.opacity < 0) | (self.opacity > 1)).any():
            raise ValueError("opacity must be in [0, 1]")
        if not np.allclose(np.linalg.norm(self.rotations, axis=1), 1):
            raise ValueError("rotations must be unit quaternions")
