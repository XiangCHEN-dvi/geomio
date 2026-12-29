import numpy as np

from ...geometry import VoxelGrid


def read_binvox(path):

    from trimesh.exchange.binvox import parse_binvox

    with open(path, "rb") as f:
        data = parse_binvox(f)
    shape = data.shape
    if len(set(shape)) != 1 or min(shape) <= 0 or data.scale <= 0:
        raise ValueError("Expected a cubic BINVOX grid")
    runs = data.rle_data.reshape(-1, 2)
    ends = np.cumsum(runs[:, 1], dtype=np.int64)
    if not len(ends) or ends[-1] != int(shape[0]) ** 3 or runs[:, 0].max() > 1:
        raise ValueError("Invalid binary BINVOX runs")
    occupied = runs[:, 0] == 1
    counts = runs[occupied, 1].astype(np.int64)
    starts = ends[occupied] - counts
    flat = np.repeat(starts - (np.cumsum(counts) - counts), counts) + np.arange(
        counts.sum()
    )
    x, z, y = np.unravel_index(flat, shape)
    return VoxelGrid(np.column_stack((x, y, z)), data.scale / shape[0], data.translate)


def write_binvox(obj, path):
    from pathlib import Path

    from trimesh.exchange.binvox import binvox_bytes
    from trimesh.voxel.runlength import split_long_rle_lengths

    indices = obj.indices
    if not len(indices):
        raise ValueError("Expected occupied cells")
    if indices.min() < 0:
        raise ValueError("BINVOX needs nonnegative grid indices")
    side = int(indices.max()) + 1
    if side > 1024:
        raise ValueError("BINVOX export would exceed 1024 cells per axis")
    # BINVOX stores y as the fastest-changing axis. Encode occupied runs
    # directly, avoiding a dense cube for sparse models.
    shape = (side,) * 3
    flat = np.sort(np.ravel_multi_index(indices[:, [0, 2, 1]].T, shape))
    gaps = np.diff(flat) != 1
    starts = flat[np.r_[True, gaps]]
    stops = flat[np.r_[gaps, True]] + 1
    boundaries = np.column_stack((starts, stops)).ravel()
    lengths = np.diff(boundaries, prepend=0, append=side**3)
    values, counts = split_long_rle_lengths(
        np.arange(len(lengths), dtype=np.uint8) % 2, lengths, dtype=np.uint8
    )
    data = np.column_stack((values, counts))[counts > 0].ravel()
    Path(path).write_bytes(binvox_bytes(data, shape, obj.origin, side * obj.voxel_size))
