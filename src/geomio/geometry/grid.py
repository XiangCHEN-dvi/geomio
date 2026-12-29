from dataclasses import dataclass, field
from math import isfinite
from operator import index
from typing import ClassVar

import numpy as np

from . import arrays
from .base import Geometry


class Grid(Geometry):
    geotype = "grid"


def _vector(value, length, name):
    return arrays.coordinates(value, name, (length,)).astype(float, copy=False)


class _Lattice(Grid):
    def __post_init__(self):
        ids = arrays.indices(self.indices, "indices", (None, 3))
        if len(np.unique(ids, axis=0)) != len(ids):
            raise ValueError("Duplicate voxel indices")
        object.__setattr__(self, "indices", ids)
        object.__setattr__(self, "origin", _vector(self.origin, 3, "origin"))


@dataclass(frozen=True, eq=False)
class VoxelGrid(_Lattice):
    representation = "voxel_grid"
    indices: np.ndarray
    voxel_size: float = 1.0
    origin: np.ndarray = field(default_factory=lambda: np.zeros(3))
    colors: np.ndarray | None = None

    def __post_init__(self):
        super().__post_init__()
        if not isfinite(self.voxel_size) or self.voxel_size <= 0:
            raise ValueError("voxel_size must be finite and positive")
        object.__setattr__(self, "voxel_size", float(self.voxel_size))
        if self.colors is not None:
            object.__setattr__(
                self,
                "colors",
                arrays.array(self.colors, "colors", shape=(len(self.indices), 3)),
            )

    @property
    def centers(self):
        return self.origin + (self.indices + 0.5) * self.voxel_size


@dataclass(frozen=True, eq=False)
class SparseGrid(_Lattice):
    """Active signed indices on an unbounded lattice. Origin is cell zero's corner."""

    representation = "sparse_grid"
    indices: np.ndarray
    spacing: np.ndarray = field(default_factory=lambda: np.ones(3))
    origin: np.ndarray = field(default_factory=lambda: np.zeros(3))
    association: str = "cell"

    def __post_init__(self):
        if self.association not in ("point", "cell"):
            raise ValueError("Invalid grid association")
        super().__post_init__()
        object.__setattr__(self, "spacing", _vector(self.spacing, 3, "spacing"))
        if (self.spacing <= 0).any():
            raise ValueError("spacing must be positive")

    @property
    def centers(self):
        return self.origin + (self.indices + 0.5) * self.spacing


@dataclass(frozen=True, eq=False, kw_only=True)
class _Structured(Grid):
    point_attributes: dict[str, np.ndarray] = field(default_factory=dict)
    cell_attributes: dict[str, np.ndarray] = field(default_factory=dict)
    field_data: dict[str, np.ndarray] = field(default_factory=dict)

    def _check_data(self, dims):
        for key, n in (
            ("point_attributes", np.prod(dims)),
            ("cell_attributes", np.prod(np.maximum(1, np.asarray(dims) - 1))),
            ("field_data", None),
        ):
            object.__setattr__(self, key, arrays.attributes(getattr(self, key), n))


@dataclass(frozen=True, eq=False)
class UniformGrid(_Structured):
    """Regular lattice. Origin is the lower corner of the first cell."""

    representation = "uniform_grid"
    shape: tuple[int, int, int]
    spacing: np.ndarray = field(default_factory=lambda: np.ones(3))
    origin: np.ndarray = field(default_factory=lambda: np.zeros(3))
    direction: np.ndarray = field(default_factory=lambda: np.eye(3))
    association: str = "cell"

    def __post_init__(self):
        object.__setattr__(self, "shape", tuple(map(index, self.shape)))
        if len(self.shape) != 3 or min(self.shape) <= 0:
            raise ValueError("shape must contain three positive integers")
        object.__setattr__(self, "spacing", _vector(self.spacing, 3, "spacing"))
        object.__setattr__(self, "origin", _vector(self.origin, 3, "origin"))
        if (self.spacing <= 0).any():
            raise ValueError("spacing must be positive")
        direction = (
            arrays.array(self.direction, "direction").reshape(3, 3).astype(float)
        )
        if not np.isfinite(direction).all() or np.linalg.matrix_rank(direction) != 3:
            raise ValueError("Invalid direction matrix")
        object.__setattr__(self, "direction", direction)
        if self.association not in ("point", "cell"):
            raise ValueError("Invalid grid association")
        self._check_data(self.dimensions)

    @property
    def dimensions(self):
        return tuple(n + int(self.association == "cell") for n in self.shape)


def _axes(values):
    axes = tuple(arrays.coordinates(v, "axis", (None,)) for v in values)
    if len(axes) != 3 or not all(len(a) for a in axes):
        raise ValueError("Expected three nonempty coordinate axes")
    return axes


@dataclass(frozen=True, eq=False)
class RectilinearGrid(_Structured):
    representation = "rectilinear_grid"
    axes: tuple[np.ndarray, np.ndarray, np.ndarray]

    def __post_init__(self):
        object.__setattr__(self, "axes", _axes(self.axes))
        self._check_data(self.dimensions)

    @property
    def dimensions(self):
        return tuple(map(len, self.axes))


@dataclass(frozen=True, eq=False)
class StructuredGrid(_Structured):
    representation = "structured_grid"
    points: np.ndarray

    def __post_init__(self):
        object.__setattr__(
            self,
            "points",
            arrays.coordinates(self.points, "points", (None, None, None, 3)),
        )
        self._check_data(self.dimensions)

    @property
    def dimensions(self):
        return self.points.shape[:3]


def _leaves(values, dim):
    a = arrays.indices(values, "leaf indices", (None, dim + 1))
    if len(a) and (a[:, 0].max() > 62 or a.min() < 0):
        raise ValueError("Leaf outside root or depth exceeds 62")
    if (a[:, 1:] >= np.left_shift(1, a[:, 0:1])).any():
        raise ValueError("Leaf outside root")
    seen = set()
    levels = []
    for row in a[a[:, 0].argsort()]:
        depth, *coords = map(int, row)
        if not levels or levels[-1] != depth:
            levels.append(depth)
        for level in levels:
            if (level, *(x >> (depth - level) for x in coords)) in seen:
                raise ValueError("Overlapping leaves")
        seen.add(tuple(row))
    return a


@dataclass(frozen=True, eq=False)
class _TreeGrid(Grid):
    """Sparse leaves indexed by (depth, x, y[, z]) relative to the root."""

    dimension: ClassVar[int]
    leaves: np.ndarray
    origin: np.ndarray
    size: float = 1.0

    def __post_init__(self):
        object.__setattr__(
            self, "origin", _vector(self.origin, self.dimension, "origin")
        )
        object.__setattr__(self, "leaves", _leaves(self.leaves, self.dimension))
        if not isfinite(self.size) or self.size <= 0:
            raise ValueError("size must be positive and finite")
        object.__setattr__(self, "size", float(self.size))


@dataclass(frozen=True, eq=False)
class Quadtree(_TreeGrid):
    representation = "quadtree"
    dimension = 2
    origin: np.ndarray = field(default_factory=lambda: np.zeros(2))


@dataclass(frozen=True, eq=False)
class Octree(_TreeGrid):
    representation = "octree"
    dimension = 3
    origin: np.ndarray = field(default_factory=lambda: np.zeros(3))


@dataclass(frozen=True, eq=False)
class OccupancyOctree(Grid):
    """Depth-16 occupancy lattice centered at zero. Log odds align with leaf rows."""

    representation = "occupancy_octree"
    leaves: np.ndarray
    log_odds: np.ndarray
    resolution: float

    def __post_init__(self):
        ids = _leaves(self.leaves, 3)
        if (
            (ids[:, 0] > 16).any()
            or not isfinite(self.resolution)
            or self.resolution <= 0
        ):
            raise ValueError("Expected depth <= 16 and positive resolution")
        object.__setattr__(self, "leaves", ids)
        object.__setattr__(self, "resolution", float(self.resolution))
        object.__setattr__(
            self, "log_odds", _vector(self.log_odds, len(ids), "log_odds")
        )


@dataclass(frozen=True, eq=False)
class AdaptiveGrid(Grid):
    """Forest on rectilinear roots, with one child-index row per node. -1 marks leaves."""

    representation = "adaptive_grid"
    axes: tuple[np.ndarray, np.ndarray, np.ndarray]
    roots: np.ndarray
    children: np.ndarray
    mask: np.ndarray
    branch_factor: int
    transposed: bool = False
    cell_attributes: dict[str, np.ndarray] = field(default_factory=dict)
    field_data: dict[str, np.ndarray] = field(default_factory=dict)

    def __post_init__(self):
        axes = _axes(self.axes)
        dim = sum(len(a) > 1 for a in axes)
        if self.branch_factor not in (2, 3) or not dim:
            raise ValueError("Invalid branching factor or dimension")
        roots = arrays.indices(self.roots, "roots", (None, 2))
        children = arrays.indices(
            self.children, "children", (None, self.branch_factor**dim)
        )
        count = len(children)
        if (
            (roots[:, 0] >= np.prod([max(1, len(a) - 1) for a in axes])).any()
            or (roots < 0).any()
            or len(np.unique(roots[:, 0])) != len(roots)
        ):
            raise ValueError("Invalid root indices")
        if ((children == -1).any(axis=1) != (children == -1).all(axis=1)).any() or (
            children < -1
        ).any():
            raise ValueError("Incomplete child indices")
        internal = children[:, 0] >= 0
        if (
            children[internal] <= np.nonzero(internal)[0][:, None]
        ).any() or not np.array_equal(
            np.sort(np.r_[roots[:, 1], children[internal].ravel()]), np.arange(count)
        ):
            raise ValueError("Expected a forest in parent-before-child order")
        object.__setattr__(self, "axes", axes)
        object.__setattr__(self, "roots", roots)
        object.__setattr__(self, "children", children)
        object.__setattr__(
            self,
            "mask",
            arrays.array(self.mask, "mask", kinds="biu", shape=(count,)).astype(bool),
        )
        object.__setattr__(
            self, "cell_attributes", arrays.attributes(self.cell_attributes, count)
        )
        object.__setattr__(self, "field_data", arrays.attributes(self.field_data))
