"""Unified desktop viewer. Keep optional GUI imports out of the core package."""

from pathlib import Path

from ..geometry import Geometry

Source = Geometry | str | Path


def visualize(
    obj: Source | list[Source] | tuple[Source, ...] | None = None,
    *,
    compare: bool = False,
    link_cameras: bool = False,
) -> None:
    """Open files or geometries as tabs, optionally tiled with linked cameras."""
    sources = obj if isinstance(obj, (tuple, list)) else ([] if obj is None else [obj])
    if not all(isinstance(source, Source) for source in sources):
        raise TypeError("Expected geometries or file paths")
    try:
        from .window import show
    except ModuleNotFoundError as exc:
        if exc.name not in {"PySide6", "vtk", "vtkmodules"}:
            raise
        raise ImportError(
            "Install geomio[viewer] or run uv sync --extra viewer"
        ) from exc
    show(sources, compare=compare, link_cameras=link_cameras)


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Open the geomio 3D viewer")
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--compare", action="store_true", help="Tile all open files")
    parser.add_argument(
        "--link-cameras", action="store_true", help="Share view and relative zoom"
    )
    args = parser.parse_args()
    visualize(args.files, compare=args.compare, link_cameras=args.link_cameras)
