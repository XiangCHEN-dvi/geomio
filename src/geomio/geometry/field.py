from dataclasses import dataclass, field
from typing import Literal, get_args

import numpy as np

from . import arrays
from .base import Geometry
from .grid import SparseGrid, UniformGrid

FieldKind = Literal["scalar", "vector", "density", "occupancy", "sdf", "udf", "tsdf"]


@dataclass(frozen=True, eq=False, kw_only=True)
class Field(Geometry):
    """Spatial values with explicit semantics."""

    geotype = "field"
    metadata: dict = field(default_factory=dict)

    @property
    def association(self):
        return self.grid.association

    def _validate(self, shape):
        values = arrays.array(self.values, "values", kinds="biuf")
        if self.kind is None:
            object.__setattr__(
                self, "kind", "vector" if values.ndim == len(shape) + 1 else "scalar"
            )
        expected = shape + ((3,) if self.kind == "vector" else ())
        if values.shape != expected:
            raise ValueError(
                f"Expected one {self.kind} per active sample, shape {expected}"
            )
        object.__setattr__(self, "values", values)
        if self.kind not in get_args(FieldKind):
            raise ValueError(f"Unknown field kind: {self.kind}")
        if not isinstance(self.name, str) or "\x00" in self.name:
            raise ValueError("Invalid field name")
        if self.kind == "udf" and (self.values < 0).any():
            raise ValueError("Unsigned distances must be nonnegative")
        object.__setattr__(self, "metadata", arrays.metadata(self.metadata))


@dataclass(frozen=True, eq=False)
class SparseField(Field):
    """One scalar or vector per active index, including active background values."""

    representation = "sparse_field"
    grid: SparseGrid
    values: np.ndarray
    background: float | int | np.ndarray = 0
    name: str = ""
    kind: FieldKind | None = None

    def __post_init__(self):
        if not isinstance(self.grid, SparseGrid):
            raise TypeError("SparseField requires a SparseGrid")
        self._validate((len(self.grid.indices),))
        values = self.values
        bg = arrays.array(self.background, "background", kinds="biuf")
        if bg.shape not in ((), values.shape[1:]):
            raise ValueError("Background must match the sample shape")
        if values.dtype.kind in "biu":
            limits = (
                (0, 1)
                if values.dtype.kind == "b"
                else (np.iinfo(values.dtype).min, np.iinfo(values.dtype).max)
            )
            if any(
                not limits[0] <= x <= limits[1] or int(x) != x
                for x in bg.ravel().tolist()
            ):
                raise ValueError("Background is not representable in the sample dtype")
        bg = np.broadcast_to(bg, values.shape[1:]).astype(values.dtype)
        object.__setattr__(self, "background", bg if bg.ndim else bg.item())
        if self.kind == "udf" and self.background < 0:
            raise ValueError("Unsigned distances must be nonnegative")


@dataclass(frozen=True, eq=False)
class SampledField(Field):
    """Scalar or three-component vector samples in (x, y, z) order."""

    representation = "sampled_field"
    grid: UniformGrid
    values: np.ndarray
    kind: FieldKind | None = None
    name: str = ""

    def __post_init__(self):
        if not isinstance(self.grid, UniformGrid):
            raise TypeError("SampledField requires a UniformGrid")
        self._validate(self.grid.shape)
