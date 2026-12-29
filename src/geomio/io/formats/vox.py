from pathlib import Path
from struct import pack

from ...geometry import VoxelGrid


def read_vox(file_path: str) -> VoxelGrid:
    import numpy as np
    from midvoxio.models import default_palette
    from midvoxio.parser import Parser

    data = Parser(file_path).parse()
    if len(data.voxels) != 1:
        raise NotImplementedError("Only single-model VOX files are supported")
    palette = data.palettes[0]
    if palette is default_palette:
        # The built-in palette includes index zero and uses packed RGBA integers.
        palette = np.asarray(palette[1:], dtype="<u4").view("u1").reshape(-1, 4)
    colors = np.asarray(palette, dtype=float)[:, :3] / 255
    cells = np.asarray(data.voxels[0], dtype=int).reshape(-1, 4)
    cells = cells[cells[:, 3] != 0]
    if not len(cells):
        raise ValueError(f"No occupied voxels in {file_path}")
    return VoxelGrid(cells[:, :3], colors=colors[cells[:, 3] - 1])


def _chunk(name: bytes, content: bytes) -> bytes:
    return pack("<4sII", name, len(content), 0) + content


def write_vox(voxel: VoxelGrid, file_path: str):
    """Write occupied cells only, without allocating a dense RGBA volume."""
    import numpy as np

    indices = voxel.indices
    if not len(indices):
        raise ValueError("Cannot export an empty voxel grid")
    if indices.min() < 0 or indices.max() > 255:
        raise ValueError("VOX indices must be in [0, 255]. Increase voxel_size.")
    colors = voxel.colors if voxel.colors is not None else np.zeros(indices.shape)
    rgb = np.rint(np.clip(colors, 0, 1) * 255).astype(np.uint8)
    unique, inverse = np.unique(rgb, axis=0, return_inverse=True)
    if len(unique) > 255:
        raise ValueError("VOX supports at most 255 distinct colors")
    palette = np.zeros((256, 4), dtype=np.uint8)
    palette[: len(unique), :3] = unique
    palette[: len(unique), 3] = 255
    # Color index zero is reserved for empty space.
    xyzi = np.column_stack((indices, inverse.ravel() + 1)).astype(np.uint8)
    chunks = (
        _chunk(b"SIZE", pack("<3I", *(indices.max(axis=0).astype(int) + 1)))
        + _chunk(b"XYZI", pack("<I", len(indices)) + xyzi.tobytes())
        + _chunk(b"RGBA", palette.tobytes())
    )
    header = pack("<4sI4sII", b"VOX ", 150, b"MAIN", 0, len(chunks))
    Path(file_path).write_bytes(header + chunks)
