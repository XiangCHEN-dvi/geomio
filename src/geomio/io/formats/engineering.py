from ...adapters import from_meshio, to_meshio


def read_meshio(path):
    import meshio

    try:
        m = meshio.read(path)
    except SystemExit as exc:
        raise ValueError(f"Cannot read mesh {path}") from exc

    return from_meshio(m, copy=False)


def write_meshio(obj, path):
    import meshio

    dataset = to_meshio(obj)
    options = {}
    if path.lower().endswith(".msh"):
        options["file_format"] = "gmsh22"
    if path.lower().endswith((".xdmf", ".xmf")):
        options["data_format"] = "XML"
    try:
        meshio.write(path, dataset, **options)
    except SystemExit as exc:
        raise OSError(f"Could not write mesh {path}") from exc
