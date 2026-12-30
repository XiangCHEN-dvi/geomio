"""The documented APIs and file formats should match actual dispatch."""

import inspect
import re
from pathlib import Path

import pytest

import geomio
from geomio.conversion import conversion_routes
from geomio.io.registry import FORMATS, get_format

GUIDE = Path(__file__).resolve().parents[1] / "docs" / "guide"


def test_documented_formats():
    formats = (GUIDE / "formats.md").read_text(encoding="utf-8")
    listed = {}
    for row in formats.splitlines():
        if not row.startswith("|") or "| Read" not in row:
            continue
        access = row.split("|")[3].strip()
        assert access.startswith(("Read/write", "Read only"))
        for suffix in re.findall(r"`\.([a-z0-9.]+)`", row):
            writable = access.startswith("Read/write")
            assert listed.setdefault(suffix, writable) == writable
    assert listed == {
        suffix: spec.write is not None for suffix, spec in FORMATS.items()
    }
    assert f"recognizes {len(listed)} suffixes" in formats
    assert f"{sum(listed.values())} have readers and writers" in formats


def test_documented_geometry_classes():
    listed = set()
    model = (GUIDE / "index.md").read_text(encoding="utf-8")
    families = model.split("## Geometry families", 1)[1].split("The concrete class", 1)[
        0
    ]
    for line in families.splitlines():
        if line.startswith("| `"):
            family, base, *names = re.findall(r"`([\w]+)`", line)
            for name in names:
                cls = getattr(geomio, name)
                assert issubclass(cls, getattr(geomio, base))
                assert cls.geotype == family
                listed.add(name)
    actual = {
        name
        for name in geomio.__all__
        if inspect.isclass(cls := getattr(geomio, name))
        and issubclass(cls, geomio.Geometry)
        and not inspect.isabstract(cls)
    }
    assert listed == actual


def test_documented_conversions():
    guide = (GUIDE / "conversion.md").read_text(encoding="utf-8")
    table = guide.split("## Direct conversions", 1)[1].split(
        "## Methods and options", 1
    )[0]
    listed = set()
    for line in table.splitlines():
        if line.startswith("| `"):
            source, *targets = re.findall(r"`(\w+)`", line)
            listed.update(
                (getattr(geomio, source), getattr(geomio, target)) for target in targets
            )
    assert listed == conversion_routes()


def test_registry_handlers():
    for suffix, spec in FORMATS.items():
        assert get_format(Path("sample.part." + suffix.upper())) is spec
        assert spec.types and all(
            issubclass(cls, geomio.Geometry) for cls in spec.types
        )
        assert spec.read.__module__.startswith("geomio.io.formats.")
        if spec.write is not None:
            assert spec.write.__module__.startswith("geomio.io.formats.")


@pytest.mark.parametrize(
    "suffix", [s for s, spec in FORMATS.items() if spec.write is None]
)
def test_read_only_dispatch(tmp_path, suffix):
    path = tmp_path / f"model.{suffix}"
    with pytest.raises(NotImplementedError, match="Read-only"):
        geomio.PointCloud([[0, 0, 0]]).write(path)
    assert not path.exists()


def test_compound_suffix_dispatch(tmp_path):
    assert get_format(tmp_path / "cloud.copc.laz").write is None
    assert get_format(tmp_path / "cloud.laz").write is not None
    assert get_format(tmp_path / "image.nii.gz") is FORMATS["nii.gz"]
    with pytest.raises(ValueError, match="Unsupported format"):
        get_format(tmp_path / "image.gz")
    path = tmp_path / "scan.xyz"
    path.write_text("0 0 0\n")
    with pytest.raises(ValueError, match="Grid selection"):
        geomio.read(path, grid=0)
