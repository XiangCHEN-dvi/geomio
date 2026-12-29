from pathlib import Path

from ..conversion import convert
from ..geometry import Geometry
from .registry import get_format


def write(obj: Geometry, file_path: str | Path, **options) -> None:
    """Write geometry, converting only when the target representation is unique."""
    path = Path(file_path)
    spec = get_format(path)
    if spec.write is None:
        raise NotImplementedError(f"Read-only format: {path.name}")
    if type(obj) in spec.types:
        if options:
            raise TypeError(
                f"Direct writes do not accept conversion options {sorted(options)}. Call convert() first."
            )
    elif len(spec.types) == 1:
        obj = convert(obj, spec.types[0], **options)
    else:
        raise NotImplementedError(f"Cannot write {obj.representation} to {path.suffix}")
    spec.write(obj, str(path))
    if not path.is_file() or not path.stat().st_size:
        raise OSError(f"Failed to write {path}")
