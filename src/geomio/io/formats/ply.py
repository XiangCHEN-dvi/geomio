from pathlib import Path

import numpy as np

from ...geometry import GaussianSplat, LineMesh, PointCloud, TriangleMesh
from ...geometry.arrays import integer_cast
from .pointcloud import cloud_from_arrays, read_pointcloud, write_pointcloud
from .surface import read_mesh, write_mesh

_XYZ = ("x", "y", "z")
_DC = tuple(f"f_dc_{i}" for i in range(3))
_SCALE = tuple(f"scale_{i}" for i in range(3))
_ROT = tuple(f"rot_{i}" for i in range(4))
_GAUSSIAN_MARKERS = {"opacity", "scale_0", "rot_0"}
_RGB = ("red", "green", "blue")
_NORMAL = ("nx", "ny", "nz")


def _columns(data, names):
    return np.column_stack([data[n] for n in names])


def decode_gaussian_ply(data):
    # INRIA stores log scales, opacity logits and channel-major SH tails.
    n = len(data)
    count = sum(key.startswith("f_rest_") for key in data.dtype.names)
    tail = [f"f_rest_{i}" for i in range(count)]
    if count % 3 or not set(tail).issubset(data.dtype.names):
        raise ValueError("Invalid Gaussian SH coefficients")
    sh = _columns(data, _DC)[:, None, :]
    if count:
        sh = np.concatenate(
            [sh, _columns(data, tail).reshape(n, 3, -1).transpose(0, 2, 1)], axis=1
        )
    rotations = _columns(data, _ROT).astype(float)
    norms = np.linalg.norm(rotations, axis=1, keepdims=True)
    if (norms == 0).any():
        raise ValueError("Zero Gaussian quaternion")
    opacity = np.exp(-np.logaddexp(0.0, -data["opacity"].astype(float)))
    return GaussianSplat(
        _columns(data, _XYZ),
        np.exp(_columns(data, _SCALE)),
        rotations / norms,
        opacity,
        sh,
    )


def read_ply(path):
    from plyfile import PlyData

    with Path(path).open("rb") as stream:
        if stream.readline(32).strip() != b"ply":
            raise ValueError("Invalid PLY header")
        props = set()
        counts = {}
        element = None
        for line in stream:
            tokens = line.split()
            if tokens == [b"end_header"]:
                break
            if len(tokens) == 3 and tokens[0] == b"element":
                element = tokens[1]
                counts[element] = int(tokens[2])
            if element == b"vertex" and tokens[:1] == [b"property"]:
                props.add(tokens[-1].decode("ascii"))
        else:
            raise ValueError("Incomplete PLY header")
    if _GAUSSIAN_MARKERS <= props:
        if not set(_XYZ + _ROT + _SCALE + _DC) <= props:
            raise NotImplementedError("Incomplete Gaussian PLY attributes")
        return decode_gaussian_ply(PlyData.read(path)["vertex"].data)
    if counts.get(b"face", 0):
        return read_mesh(path)
    if counts.get(b"edge", 0):
        doc = PlyData.read(path)
        edge = doc["edge"].data
        keys = (
            ("vertex1", "vertex2")
            if "vertex1" in edge.dtype.names
            else ("vertex_1", "vertex_2")
        )
        return LineMesh(_columns(doc["vertex"].data, _XYZ), _columns(edge, keys))
    rgb, normal = _RGB, _NORMAL
    standard = set(_XYZ)
    for group in (rgb, normal):
        if set(group) <= props:
            standard.update(group)
    if props - standard:
        data = PlyData.read(path)["vertex"].data
        colors = _columns(data, rgb) / 255.0 if set(rgb) <= props else None
        normals = _columns(data, normal) if set(normal) <= props else None
        extra = {k: data[k].copy() for k in props - standard}
        return cloud_from_arrays(_columns(data, _XYZ), colors, normals, extra)
    return read_pointcloud(path)


def write_ply(obj, path):
    from plyfile import PlyData, PlyElement

    if isinstance(obj, PointCloud):
        if obj.attributes:
            # These complete groups change the reader's interpretation of a cloud.
            for group in (_RGB, _NORMAL, _GAUSSIAN_MARKERS):
                if set(group) <= obj.attributes.keys():
                    raise ValueError(f"Reserved PLY property group: {sorted(group)}")
            columns = dict(zip(_XYZ, obj.positions.astype(float, copy=False).T))
            if obj.normals is not None:
                columns.update(zip(_NORMAL, np.asarray(obj.normals, dtype=float).T))
            if obj.colors is not None:
                rgb = np.rint(np.clip(obj.colors, 0, 1) * 255).astype("u1")
                columns.update(zip(_RGB, rgb.T))
            for key, values in obj.attributes.items():
                if key in ("colors", "normals"):
                    continue
                if key in columns or values.ndim != 1 or values.dtype.kind not in "iuf":
                    raise ValueError(
                        f"Cannot store PLY attribute {key} with dtype {values.dtype} and shape {values.shape}"
                    )
                if values.dtype.kind in "iu" and values.dtype.itemsize > 4:
                    unsigned = (
                        values.dtype.kind == "u"
                        or values.max(initial=0) > np.iinfo(np.int32).max
                    )
                    values = integer_cast(
                        values,
                        np.uint32 if unsigned else np.int32,
                        f"PLY attribute {key}",
                    )
                columns[key] = values
            vertices = np.rec.fromarrays(list(columns.values()), names=list(columns))
            return PlyData([PlyElement.describe(vertices, "vertex")]).write(path)
        return write_pointcloud(obj, path)
    if isinstance(obj, TriangleMesh):
        return write_mesh(obj, path)
    if isinstance(obj, LineMesh):
        vertices = np.rec.fromarrays(obj.vertices.T, names=_XYZ, formats=["f8"] * 3)
        edges = np.rec.fromarrays(
            integer_cast(obj.cells, np.int32, "PLY edges").T,
            names=("vertex1", "vertex2"),
        )
        return PlyData(
            [
                PlyElement.describe(vertices, "vertex"),
                PlyElement.describe(edges, "edge"),
            ]
        ).write(path)
    encode_gaussian_ply(obj).write(path)


def encode_gaussian_ply(obj):
    from plyfile import PlyData, PlyElement

    n = len(obj.positions)
    sh = obj.sh_coefficients
    tail = sh[:, 1:, :].transpose(0, 2, 1).reshape(n, 3 * (sh.shape[1] - 1))
    p = np.clip(obj.opacity.astype(float), 1e-12, 1 - 1e-12)
    names = (
        _XYZ
        + ("nx", "ny", "nz")
        + _DC
        + tuple(f"f_rest_{i}" for i in range(tail.shape[1]))
        + ("opacity",)
        + _SCALE
        + _ROT
    )
    data = np.column_stack(
        (
            obj.positions,
            np.zeros((n, 3)),
            sh[:, 0, :],
            tail,
            np.log(p) - np.log1p(-p),
            np.log(obj.scales),
            obj.rotations,
        )
    )
    vertices = np.rec.fromarrays(data.T, names=names, formats=["f4"] * len(names))
    return PlyData([PlyElement.describe(vertices, "vertex")])
