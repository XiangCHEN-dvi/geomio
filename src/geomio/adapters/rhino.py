import numpy as np


def nurbs_geometry(obj):
    import rhino3dm as r

    shape = obj.weights.shape
    orders = tuple(int(d + 1) for d in obj.degrees)
    if len(shape) == 1:
        native = r.NurbsCurve(3, True, *orders, *shape)
        vectors = (native.Knots,)
    else:
        native = r.NurbsSurface.Create(3, True, *orders, *shape)
        vectors = (native.KnotsU, native.KnotsV)
    for knots, target in zip(obj.knots, vectors):
        for i, value in enumerate(knots[1:-1]):
            target[i] = float(value)
    for idx in np.ndindex(shape):
        w = obj.weights[idx]
        native.Points[idx[0] if len(shape) == 1 else idx] = r.Point4d(
            *(obj.control_points[idx] * w), w
        )
    if not native.IsValid:
        raise ValueError(native.IsValidWithLog)
    return native
