"""Build an 8 × 8 × 8 cube frame with axis-colored edges and white corners."""

from pathlib import Path

import numpy as np

from geomio import VoxelGrid


def cube_frame():
    xyz = np.indices((8, 8, 8)).reshape(3, -1).T
    boundary = (xyz == 0) | (xyz == 7)
    edges = boundary.sum(axis=1) >= 2
    # The free coordinate selects the red, green or blue channel.
    rgb = (~boundary[edges]).astype(float)
    rgb[boundary[edges].all(axis=1)] = 1
    return VoxelGrid(xyz[edges], colors=rgb)


if __name__ == "__main__":
    cube_frame().write(Path(__file__).with_name("8x8x8.vox"))
