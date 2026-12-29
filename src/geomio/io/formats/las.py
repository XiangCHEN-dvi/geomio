import numpy as np

from .pointcloud import cloud_from_arrays


def read_las(path):
    import laspy

    las = laspy.read(path)
    names = set(las.point_format.dimension_names)
    colors = None
    if "red" in names:
        colors = np.column_stack((las.red, las.green, las.blue)) / 65535
    attributes = {
        n: np.asarray(las[n]).copy()
        for n in names - {"X", "Y", "Z", "red", "green", "blue"}
    }
    crs = las.header.parse_crs()
    return cloud_from_arrays(
        las.xyz,
        colors,
        attributes=attributes,
        metadata={
            "las_version": str(las.header.version),
            "point_format": las.point_format.id,
            "offsets": las.header.offsets.copy(),
            "scales": las.header.scales.copy(),
            "crs": crs.to_wkt() if crs else None,
        },
    )


def write_las(obj, path):
    import laspy

    xyz = obj.positions
    if not len(xyz) or not np.isfinite(xyz).all():
        raise ValueError("LAS needs finite coordinates and at least one point")
    meta = obj.metadata
    header = laspy.LasHeader(
        point_format=meta.get("point_format", 7 if obj.colors is not None else 6),
        version=meta.get("las_version", "1.4"),
    )
    header.offsets = meta.get("offsets", xyz.min(axis=0))
    header.scales = meta.get("scales", np.maximum(1e-6, np.ptp(xyz, axis=0) / 2e9))
    if meta.get("crs") is not None:
        from pyproj import CRS

        header.add_crs(CRS.from_user_input(meta["crs"]))
    for name, values in obj.attributes.items():
        if name == "colors":
            continue
        if name not in header.point_format.dimension_names:
            if (
                values.ndim not in (1, 2)
                or values.dtype.kind not in "iuf"
                or (values.ndim == 2 and values.shape[1] not in (2, 3))
            ):
                raise ValueError(f"Unsupported LAS attribute {name}")
            dtype = (
                values.dtype
                if values.ndim == 1
                else np.dtype((values.dtype, values.shape[1:]))
            )
            header.add_extra_dim(laspy.ExtraBytesParams(name=name, type=dtype))
    las = laspy.LasData(
        header, points=laspy.ScaleAwarePointRecord.zeros(len(xyz), header=header)
    )
    las.xyz = xyz
    names = set(las.point_format.dimension_names)
    if obj.colors is not None:
        if "red" not in names:
            raise ValueError("Source LAS point format has no RGB channels")
        las.red, las.green, las.blue = (
            np.rint(np.clip(obj.colors, 0, 1) * 65535).astype(np.uint16).T
        )
    for name, values in obj.attributes.items():
        if name in names:
            las[name] = values
    las.write(path, do_compress=path.lower().endswith(".laz"))
