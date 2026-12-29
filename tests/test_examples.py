"""Run each documented task in isolation and read its exported geometries."""

import re
import runpy
import shutil
import sys
from pathlib import Path

import pytest

import geomio

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_voxel_sample_is_reproducible(tmp_path):
    assets = ROOT / "assets"
    runpy.run_path(
        shutil.copy(assets / "generate_vox.py", tmp_path), run_name="__main__"
    )
    assert (tmp_path / "8x8x8.vox").read_bytes() == (assets / "8x8x8.vox").read_bytes()


@pytest.mark.parametrize("script", sorted(EXAMPLES.glob("*.py")), ids=lambda p: p.stem)
def test_example(script, tmp_path):
    row = next(
        line for line in README.splitlines() if f"](examples/{script.name})" in line
    )
    expected = set(re.findall(r"`([^`]+)`", row.split("|")[-2]))
    if "smoke.vdb" in expected and sys.version_info < (3, 11):
        pytest.skip("OpenVDB requires Python 3.11+")

    folder = tmp_path / "examples"
    folder.mkdir()
    shutil.copytree(ROOT / "assets", tmp_path / "assets")
    runpy.run_path(shutil.copy(script, folder), run_name="__main__")

    files = list((folder / "output").iterdir())
    assert {p.name for p in files} == expected
    for path in files:
        assert isinstance(geomio.read(path), geomio.Geometry)
