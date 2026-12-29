"""Shape and ownership checks shared by the NumPy representations."""

import numpy as np


def array(value, name, *, kinds="fiu", shape=None):
    a = np.asarray(value)
    if a.dtype.kind not in kinds:
        raise TypeError(f"{name} has unsupported dtype {a.dtype}")
    if shape is not None and (
        a.ndim != len(shape)
        or any(n is not None and n != actual for n, actual in zip(shape, a.shape))
    ):
        raise ValueError(f"{name} must have shape {shape}, got {a.shape}")
    # Views may keep a native allocation, mapped file or read-only buffer alive.
    return a if a.flags.owndata and a.flags.writeable else a.copy()


def coordinates(value, name, shape=(None, 3)):
    a = array(value, name, shape=shape)
    if (
        a.dtype.kind in "iu"
        and a.size
        and (int(a.min()) < -(2**53) or int(a.max()) > 2**53)
    ):
        raise ValueError(f"{name} exceeds the exact float64 integer range")
    coords = a if a.dtype in (np.float32, np.float64) else a.astype(np.float64)
    if not np.isfinite(coords).all():
        raise ValueError(f"{name} must be finite")
    return coords


def _names(values):
    if not isinstance(values, dict) or any(
        not isinstance(k, str) or not k or "\x00" in k for k in values
    ):
        raise TypeError("Expected a dictionary with nonempty names without NUL")
    return values.items()


def attributes(values, count=None):
    result = {}
    for name, value in _names(values):
        a = array(value, name, kinds="biufSU")
        if count is not None and (not a.ndim or len(a) != count):
            raise ValueError(f"{name} must have one row per element ({count})")
        if (
            name in ("normals", "colors")
            and a.shape != (count, 3)
            and count is not None
        ):
            raise ValueError(f"{name} must have shape ({count}, 3)")
        result[str(name)] = a
    return result


def metadata(value):
    if not isinstance(value, dict):
        raise TypeError("Expected a metadata dictionary")
    return _metadata_value(value)


def _metadata_value(value):
    """Keep backend handles out of nested metadata as well."""
    if type(value) in (int, float, bool, str, bytes, type(None)):
        return value
    if isinstance(value, np.generic):
        item = value.item()
        if isinstance(item, np.generic):
            raise TypeError(f"Unsupported metadata dtype: {value.dtype}")
        return _metadata_value(item)
    if isinstance(value, np.ndarray):
        return array(value, "metadata", kinds="biufSU")
    if isinstance(value, dict) and all(type(k) is str for k in value):
        return {k: _metadata_value(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return tuple(_metadata_value(v) for v in value)
    raise TypeError(f"Unsupported metadata value: {type(value).__name__}")


def integer_cast(values, dtype, name):
    """Never let a narrower backend integer type wrap an index or attribute."""
    if values.dtype.kind not in "iu":
        raise TypeError(f"{name} must be integer")
    if values.size and not np.can_cast(values.dtype, dtype, casting="safe"):
        limits = np.iinfo(dtype)
        if int(values.min()) < limits.min or int(values.max()) > limits.max:
            raise OverflowError(
                f"{name} exceeds {limits.bits}-bit {limits.dtype} range"
            )
    return values.astype(dtype, copy=False)


def indices(value, name, shape, *, count=None):
    ids = integer_cast(array(value, name, kinds="iu", shape=shape), np.int64, name)
    if count is not None and ids.size and (ids.min() < 0 or ids.max() >= count):
        raise ValueError(f"{name} index outside [0, {count})")
    return ids


def index_sets(sets, count):
    return {k: indices(v, k, (None,), count=count) for k, v in _names(sets)}
