"""VTK mappers, presentation and camera presets."""

import vtk


def _glyph(layer):
    mapper = vtk.vtkGlyph3DMapper()
    mapper.SetInputData(layer.data)
    if layer.role == "arrows":
        shape = vtk.vtkArrowSource()
        mapper.SetOrientationArray("direction")
        mapper.SetOrientationModeToDirection()
        mapper.SetScaleArray("direction")
        mapper.SetScaleModeToScaleByMagnitude()
    else:
        if layer.role == "boxes":
            shape = vtk.vtkCubeSource()
            mapper.OrientOff()
        else:
            shape = vtk.vtkSphereSource()
            shape.SetRadius(1)
            mapper.SetOrientationArray("rotation")
            mapper.SetOrientationModeToQuaternion()
        mapper.SetScaleArray("scale")
        mapper.SetScaleModeToScaleByVectorComponents()
    mapper.SetSourceConnection(shape.GetOutputPort())
    return mapper


def _palette(lo, hi):
    if lo == hi:
        hi = lo + 1
    colors = vtk.vtkColorTransferFunction()
    colors.AddRGBPoint(lo, 0.05, 0.2, 0.58)
    colors.AddRGBPoint(0 if lo < 0 < hi else (lo + hi) / 2, 0.14, 0.84, 0.75)
    colors.AddRGBPoint(hi, 0.98, 0.38, 0.1)
    return colors


def _volume(layer):
    mapper = vtk.vtkSmartVolumeMapper()
    mapper.SetInputData(layer.data)
    prop = vtk.vtkVolumeProperty()
    prop.SetInterpolationTypeToLinear()
    prop.SetColor(_palette(*layer.limits))
    prop.SetScalarOpacityUnitDistance(min(layer.data.GetSpacing()))
    result = vtk.vtkVolume()
    result.SetMapper(mapper)
    result.SetProperty(prop)
    return result


def actor(layer):
    role = layer.role
    if role in ("volume", "distance_volume"):
        return _volume(layer)
    if role in ("boxes", "ellipsoids", "arrows"):
        mapper = _glyph(layer)
    elif role in ("triangles", "iso"):
        normals = vtk.vtkPolyDataNormals()
        normals.SetInputData(layer.data)
        normals.SetFeatureAngle(45)
        normals.ConsistencyOn()
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputConnection(normals.GetOutputPort())
    else:
        mapper = vtk.vtkDataSetMapper()
        mapper.SetInputData(layer.data)
    if layer.limits is not None:
        mapper.SetLookupTable(_palette(*layer.limits))
        mapper.SetColorModeToMapScalars()
        mapper.UseLookupTableScalarRangeOn()
    result = vtk.vtkActor()
    result.SetMapper(mapper)
    prop = result.GetProperty()
    prop.SetColor(0.24, 0.71, 0.76)
    prop.SetEdgeColor(0.04, 0.15, 0.21)
    prop.SetAmbient(0.22)
    prop.SetDiffuse(0.78)
    prop.SetSpecular(0.18)
    prop.SetSpecularPower(26)
    if layer.limits is not None:
        prop.LightingOff()
    if role in ("lines", "points", "topology"):
        prop.LightingOff()
        prop.SetColor(0.06, 0.49, 0.59)
        prop.SetRenderPointsAsSpheres(True)
        prop.SetLineWidth(2)
    if role == "topology":
        prop.SetColor(0.04, 0.15, 0.21)
        mapper.SetResolveCoincidentTopologyToPolygonOffset()
        mapper.SetRelativeCoincidentTopologyLineOffsetParameters(0, -2)
    return result


def style(item, role, limits, mode, opacity, size):
    prop = item.GetProperty()
    if role in ("volume", "distance_volume"):
        lo, hi = limits
        alpha = vtk.vtkPiecewiseFunction()
        if role == "distance_volume" and lo != hi:
            bandwidth = max(
                min(item.GetMapper().GetInput().GetSpacing()), (hi - lo) * 0.03
            )
            center = min(max(0.0, lo), hi)
            alpha.AddPoint(center - bandwidth, 0.0)
            alpha.AddPoint(center, opacity * 0.65)
            alpha.AddPoint(center + bandwidth, 0.0)
        else:
            if lo != hi:
                alpha.AddPoint(lo, 0)
            alpha.AddPoint(hi, opacity * 0.15)
        prop.SetScalarOpacity(alpha)
        return
    prop.SetOpacity(opacity)
    prop.SetPointSize(size)
    if role == "topology":
        item.SetVisibility(mode in (1, 2))
    elif role == "patch":
        item.SetVisibility(mode != 2)
        prop.SetRepresentation(vtk.VTK_POINTS if mode == 3 else vtk.VTK_SURFACE)
    elif role in ("cells", "triangles", "boxes"):
        prop.SetRepresentation(
            (vtk.VTK_SURFACE, vtk.VTK_SURFACE, vtk.VTK_WIREFRAME, vtk.VTK_POINTS)[mode]
        )
        prop.SetEdgeVisibility(mode == 1)


def orient(renderer, view):
    camera = renderer.GetActiveCamera()
    direction = {
        "iso": (1, 1, -1),
        "front": (0, 0, -1),
        "side": (1, 0, 0),
        "top": (0, 1, 0),
    }[view]
    camera.SetFocalPoint(0, 0, 0)
    camera.SetPosition(*direction)
    camera.SetViewUp(*((0, 0, -1) if view == "top" else (0, 1, 0)))
    camera.OrthogonalizeViewUp()
    renderer.ResetCamera()
    renderer.ResetCameraClippingRange()
