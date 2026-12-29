import numpy as np

from .arrays import field_from_arrays


def _transpose(a):
    return np.swapaxes(a, 0, 2)


def read_image(path):
    import SimpleITK as sitk

    image = sitk.ReadImage(path)
    if image.GetDimension() != 3 or image.GetNumberOfComponentsPerPixel() not in (1, 3):
        raise ValueError("Only 3D scalar or 3-component images are supported")
    values = _transpose(sitk.GetArrayFromImage(image))
    spacing = np.asarray(image.GetSpacing())
    direction = image.GetDirection()
    origin = image.GetOrigin() - np.reshape(direction, (3, 3)) @ (spacing * 0.5)
    meta = {"spacing": spacing, "direction": direction, "origin": origin}
    for key in ("kind", "name", "association"):
        if image.HasMetaDataKey("geomio_" + key):
            meta[key] = image.GetMetaData("geomio_" + key)
    return field_from_arrays(values, meta)


def write_image(obj, path):
    import SimpleITK as sitk

    data = _transpose(obj.values)
    if data.dtype.kind == "b":
        data = data.astype("uint8")
    image = sitk.GetImageFromArray(data, isVector=data.ndim == 4)
    grid = obj.grid
    image.SetSpacing(grid.spacing)
    image.SetDirection(grid.direction.ravel().tolist())
    image.SetOrigin(
        grid.origin
        + np.reshape(grid.direction, (3, 3)) @ (np.asarray(grid.spacing) * 0.5)
    )
    for key in ("kind", "name", "association"):
        if getattr(obj, key):
            image.SetMetaData("geomio_" + key, getattr(obj, key))
    sitk.WriteImage(image, path, True)
