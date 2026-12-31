# Contributing

Start with [a local checkout](/getting-started). For a bug report, include the Python version, operating system, a minimal input and the expected result in a [GitHub issue](https://github.com/XiangCHEN-dvi/geomio/issues).

## Source layout

| Location | Responsibility |
| --- | --- |
| [geometry/](https://github.com/XiangCHEN-dvi/geomio/tree/main/src/geomio/geometry/) | The five geometry families, NumPy array validation and BRep kernels |
| [adapters/](https://github.com/XiangCHEN-dvi/geomio/tree/main/src/geomio/adapters/) | Object conversion for Open3D, Trimesh, meshio and VTK, independent of file paths |
| [io/registry.py](https://github.com/XiangCHEN-dvi/geomio/blob/main/src/geomio/io/registry.py) | Supported suffixes, geometry types, reader and writer functions |
| [io/reader.py](https://github.com/XiangCHEN-dvi/geomio/blob/main/src/geomio/io/reader.py) and [io/writer.py](https://github.com/XiangCHEN-dvi/geomio/blob/main/src/geomio/io/writer.py) | File checks, format selection, dispatch and automatic conversion |
| [io/formats/](https://github.com/XiangCHEN-dvi/geomio/tree/main/src/geomio/io/formats/) | File parsing and serialization grouped by format family |
| [conversion/](https://github.com/XiangCHEN-dvi/geomio/tree/main/src/geomio/conversion/) | Sampling, mesh extraction, CAD tessellation, voxelization and field conversions |
| [conversion/registry.py](https://github.com/XiangCHEN-dvi/geomio/blob/main/src/geomio/conversion/registry.py) | Direct conversion routes and default targets for each family |
| [utils/](https://github.com/XiangCHEN-dvi/geomio/tree/main/src/geomio/utils/) | [Watertightness checks](https://github.com/XiangCHEN-dvi/geomio/blob/main/src/geomio/utils/watertight.py) shared by geometry methods and distance queries |
| [visualization/](https://github.com/XiangCHEN-dvi/geomio/tree/main/src/geomio/visualization/) | Geometry previews, VTK rendering and the Qt desktop viewer |

For example, reading an OBJ routes through `io/reader.py` and the registry
to `io/formats/surface.py`. The Open3D adapter converts the result to
`geometry.mesh.TriangleMesh`. Package initializers expose the public API.

To add a format, implement its file operations under `io/formats/`, register
the supported types and suffixes in `io/registry.py`, then update the
[format tables](/guide/formats) and add format tests. Keep optional backend imports inside functions.

To add a conversion, implement it in the relevant module under `conversion/`,
register the source and target in `conversion/registry.py`, update the
[conversion table](/guide/conversion#direct-conversions) and test the geometry and its attributes.
Keep inspection logic in `utils/` so callers can check geometry independently
of conversion.

## Environment and checks

Use `uv version` to inspect the project version and `uv version --bump patch`
when preparing a patch release. Manage runtime dependencies with `uv add`
and `uv remove`. Use `uv add --dev` for development tools. Commit
`pyproject.toml`, `uv.lock` and `.python-version` together when changing them.

```sh
uv lock --check
uv sync --locked --all-extras
uv pip check
uv run --locked --all-extras pytest -q
uv run --locked --all-extras ruff check src tests examples assets docs
uv run --locked --all-extras ruff format --check src tests examples assets docs
uv build
uv run --locked --all-extras python tests/check_wheel.py dist/geomio-VERSION-py3-none-any.whl
```

Replace `VERSION` with the version in the wheel filename printed by `uv build`.
The smoke test installs that wheel with its core dependencies in a fresh
environment and exercises conversion and NPZ I/O outside the checkout.
The pytest suite checks guide tables against dispatch, file round trips,
field semantics, numeric limits and conversion chains.

## Documentation

Install Node.js 22 and run the following from the repository root. The API generator uses the Python project environment with NumPy.

```sh
uv sync --locked --all-extras
cd docs
npm ci
npm run dev
```

Edit the user guide in `docs/guide/` and this page in `docs/contributing.md`.
Keep the example table in `README.md` in sync with the scripts in `examples/`.
For API changes, update descriptions and examples in `docs/reference_data.py`.
The generator reads signatures and registered operations from the checkout.
Both dev and build regenerate `docs/api/` and `docs/examples/` at startup.
Run `npm run build` before submitting a pull request.

## Deployment and releases

Select **GitHub Actions** under **Settings → Pages → Source**. Changes to the
site or its build inputs on `main` deploy after tests and the site build pass.
Pull requests run checks only.

For PyPI, create a GitHub environment named `pypi`. Under deployment branches
and tags, allow tags matching `v*`. Register a [trusted publisher](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)
for `geomio` with owner `XiangCHEN-dvi`, repository `geomio`, workflow
`pypi.yml` and environment `pypi`. Use a pending publisher for the first release.

Publishing a GitHub Release starts the PyPI workflow, including when you
publish a pre-release. Pushing a tag or saving a draft does not start it.

1. Bump the version (for example, `uv version --bump patch`), commit
   `pyproject.toml` and `uv.lock`, and push to `main`.
2. On GitHub, open **Releases → Draft a new release**. Select the matching
   tag or create it on the release commit, for example `v0.0.3` for `0.0.3`.
3. Review the release notes and click **Publish release**.

The tagged commit must be on `main`. The new tag must exactly match
`v` followed by `[project].version` and exceed all other public version tags
under PEP 440 ordering.

The workflow runs tests, builds the source distribution and wheel, checks the
installed wheel and publishes both files. If publishing fails because of
configuration, fix the settings and re-run the failed job.
