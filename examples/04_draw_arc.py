"""Save an exact quarter circle in 3DM and approximate it with DXF lines."""

from math import sqrt
from pathlib import Path

import geomio

out = Path(__file__).resolve().parent / "output"
out.mkdir(exist_ok=True)

arc = geomio.NURBS(
    control_points=[[1, 0, 0], [1, 1, 0], [0, 1, 0]],
    weights=[1, sqrt(0.5), 1],
    degrees=(2,),
    knots=([0, 0, 0, 1, 1, 1],),
)
arc.write(out / "arc.3dm")
lines = geomio.convert(arc, geomio.LineMesh, resolution=17)
lines.write(out / "arc.dxf")
drawing = geomio.read(out / "arc.dxf")
print(f"{len(drawing.entities)} LINE entities")
