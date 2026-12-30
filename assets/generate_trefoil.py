"""Generate a smooth STEP solid from the homepage trefoil equations."""

from math import cos, pi, sin
from pathlib import Path

import cadquery as cq

from geomio import BRep

RADIUS = 0.56
SECTIONS = 150
SECTIONS_PER_PATCH = 15


def section(t):
    """Circle in the normal plane of the curve in docs/.vitepress/theme/knot.js."""
    center = (
        sin(t) + 2 * sin(2 * t),
        cos(t) - 2 * cos(2 * t),
        -sin(3 * t),
    )
    dx = cos(t) + 4 * cos(2 * t)
    dy = -sin(t) + 4 * sin(2 * t)
    dz = -3 * cos(3 * t)
    plane = cq.Plane(center, xDir=(-dy, dx, 0), normal=(dx, dy, dz))
    return cq.Workplane(plane).circle(RADIUS).val()


def trefoil():
    """Loft short spans, sharing the end circles to close the tube."""
    rings = [section(2 * pi * i / SECTIONS) for i in range(SECTIONS)]
    rings.append(rings[0])
    faces = []
    for start in range(0, SECTIONS, SECTIONS_PER_PATCH):
        span = rings[start : start + SECTIONS_PER_PATCH + 1]
        loft = cq.Solid.makeLoft(span)
        # Only the curved side belongs to the final shell. Discard both end caps.
        faces.extend(face for face in loft.Faces() if face.geomType() != "PLANE")

    shell = cq.Shell.makeShell(faces)
    solid = cq.Solid.makeSolid(shell)
    if not shell.Closed() or not solid.isValid():
        raise ValueError("Failed to construct a closed trefoil solid")
    return BRep(cq.Workplane(obj=solid))


if __name__ == "__main__":
    trefoil().write(Path(__file__).resolve().with_name("trefoil.step"))
