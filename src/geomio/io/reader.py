from pathlib import Path

from ..geometry import Geometry
from .registry import get_format


def read(file_path: str | Path, *, grid: str | int | None = None) -> Geometry:
    """Read one geometry. For VDB, grid selects a name or zero-based index."""
    path = Path(file_path)
    spec = get_format(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    if not path.stat().st_size:
        raise ValueError(f"Empty file: {path}")
    if grid is not None:
        if not spec.supports_grid_selection:
            raise ValueError(f"Grid selection is unavailable for {path.suffix}")
        result = spec.read(str(path), grid=grid)
    else:
        result = spec.read(str(path))
    if not isinstance(result, spec.types):
        raise TypeError(f"Unexpected {type(result).__name__} from {path.suffix} reader")
    return result
