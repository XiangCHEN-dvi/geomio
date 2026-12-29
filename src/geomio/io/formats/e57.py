import numpy as np

from .pointcloud import cloud_from_arrays


def read_e57(path):
    import pye57

    with pye57.E57(path) as doc:
        scans = [
            doc.read_scan(i, colors=True, intensity=True, ignore_missing_fields=True)
            for i in range(doc.scan_count)
        ]
    if not scans:
        raise ValueError("No scans in E57")

    def channels(names):
        return np.concatenate(
            [np.column_stack([scan[k] for k in names]) for scan in scans]
        )

    xyz = channels(("cartesianX", "cartesianY", "cartesianZ"))
    colors = (
        channels(("colorRed", "colorGreen", "colorBlue")) / 255
        if all("colorRed" in s for s in scans)
        else None
    )
    attrs = {}
    if all("intensity" in s for s in scans):
        attrs["intensity"] = np.concatenate([s["intensity"] for s in scans])
    return cloud_from_arrays(xyz, colors, attributes=attrs)


def write_e57(obj, path):
    import pye57

    data = dict(zip(("cartesianX", "cartesianY", "cartesianZ"), obj.positions.T.copy()))
    if obj.colors is not None:
        rgb = np.rint(np.clip(obj.colors, 0, 1) * 255).astype(np.uint8)
        data.update(zip(("colorRed", "colorGreen", "colorBlue"), rgb.T.copy()))
    if "intensity" in obj.attributes:
        data["intensity"] = obj.attributes["intensity"].astype(np.float32)
    with pye57.E57(path, mode="w") as doc:
        doc.write_scan_raw(data)
