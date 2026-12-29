from dataclasses import dataclass, field
from typing import ClassVar

import numpy as np

from . import arrays
from .base import Geometry


class Mesh(Geometry):
    """Vertices with explicit cell connectivity."""

    geotype = "mesh"
    vertices: np.ndarray


# Fixed-width linear cells. Other backend-specific kinds stay in CellBlock.
_WIDTH = {
    "vertex": 1,
    "line": 2,
    "triangle": 3,
    "quad": 4,
    "tetra": 4,
    "pyramid": 5,
    "wedge": 6,
    "hexahedron": 8,
}


def _cell_types(*kinds):
    return {_WIDTH[k]: k for k in kinds}


@dataclass(frozen=True, eq=False)
class _IndexedMesh(Mesh):
    vertices: np.ndarray
    cells: np.ndarray
    vertex_attributes: dict[str, np.ndarray] = field(default_factory=dict)
    cell_attributes: dict[str, np.ndarray] = field(default_factory=dict)
    cell_types: ClassVar[dict[int, str]]

    @property
    def cell_kind(self):
        return self.cell_types[self.cells.shape[1]]

    def __post_init__(self):
        xyz = arrays.coordinates(self.vertices, "vertices")
        cells = arrays.indices(self.cells, "cells", (None, None), count=len(xyz))
        object.__setattr__(self, "vertices", xyz)
        object.__setattr__(self, "cells", cells)
        if cells.shape[1] not in self.cell_types:
            raise ValueError(
                f"Expected cells of type {tuple(self.cell_types.values())}"
            )
        object.__setattr__(
            self,
            "vertex_attributes",
            arrays.attributes(self.vertex_attributes, len(xyz)),
        )
        object.__setattr__(
            self, "cell_attributes", arrays.attributes(self.cell_attributes, len(cells))
        )


@dataclass(frozen=True, eq=False)
class LineMesh(_IndexedMesh):
    representation = "line_mesh"
    cell_types = _cell_types("line")


@dataclass(frozen=True, eq=False)
class VolumeMesh(_IndexedMesh):
    representation = "volume_mesh"
    cell_types = _cell_types("tetra", "hexahedron")

    def is_watertight(self) -> bool:
        """Check the boundary of the volume cells, including cavities."""
        from ..utils.watertight import volume

        return volume(self)


@dataclass(frozen=True, eq=False)
class TriangleMesh(_IndexedMesh):
    representation = "triangle_mesh"
    cell_types = _cell_types("triangle")
    metadata: dict = field(default_factory=dict)

    def is_watertight(self) -> bool:
        """Check the triangle surface after merging exactly coincident vertices."""
        from ..utils.watertight import surface

        return surface(self)

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, "metadata", arrays.metadata(self.metadata))

    @property
    def faces(self):
        return self.cells

    @property
    def face_attributes(self):
        return self.cell_attributes


@dataclass(frozen=True, eq=False)
class CellBlock:
    """One homogeneous block. Repeated cell types remain separate and ordered."""

    kind: str
    indices: np.ndarray
    attributes: dict[str, np.ndarray] = field(default_factory=dict)
    sets: dict[str, np.ndarray] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.kind, str) or not self.kind:
            raise ValueError("Missing cell type")
        ids = arrays.indices(self.indices, self.kind, (None, _WIDTH.get(self.kind)))
        if not ids.shape[1] or (ids.size and ids.min() < 0):
            raise ValueError("Invalid cell index")
        object.__setattr__(self, "indices", ids)
        object.__setattr__(
            self, "attributes", arrays.attributes(self.attributes, len(self.indices))
        )
        object.__setattr__(self, "sets", arrays.index_sets(self.sets, len(ids)))


@dataclass(frozen=True, eq=False)
class UnstructuredMesh(Mesh):
    representation = "unstructured_mesh"
    vertices: np.ndarray
    blocks: tuple[CellBlock, ...]
    vertex_attributes: dict[str, np.ndarray] = field(default_factory=dict)
    vertex_sets: dict[str, np.ndarray] = field(default_factory=dict)
    field_data: dict[str, np.ndarray] = field(default_factory=dict)

    def is_watertight(self) -> bool:
        """Check linear surface cells or the boundary of linear volume cells."""
        from ..utils.watertight import unstructured

        return unstructured(self)

    def __post_init__(self):
        object.__setattr__(
            self,
            "vertices",
            arrays.coordinates(self.vertices, "vertices", (None, None)),
        )
        if self.vertices.shape[1] not in (2, 3):
            raise ValueError("Expected 2D or 3D coordinates")
        object.__setattr__(self, "blocks", tuple(self.blocks))
        for block in self.blocks:
            if not isinstance(block, CellBlock):
                raise TypeError("Expected CellBlock instances")
            if block.indices.size and block.indices.max() >= len(self.vertices):
                raise ValueError("Cell index outside vertex array")
        object.__setattr__(
            self,
            "vertex_attributes",
            arrays.attributes(self.vertex_attributes, len(self.vertices)),
        )
        object.__setattr__(
            self, "vertex_sets", arrays.index_sets(self.vertex_sets, len(self.vertices))
        )
        object.__setattr__(self, "field_data", arrays.attributes(self.field_data))
