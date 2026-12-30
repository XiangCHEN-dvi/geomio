# Getting Started

Use Python 3.12 and [uv](https://docs.astral.sh/uv/) to run the bundled examples. The checkout includes the test assets and a dependency lockfile.

## Install from source

```sh
git clone https://github.com/XiangCHEN-dvi/geomio.git
cd geomio
uv sync --locked --all-extras
```

Python 3.10–3.12 is supported. OpenVDB needs 3.11 or 3.12. For a smaller environment, replace the sync command with one of these options.

| Task | Command |
| --- | --- |
| NumPy geometry, NPY, NPZ and SPLAT | `uv sync --locked --no-dev` |
| File adapters and CAD | `uv sync --locked --no-dev --extra io` |
| Desktop viewing and file adapters | `uv sync --locked --no-dev --extra viewer` |

## Sample your first mesh

From the repository root, run the first example in the environment you just installed. This example needs the I/O adapters.

```sh
uv run --no-sync python examples/01_sample_mesh.py
```

You should see `69451 triangles -> 5000 points`. Look in `examples/output/` for the GLB mesh and PLY point cloud.

## Try the Python interface

Start `uv run --no-sync python` in the same directory. The seed makes the surface sampling repeatable.

```python
import geomio

mesh = geomio.read("assets/stanford_bunny.ply")
print(mesh.geotype, mesh.representation)
cloud = geomio.convert(mesh, "point", number_of_points=5000, seed=7)
cloud.write("points.ply")
```

With a graphical desktop and the viewer installed, compare both geometries side by side.

```python
geomio.visualize([mesh, cloud], compare=True, link_cameras=True)
```

## Where to go next

- [Choose a geometry representation](/guide/) for your data.
- [Check format support](/guide/formats) before exporting attributes.
- [Run the examples](/examples/) for CAD, fields and more.

The Stanford scans have commercial use restrictions. Check the [asset terms](https://github.com/XiangCHEN-dvi/geomio/blob/main/assets/README.md) before redistributing them.
