from ...geometry import BRep


def read_brep(file_path: str) -> BRep:
    import cadquery as cq

    if file_path.lower().endswith(".brep"):
        model = cq.importers.importBrep(file_path)
    else:
        model = cq.importers.importStep(file_path)
    return BRep(model)


def write_brep(brep: BRep, file_path: str):
    import cadquery as cq

    kind = "BREP" if file_path.lower().endswith(".brep") else "STEP"
    cq.exporters.export(brep.workplane(), file_path, exportType=kind)


def read_iges(path):
    import cadquery as cq
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.IGESControl import IGESControl_Reader

    reader = IGESControl_Reader()
    if reader.ReadFile(path) != IFSelect_RetDone or not reader.TransferRoots():
        raise ValueError(f"Invalid or empty IGES file: {path}")
    shape = cq.Shape.cast(reader.OneShape())
    return BRep(cq.Workplane(obj=shape))


def write_iges(obj, path):
    from OCP.IGESControl import IGESControl_Writer

    writer = IGESControl_Writer("MM", 1)
    for shape in obj.workplane().vals():
        if not writer.AddShape(shape.wrapped):
            raise ValueError("Could not translate shape to IGES")
    if not writer.Write(path):
        raise OSError(f"Failed to write {path}")
