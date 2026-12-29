from __future__ import annotations

from dataclasses import dataclass
from operator import index
from typing import TYPE_CHECKING

import numpy as np

from . import arrays
from .base import Geometry
from .mesh import TriangleMesh
from .point import PointCloud

if TYPE_CHECKING:
    import cadquery as cq
    import rhino3dm


class CAD(Geometry):
    """Curves, surfaces and topological shapes."""

    geotype = "cad"


@dataclass(frozen=True, eq=False)
class BRep(CAD):
    representation = "brep"
    model: cq.Workplane | rhino3dm.Brep

    def is_watertight(self) -> bool:
        """Check the native BRep for valid, closed shells."""
        from ..utils.watertight import brep

        return brep(self)

    def __post_init__(self):
        import cadquery as cq

        if isinstance(self.model, cq.Workplane):
            return
        import rhino3dm

        if not isinstance(self.model, rhino3dm.Brep):
            raise TypeError("Expected a CadQuery Workplane or Rhino Brep")

    def workplane(self):
        import cadquery as cq

        if not isinstance(self.model, cq.Workplane):
            raise TypeError("This operation requires a CadQuery BRep")
        return self.model


@dataclass(frozen=True, eq=False)
class NURBS(CAD):
    """Untrimmed 3D curve or surface, with repeated knots in each parameter axis."""

    representation = "nurbs"
    control_points: np.ndarray
    weights: np.ndarray
    degrees: tuple[int, ...]
    knots: tuple[np.ndarray, ...]

    def __post_init__(self):
        object.__setattr__(
            self,
            "control_points",
            arrays.coordinates(self.control_points, "control_points", shape=None),
        )
        object.__setattr__(self, "weights", arrays.array(self.weights, "weights"))
        object.__setattr__(self, "degrees", tuple(map(index, self.degrees)))
        object.__setattr__(
            self, "knots", tuple(arrays.array(k, "knots") for k in self.knots)
        )
        shape = self.control_points.shape
        if len(shape) not in (2, 3) or shape[-1] != 3:
            raise ValueError("control_points must have shape (N, 3) or (N, M, 3)")
        if (
            self.weights.shape != shape[:-1]
            or not np.isfinite(self.weights).all()
            or (self.weights <= 0).any()
        ):
            raise ValueError("Expected one positive finite weight per control point")
        if len(self.degrees) != len(shape) - 1 or len(self.knots) != len(self.degrees):
            raise ValueError("Expected one degree and knot vector per parameter axis")
        for count, degree, knots in zip(shape[:-1], self.degrees, self.knots):
            if not 1 <= index(degree) < count:
                raise ValueError(
                    "Degree must be positive and less than the control point count"
                )
            if knots.shape != (count + degree + 1,) or not np.isfinite(knots).all():
                raise ValueError("Invalid knot vector length or values")
            if (knots[1:] < knots[:-1]).any() or knots[degree] >= knots[count]:
                raise ValueError(
                    "Knots must be nondecreasing with a nonempty parameter domain"
                )


@dataclass(frozen=True, eq=False)
class DrawingRecord:
    """One DXF record. Repeated group codes retain their order and vertex vectors."""

    kind: str
    codes: np.ndarray
    values: tuple[str | bytes | int | float | np.ndarray, ...]

    def __post_init__(self):
        if not isinstance(self.kind, str):
            raise TypeError("Expected a record name")
        object.__setattr__(
            self,
            "codes",
            arrays.array(self.codes, "codes", kinds="iu", shape=(len(self.values),)),
        )
        values = []
        for value in self.values:
            if isinstance(value, (tuple, list, np.ndarray)):
                value = arrays.array(value, "vertex")
                if value.shape not in ((2,), (3,)):
                    raise ValueError("Expected a 2D or 3D vertex")
            elif type(value) not in (str, bytes, int, float):
                raise TypeError("Invalid drawing value")
            values.append(value)
        object.__setattr__(self, "values", tuple(values))

    def group(self, code):
        return tuple(self.values[i] for i in np.flatnonzero(self.codes == code))


@dataclass(frozen=True, eq=False)
class Drawing(CAD):
    representation = "drawing"
    records: tuple[DrawingRecord, ...]

    def __post_init__(self):
        object.__setattr__(self, "records", tuple(self.records))
        if not all(isinstance(r, DrawingRecord) for r in self.records):
            raise TypeError("Expected drawing records")

    @property
    def entities(self):
        active = False
        result = []
        for record in self.records:
            if record.kind == "SECTION":
                active = record.group(2)[:1] == ("ENTITIES",)
            elif record.kind == "ENDSEC":
                active = False
            elif active:
                result.append(record)
        return tuple(result)


@dataclass(frozen=True, eq=False)
class RhinoModel(CAD):
    """Geometry and optional object names in file order."""

    representation = "rhino_model"
    objects: tuple[NURBS | BRep | PointCloud | TriangleMesh, ...]
    names: np.ndarray | None = None

    def __post_init__(self):
        items = tuple(self.objects)
        if not all(
            isinstance(o, (NURBS, BRep, PointCloud, TriangleMesh)) for o in items
        ):
            raise TypeError("Unsupported geometry in 3DM")
        object.__setattr__(self, "objects", items)
        if self.names is not None:
            object.__setattr__(
                self,
                "names",
                arrays.array(self.names, "names", kinds="U", shape=(len(items),)),
            )
