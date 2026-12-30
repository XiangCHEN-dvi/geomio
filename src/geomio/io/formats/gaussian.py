from io import BytesIO
from pathlib import Path

import numpy as np

from ...geometry import GaussianSplat
from .ply import decode_gaussian_ply, encode_gaussian_ply


def _transcode(data, source, target):
    try:
        from gaussforge import GaussForge
    except ModuleNotFoundError as exc:
        raise ImportError("SPZ and KSPLAT require 'uv sync --extra gaussian'") from exc
    result = GaussForge().convert(data, source, target, strict=True)
    if "error" in result or not result.get("data"):
        raise ValueError(f"Cannot convert {source} to {target}: {result.get('error')}")
    return result["data"]


def read_compressed(path):
    from plyfile import PlyData

    src = Path(path)
    data = _transcode(src.read_bytes(), src.suffix[1:].lower(), "ply")
    return decode_gaussian_ply(PlyData.read(BytesIO(data))["vertex"].data)


def write_compressed(obj, path):
    if obj.sh_coefficients.shape[1] not in (1, 4, 9, 16):
        raise ValueError("Compressed Gaussian output requires SH degrees 0–3")
    stream = BytesIO()
    encode_gaussian_ply(obj).write(stream)
    dst = Path(path)
    dst.write_bytes(_transcode(stream.getvalue(), "ply", dst.suffix[1:].lower()))


# Original 32-byte splat layout. This format stores DC color only.
_SPLAT = np.dtype([("p", "<f4", 3), ("s", "<f4", 3), ("rgba", "u1", 4), ("q", "u1", 4)])
_C0 = 0.28209479177387814


def read_splat(path):
    if not Path(path).stat().st_size or Path(path).stat().st_size % _SPLAT.itemsize:
        raise ValueError("Expected 32 bytes per splat")
    data = np.fromfile(path, dtype=_SPLAT)
    q = data["q"].astype(float) - 128
    norm = np.linalg.norm(q, axis=1, keepdims=True)
    if (norm == 0).any():
        raise ValueError("Zero splat rotation")
    rgba = data["rgba"] / 255.0
    return GaussianSplat(
        data["p"],
        data["s"],
        q / norm,
        rgba[:, 3],
        ((rgba[:, :3] - 0.5) / _C0)[:, None, :],
    )


def write_splat(obj, path):
    if obj.sh_coefficients.shape[1] != 1:
        raise ValueError(
            "SPLAT stores only DC color. Use Gaussian PLY for higher-order SH."
        )
    data = np.empty(len(obj.positions), dtype=_SPLAT)
    with np.errstate(over="ignore", under="ignore"):
        data["p"], data["s"] = obj.positions, obj.scales
    if not np.isfinite(data["p"]).all():
        raise ValueError("SPLAT positions must be finite in float32")
    if not np.isfinite(data["s"]).all() or (data["s"] <= 0).any():
        raise ValueError("SPLAT scales must be finite and positive in float32")
    data["rgba"] = np.rint(
        np.clip(
            np.column_stack((obj.sh_coefficients[:, 0, :] * _C0 + 0.5, obj.opacity)),
            0,
            1,
        )
        * 255
    )
    data["q"] = np.clip(np.rint(obj.rotations * 128 + 128), 0, 255)
    data.tofile(path)
