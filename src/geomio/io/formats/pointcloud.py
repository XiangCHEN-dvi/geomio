from ...adapters import from_open3d, to_open3d
from ...geometry import PointCloud


def read_pointcloud(file_path: str) -> PointCloud:
    from open3d import io

    cloud = io.read_point_cloud(file_path)
    if not cloud.has_points():
        raise ValueError(f"No points read from {file_path}")
    return from_open3d(cloud)


def write_pointcloud(obj: PointCloud, file_path: str):
    from open3d import io

    point_cloud = to_open3d(obj)
    if file_path.lower().endswith(".xyzn") and not point_cloud.has_normals():
        raise ValueError("XYZN requires point normals")
    if file_path.lower().endswith(".xyzrgb") and not point_cloud.has_colors():
        raise ValueError("XYZRGB requires point colors")
    if not io.write_point_cloud(file_path, point_cloud):
        raise OSError(f"Failed to write point cloud to {file_path}")


def cloud_from_arrays(xyz, colors=None, normals=None, attributes=None, metadata=None):
    if not len(xyz):
        raise ValueError("No points in scan")
    attrs = dict(attributes or {})
    if colors is not None:
        attrs["colors"] = colors
    if normals is not None:
        attrs["normals"] = normals
    return PointCloud(xyz, attrs, metadata or {})
