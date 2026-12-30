"""Exercise the Python snippets rendered by the documentation generator."""

import importlib
import json
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import geomio


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js required for docs build")
def test_regenerate_documentation(tmp_path):
    root = Path(__file__).resolve().parents[1]
    docs = tmp_path / "docs"
    (docs / ".vitepress").mkdir(parents=True)
    shutil.copytree(
        root / "src" / "geomio",
        tmp_path / "src" / "geomio",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for name in ("generate.mjs", "reference.py", "reference_data.py"):
        shutil.copy(root / "docs" / name, docs)
    for name in ("README.md", "pyproject.toml"):
        shutil.copy(root / name, tmp_path)
    scripts = tmp_path / "examples"
    scripts.mkdir()
    for script in (root / "examples").glob("*.py"):
        shutil.copy(script, scripts)
    env = {**os.environ, "PYTHON": sys.executable}
    command = ["node", "generate.mjs"]
    subprocess.run(command, cwd=docs, env=env, check=True)
    config = json.loads((docs / ".vitepress/project.json").read_text(encoding="utf8"))
    assert len(config["examples"]) == len(list(scripts.glob("*.py")))
    assert {p.stem for p in (docs / "api").glob("*.md")} == set(geomio.__all__)

    for folder in ("api", "examples"):
        directory = docs / folder
        shutil.copy(next(directory.glob("*.md")), directory / "obsolete.md")
        (directory / "manual.md").write_text("Keep me", encoding="utf8")
    subprocess.run(command, cwd=docs, env=env, check=True)
    for folder in ("api", "examples"):
        assert not (docs / folder / "obsolete.md").exists()
        assert (docs / folder / "manual.md").read_text(encoding="utf8") == "Keep me"

    (scripts / "99_missing.py").touch()
    result = subprocess.run(
        command, cwd=docs, env=env, capture_output=True, check=False
    )
    assert result.returncode and b"README table row" in result.stderr


@pytest.fixture(scope="module")
def reference():
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "docs"))
        yield importlib.import_module("reference")


@pytest.mark.parametrize("name", geomio.__all__)
def test_reference_example(reference, name, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    show = Mock()
    if name == "visualize":
        monkeypatch.setitem(
            sys.modules, "geomio.visualization.window", SimpleNamespace(show=show)
        )

    (group,) = [title for title, names in reference.GROUPS.items() if name in names]
    page = reference.page(name, group)
    snippet = page.split("## Examples\n\n```python\n")[1].split("\n```")[0]
    script = tmp_path / f"{name}.py"
    script.write_text(snippet, encoding="utf8")
    runpy.run_path(str(script))
    if name == "visualize":
        show.assert_called_once()
        assert show.call_args.kwargs == {"compare": True, "link_cameras": True}
