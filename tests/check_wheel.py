"""Run with an explicit wheel path in a checkout with uv installed."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

SMOKE = """
from importlib.metadata import version
from pathlib import Path
import sys

import numpy as np
import geomio
from geomio.conversion import convert
from geomio.utils import watertight

assert convert is geomio.convert
assert callable(watertight.surface)

assert Path(geomio.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
grid = geomio.UniformGrid((3, 1, 1), association="point")
field = geomio.SampledField(grid, np.array([-1., 1., 1.]).reshape(grid.shape), "sdf")
sparse = geomio.convert(field, geomio.SparseField)
sparse.write("field.npz")
result = geomio.read("field.npz")
assert result.kind == "sdf" and result.grid.dimensions == grid.shape
np.testing.assert_array_equal(geomio.convert(result, "grid").indices, [[0, 0, 0]])
print("Verified geomio", version("geomio"), "from", geomio.__file__)
"""


def main(wheel):
    wheel = Path(wheel).resolve(strict=True)
    with TemporaryDirectory() as tmp:
        env = Path(tmp) / "env"
        subprocess.run(["uv", "venv", "--python", sys.executable, env], check=True)
        python = env / (
            "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
        )
        subprocess.run(["uv", "pip", "install", "--python", python, wheel], check=True)
        subprocess.run([python, "-I", "-c", SMOKE], cwd=tmp, check=True)


if __name__ == "__main__":
    main(sys.argv[1])
