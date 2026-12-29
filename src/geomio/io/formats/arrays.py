"""Array interchange. The first three axes are x, y, z."""

from pathlib import Path

import numpy as np

from ...geometry import SampledField, UniformGrid


def _metadata(obj):
    return {
        "origin": obj.grid.origin,
        "spacing": obj.grid.spacing,
        "direction": obj.grid.direction.ravel(),
        "kind": obj.kind,
        "name": obj.name,
        "association": obj.association,
    }


def field_from_arrays(values, metadata):
    if values.ndim not in (3, 4):
        raise ValueError("Expected 3D scalar or vector data")
    grid = UniformGrid(
        values.shape[:3],
        association=str(metadata.get("association", "cell")),
        **{
            k: tuple(metadata[k])
            for k in ("origin", "spacing", "direction")
            if k in metadata
        },
    )
    return SampledField(
        grid,
        values,
        str(metadata["kind"]) if "kind" in metadata else None,
        str(metadata.get("name", "")),
    )


def read_array(path):
    ext = Path(path).suffix.lower()
    if ext == ".npy":
        return field_from_arrays(np.load(path, allow_pickle=False), {})
    if ext == ".nc":
        import netCDF4

        with netCDF4.Dataset(path) as f:
            if "values" not in f.variables:
                raise ValueError("Expected a geomio NetCDF 'values' variable")
            values = f.variables["values"]
            values.set_auto_mask(False)
            a = values[:]
            if getattr(values, "boolean", 0):
                a = a.astype(bool)
            return field_from_arrays(a, vars(f))
    if ext == ".npz":
        with np.load(path, allow_pickle=False) as f:
            if "values" not in f:
                if len(f.files) != 1:
                    raise ValueError("Expected a 'values' array")
                return field_from_arrays(f[f.files[0]], {})
            return field_from_arrays(
                f["values"], {k: f[k] for k in f.files if k != "values"}
            )
    import h5py

    with h5py.File(path, "r") as f:
        if "values" not in f:
            raise ValueError("Expected a geomio HDF5 'values' dataset")
        return field_from_arrays(f["values"][:], dict(f.attrs))


def write_array(obj, path):
    ext = Path(path).suffix.lower()
    attrs = _metadata(obj)
    if ext in (".npy", ".npz"):
        with open(path, "wb") as f:
            if ext == ".npy":
                np.save(f, obj.values, allow_pickle=False)
            else:
                np.savez_compressed(f, values=obj.values, **attrs)
    elif ext == ".nc":
        import netCDF4

        with netCDF4.Dataset(path, "w") as f:
            dims = ("x", "y", "z", "component")[: obj.values.ndim]
            for axis, n in zip(dims, obj.values.shape):
                f.createDimension(axis, n)
            f.setncatts(attrs)
            boolean = obj.values.dtype.kind == "b"
            var = f.createVariable(
                "values", "u1" if boolean else obj.values.dtype, dims, zlib=True
            )
            var.boolean = int(boolean)
            var[:] = obj.values
    else:
        import h5py

        with h5py.File(path, "w") as f:
            f.attrs.update(attrs)
            f.create_dataset("values", data=obj.values, compression="gzip")
