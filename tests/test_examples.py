"""Run each documented task in isolation and read its exported geometries."""

import json
import re
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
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


def test_trefoil_step(tmp_path):
    assets = ROOT / "assets"
    script = shutil.copy(assets / "generate_trefoil.py", tmp_path)
    runpy.run_path(script, run_name="__main__")
    assert {p.name for p in tmp_path.iterdir()} == {
        "generate_trefoil.py",
        "trefoil.step",
    }
    volumes = []
    for folder in (assets, tmp_path):
        part = geomio.read(folder / "trefoil.step")
        assert part.is_watertight()
        (solid,) = part.workplane().solids().vals()
        volumes.append(solid.Volume())
    assert volumes[0] == pytest.approx(volumes[1])


@pytest.mark.skipif(
    not shutil.which("node"), reason="Node.js required for homepage geometry"
)
def test_homepage_trefoil_sections():
    source = runpy.run_path(str(ROOT / "assets" / "generate_trefoil.py"))
    script = """
    import { vertices } from './docs/.vitepress/theme/knot.js'
    console.log(JSON.stringify(vertices.map(v => v.slice(0,3))))
    """
    data = subprocess.check_output(
        ["node", "--input-type=module", "-e", script], cwd=ROOT
    )
    count = source["SECTIONS"]
    rings = np.asarray(json.loads(data)).reshape(count, -1, 3)
    for i, points in enumerate(rings):
        circle = source["section"](2 * np.pi * i / count).Edges()[0]
        expected = [
            circle.positionAt(j / len(points)).toTuple() for j in range(len(points))
        ]
        np.testing.assert_allclose(points, expected, atol=1e-10, rtol=0)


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
