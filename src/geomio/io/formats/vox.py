from pathlib import Path
from struct import pack, unpack_from

from ...geometry import VoxelGrid


def _model_chunks(file_path: str):
    """Read MAIN's immediate children, skipping scene transforms and nested data."""
    data = memoryview(Path(file_path).read_bytes())
    if len(data) < 20:
        raise ValueError("Truncated VOX header")
    magic, version, name, size, length = unpack_from("<4sI4sII", data)
    if magic != b"VOX " or version not in (150, 200) or name != b"MAIN" or size:
        raise ValueError("Invalid VOX header or unsupported version")
    end = 20 + length
    if end > len(data):
        raise ValueError("Truncated VOX MAIN chunk")
    offset = 20
    while offset < end:
        if end - offset < 12:
            raise ValueError("Truncated VOX chunk header")
        name, size, children = unpack_from("<4sII", data, offset)
        offset += 12
        if offset + size + children > end:
            raise ValueError("Invalid VOX chunk length")
        yield name, data[offset : offset + size]
        offset += size + children


def read_vox(file_path: str) -> VoxelGrid:
    import numpy as np

    cells = palette = None
    for name, chunk in _model_chunks(file_path):
        if name == b"XYZI":
            if cells is not None:
                raise NotImplementedError("Only single-model VOX files are supported")
            if len(chunk) < 4 or len(chunk) != 4 + 4 * unpack_from("<I", chunk)[0]:
                raise ValueError("Invalid VOX voxel count")
            cells = np.frombuffer(chunk, dtype="u1", offset=4).reshape(-1, 4)
        elif name == b"RGBA" and palette is None:
            if len(chunk) != 1024:
                raise ValueError("Invalid VOX palette length")
            palette = np.frombuffer(chunk, dtype="u1").reshape(256, 4)
    if cells is None:
        raise ValueError("Missing VOX voxel data")
    if palette is None:
        from midvoxio.models import default_palette

        # The built-in palette includes index zero and uses packed RGBA integers.
        palette = np.asarray(default_palette[1:], dtype="<u4").view("u1").reshape(-1, 4)
    colors = palette[:, :3] / 255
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
